from .file_loader import FileLoader
from .gemini_processor import GeminiProcessor
from .text_processing import StudyError
from .vector_store import VectorStore


class RAGPipeline:
    def __init__(self):
        self.loader = FileLoader()
        self.gemini = GeminiProcessor()
        self.vector_store = VectorStore()
        self.trace = []

    def process_single_file(self, file):
        return self.loader.extract(file.name, file.getvalue())

    def process_multiple_files(self, files):
        return self.loader.load_multiple_files(files)

    def add_to_vectorstore(self, text, source="document"):
        return self.vector_store.add_documents(text, source)

    def get_vectorstore_stats(self):
        return {"total_chunks": self.vector_store.get_count()}

    def clear_vectorstore(self):
        self.trace = []
        return self.vector_store.clear_collection()

    def rag_query(self, question, use_self_correction=True, history=""):
        if not question.strip():
            raise StudyError("Enter a question.")
        store = self.vector_store
        query = (
            (history[-350:] + " " + question).strip()
            if len(question.split()) < 7
            else question
        )
        first = store.search(query, 3)
        if not first:
            raise StudyError("Add material to the knowledge base first.")
        self.trace = ["Retrieved " + str(len(first)) + " sections"]
        rows = list(first)
        if use_self_correction:
            rewrite = self.gemini.generate(
                "Rewrite this question as one short semantic search query, preserving the key terms. Output only the query. "
                + query,
                800,
            )[:320].strip()
            extra = store.search(rewrite, 5)
            self.trace.append("Second search · " + rewrite)
            rows.extend(extra)
        distinct = {}
        for row in sorted(rows, key=lambda r: r["distance"]):
            if row["distance"] <= 0.72:
                distinct.setdefault(row["content"], row)
        evidence = list(distinct.values())[:5]
        unit = "section" if len(evidence) == 1 else "sections"
        self.trace.append(f"{len(evidence)} {unit} met the similarity threshold")
        if not evidence:
            return "I could not find enough relevant evidence in this knowledge base."
        prompt = question + (
            "\nPrevious turns for context only: " + history[-1200:] if history else ""
        )
        answer = self.gemini.tutor_mode(prompt, store.context(evidence[:3]))
        if use_self_correction:
            answer = self.gemini.refine_answer(prompt, answer, store.context(evidence))
            self.trace.append("Checked the draft against the retrieved sections")
        return answer

    def semantic_search(self, query, top_k=5):
        return self.vector_store.search(query, top_k)

    def generate_summary(self, text, style="short", length=150):
        return self.gemini.generate_summary(text, style, length)

    def generate_quiz(self, text, num_questions=5, difficulty="medium"):
        return self.gemini.generate_quiz(text, num_questions, difficulty)

    def generate_flashcards(self, text, num_cards=10):
        return self.gemini.generate_flashcards(text, num_cards)

    def explain_image_content(self, ocr_text):
        return self.gemini.explain_image(ocr_text)
