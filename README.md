# StudySphere AI

[Open StudySphere on Streamlit](https://studysphere-ai.streamlit.app/) · [Study workflow](#study-workflow) · [Screenshots](#screenshots)

Turn notes, slides, scans and public links into a study session. Select **Groq** or **Gemini** before generating new material. Changing providers keeps existing results until you generate again.

![StudySphere workspace](screenshots/workspace.png)

## Quick start

Use Python 3.13 in PowerShell from the extracted folder.

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8515

Create a private `.env` beside `app.py`. For Streamlit Community Cloud use the app's private Secrets editor. Store the following as top-level settings and supply only the provider keys you use.

```toml
GROQ_API_KEY = ""
GEMINI_API_KEY = ""
LLM_BACKEND = "groq"
```

[Groq keys](https://console.groq.com/keys) · [Gemini keys](https://aistudio.google.com/apikey)

Do not commit keys or upload private material to a public repository. Restart after changing secrets. Use `GROQ_MODEL` or `GEMINI_MODEL` to override the defaults of `openai/gpt-oss-20b` and `gemini-3.1-flash-lite`. Access and quotas depend on your account.

## Study workflow

1. Upload PDF, DOCX, PPTX, TXT, PNG or JPEG files, paste notes or analyze a public URL. YouTube requires accessible captions. URL analysis provides a summary to the remaining tools.
2. Preview extracted text. Select **Add to knowledge base** to enable cross-document semantic search. The first use downloads an 83 MB MiniLM archive with checksum verification. Set `STUDY_MODEL_DIR` to use a different model cache.
3. Generate summaries, practice or timed quizzes, and flashcards. Use the tutor directly or search the knowledge base. Self-correction requests a second search query, filters results by cosine distance and asks the model to check its draft. It consumes extra requests and can still make mistakes.
4. Use Listen for speech, Copy text for a copyable view, or start the focus timer. Clear the knowledge base when finished. To clear uploaded text too, remove the uploads or close the session.

## Screenshots

### Practice with flashcards

Try answering before you flip the card. Mark cards as studied to track your progress.

| Question | Answer |
| --- | --- |
| ![Question side of a biology flashcard](screenshots/study_flashcards.png) | ![Answer side with study progress](screenshots/answer.png) |

### Ask the tutor

Follow numbered citations to the sections used in the answer. Expand **How this answer was built** for search and review details.

![Tutor answer with a citation to the uploaded biology notes](screenshots/ai_tutor.png)

### Read in dark mode

![Extracted notes in the dark preview](screenshots/reading.png)

<details>
<summary>More appearance options</summary>

![Workspace in dark mode](screenshots/workspace-dark.png)
![Tutor in a custom theme](screenshots/custom-tutor.png)

</details>

## Limits and privacy

- File limit 20 MB, batch limit 40 MB and 12 files. Split PDFs above 150 pages or 12 scanned pages. Extraction is capped at one million characters per file. OCR recognizes text, not diagram meaning. Review scans before generating answers.
- The library holds up to 1,200 chunks per session. ChromaDB is ephemeral with an independent collection per session. If its native imports are unavailable, exact in-memory cosine search uses the same MiniLM vectors. The sidebar shows the active backend after indexing.
- Long inputs are sampled when generating study aids. AI sends excerpts, questions and relevant history to the selected provider. Speech sends up to 2,500 characters to gTTS. Public URL requests contact the chosen site. Avoid confidential or sensitive documents.
- For Linux install the Tesseract packages in `packages.txt`. Windows can use Tesseract from PATH, `TESSERACT_CMD`, or RapidOCR if absent. Model download, memory availability and outbound network policies affect hosting.

## Verification

In the activated virtual environment run `python -m pip install pytest` then `python -m pytest -q`. Run `python check_models.py` separately for live status checks that consume API quota.

For Streamlit Community Cloud, select branch `main`, entry point `app.py` and Python 3.13. Configure the provider keys in **Settings → Secrets** to enable AI generation.

**Ayesha Maniyar** · [GitHub](https://github.com/ayeshamaniyar26/studysphere-ai) · [MIT license](LICENSE)
