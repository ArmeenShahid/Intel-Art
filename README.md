# Intel Art V1
1. Install Python 3.10+.
2. Open this folder in VS Code.
3. Create and activate a virtual environment.
4. Run: pip install -r requirements.txt
5. Copy `.env.example` to `.env`.
6. Add GEMINI_API_KEY if you want Gemini; otherwise the demo generator works locally.
7. Run: uvicorn app.main:app --reload
8. Open http://127.0.0.1:8000

This MVP includes: questionnaire, local RAG knowledge base, optional Gemini integration, creative brief generation, color/symbol/story/composition guidance, SQLite project storage, and a dashboard.
