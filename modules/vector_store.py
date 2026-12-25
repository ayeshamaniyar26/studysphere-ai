"""Session-specific Chroma collections. Share only the embedding model and DB client."""

import weakref
from functools import lru_cache
from hashlib import sha256
from threading import RLock
from uuid import uuid4

from .text_processing import StudyError

_lock = RLock()


@lru_cache(maxsize=1)
def resources():
    from .minilm import MiniLM

    try:
        import chromadb
        from chromadb.errors import ChromaError
    except ImportError:
        return None, MiniLM(), RuntimeError
    return chromadb.EphemeralClient(), MiniLM(), ChromaError


def release(client, name):
    from chromadb.errors import ChromaError

    try:
        client.delete_collection(name)
    except (ChromaError, RuntimeError):
        pass  # Shutdown or an already discarded session.


class VectorStore:
    def __init__(self, collection_name="studysphere_docs"):
        self.name = collection_name + "_" + uuid4().hex
        self.backend = "Ready to index"
        self.collection = None
        self.sources = set()
        self._release = None

    def chunk_text(self, text, chunk_size=150, overlap=25):
        if not 0 <= overlap < chunk_size:
            raise StudyError("Invalid overlap.")
        words = text.split()
        chunks = []
        for start in range(0, len(words), chunk_size - overlap):
            chunks.append(" ".join(words[start : start + chunk_size]))
            if start + chunk_size >= len(words):
                break
        return chunks

    def embed(self, docs):
        import httpx

        try:
            with _lock:
                _, model, _ = resources()
                return [v.tolist() for v in model(docs)]
        except (OSError, RuntimeError, ValueError, httpx.HTTPError) as exc:
            raise StudyError(
                "MiniLM could not load. Check the first-run download and local model cache."
            ) from exc

    def add_documents(self, text, source="document"):
        digest = sha256(text.strip().encode()).hexdigest()
        if not text.strip() or digest in self.sources:
            return 0
        chunks = self.chunk_text(text)
        if self.get_count() + len(chunks) > 1200:
            raise StudyError(
                "Session limit is 1,200 chunks. Split the material or clear the library."
            )
        vectors = self.embed(chunks)
        client, _, ChromaError = resources()
        try:
            if self.collection is None and client is None:
                from .minilm import MemoryCollection

                self.backend = "MiniLM · in-memory cosine search"
                self.collection = MemoryCollection()
            if self.collection is None:
                self.backend = "MiniLM · ChromaDB"
                self.collection = client.create_collection(
                    self.name,
                    metadata={"hnsw:space": "cosine"},
                    embedding_function=None,
                )
                self._release = weakref.finalize(self, release, client, self.name)
                self._release.atexit = False
            self.collection.upsert(
                ids=[f"{digest}-{i}" for i in range(len(chunks))],
                documents=chunks,
                embeddings=vectors,
                metadatas=[
                    {"source": source, "chunk": i + 1} for i in range(len(chunks))
                ],
            )
        except (ChromaError, ValueError, RuntimeError) as exc:
            raise StudyError("Chroma could not store these sections.") from exc
        self.sources.add(digest)
        return len(chunks)

    def get_count(self):
        return self.collection.count() if self.collection is not None else 0

    def clear_collection(self):
        if self._release:
            self._release()
        self.__init__()
        return True

    def search(self, query, top_k=5):
        if not query.strip():
            raise StudyError("Enter a search term.")
        if not self.get_count():
            return []
        _, _, ChromaError = resources()
        try:
            result = self.collection.query(
                query_embeddings=self.embed([query]),
                n_results=min(self.get_count(), max(1, top_k)),
            )
        except (ChromaError, RuntimeError) as exc:
            raise StudyError("Could not search this collection.") from exc
        return [
            {"content": d, "metadata": m, "distance": v}
            for d, m, v in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    @staticmethod
    def context(rows):
        return "\n\n".join(
            f"[{r['metadata']['source']} §{r['metadata']['chunk']}] {r['content']}"
            for r in rows
        )

    def rag_retrieve(self, question, top_k=3):
        return self.context(self.search(question, top_k))
