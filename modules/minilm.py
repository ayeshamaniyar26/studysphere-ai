"""Run all-MiniLM-L6-v2 on CPU using Chroma's published ONNX artifact."""

import os
import tarfile
from hashlib import sha256
from pathlib import Path

import numpy as np
import requests

from .text_processing import StudyError

URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
CHECKSUM = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"


class MiniLM:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        root = Path(
            os.environ.get(
                "STUDY_MODEL_DIR", Path(__file__).resolve().parents[1] / ".models"
            )
        )
        root.mkdir(parents=True, exist_ok=True)
        archive = root / "minilm.tar.gz"
        if not archive.exists():
            res = requests.get(URL, timeout=(10, 90))
            res.raise_for_status()
            if sha256(res.content).hexdigest() != CHECKSUM:
                raise StudyError("MiniLM download failed integrity verification.")
            archive.write_bytes(res.content)
        if sha256(archive.read_bytes()).hexdigest() != CHECKSUM:
            raise StudyError(
                "Remove the incomplete MiniLM download from .models and retry."
            )
        with tarfile.open(archive) as tf:
            self.tokenizer = Tokenizer.from_str(
                tf.extractfile("onnx/tokenizer.json").read().decode()
            )
            self.tokenizer.enable_truncation(max_length=256)
            self.tokenizer.enable_padding()
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 2
            self.model = ort.InferenceSession(
                tf.extractfile("onnx/model.onnx").read(),
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )

    def __call__(self, docs):
        vectors = []
        for start in range(0, len(docs), 16):
            batch = self.tokenizer.encode_batch(docs[start : start + 16])
            ids = np.array([v.ids for v in batch], dtype=np.int64)
            mask = np.array([v.attention_mask for v in batch], dtype=np.int64)
            hidden = self.model.run(
                None,
                {
                    "input_ids": ids,
                    "attention_mask": mask,
                    "token_type_ids": np.zeros_like(ids),
                },
            )[0]
            pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(
                axis=1, keepdims=True
            )
            vectors.extend(
                pooled
                / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            )
        return vectors


class MemoryCollection:
    """Exact cosine search for a small, session-local corpus."""

    def __init__(self):
        self.rows = {}

    def count(self):
        return len(self.rows)

    def upsert(self, ids, documents, embeddings, metadatas):
        self.rows.update(zip(ids, zip(documents, embeddings, metadatas)))

    def query(self, query_embeddings, n_results):
        docs, vectors, meta = zip(*self.rows.values())
        distances = 1 - np.asarray(vectors) @ np.asarray(query_embeddings[0])
        selected = distances.argsort()[:n_results]
        return {
            k: [[values[i] for i in selected]]
            for k, values in [
                ("documents", docs),
                ("metadatas", meta),
                ("distances", distances.tolist()),
            ]
        }
