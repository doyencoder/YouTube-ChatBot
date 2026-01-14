# YouTube RAG Chatbot

A LangChain + Gemini + FAISS RAG backend (served via LangServe) with two clients:
- Chrome extension overlay on YouTube pages
- Web demo page for adding a video and chatting with its transcript

## What it does
- Fetches a YouTube video transcript
- Chunks text, embeds with Hugging Face MiniLM, stores in FAISS
- Exposes LangServe routines for indexing and chatting
- Frontends call these routines to let you ask grounded questions about the video

## Tech stack
- Backend: Python, LangChain, LangServe (FastAPI wrapper), FAISS, Hugging Face embeddings, Gemini LLM
- Frontend (web): Vanilla JS + HTML/CSS
- Frontend (extension): Chrome MV3 + vanilla JS/CSS
- Auth: none (local-only)

## Setup
1) Python env
```powershell
cd "c:\Users\Rajat Bansal\Desktop\Gen AI\Youtube Chatbot plugin"
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install langserve fastapi uvicorn langchain-google-genai langchain-community langchain-huggingface langchain-text-splitters youtube-transcript-api faiss-cpu python-dotenv sse_starlette
```

2) Environment variables (`.env` in project root)
```
GEMINI_API_KEY=your_key_here
HUGGINGFACEHUB_API_TOKEN=your_hf_token_here
```

## Run backend (LangServe)
```powershell
python langserve_app.py
```
Serves on http://localhost:8000

## Use the web demo
- Open `web/index.html` in your browser (double-click or `start web\index.html`).
- Paste a YouTube URL or ID, click Add Video, then chat.

## Use the Chrome extension
1) Ensure backend is running at http://localhost:8000.
2) Chrome → `chrome://extensions` → enable Developer mode → Load unpacked → pick `extension` folder.
3) Open a YouTube video page; the overlay appears. Click Add Video, then chat.

## LangServe endpoints (no auth)
- POST `/routines/index/invoke` with `{ "input": { "videoId": "<id>" } }`
  - Response: `{ vectorStoreId, chunkCount, transcriptSample }`
- POST `/routines/chat/invoke` with `{ "input": { "vectorStoreId": "<id>", "message": "your question" } }`
  - Response: `{ answer, sources }`

## RAG flow (indexing + retrieval)

![RAG Flow Diagram](assets/FlowChart.png)

## Possible improvements
1) Evaluation (RAG)
   - Ragas, LangSmith
   - Metrics: faithfulness, answer_relevancy, context_precision, context_recall
2) Indexing
   - Document ingestion, text splitting, vector store choices
3) Retrieval
   - Pre: query rewriting, multi-query, domain routing
   - During: MMR, hybrid retrieval, reranking
   - Post: contextual compression
4) Augmentation
   - Prompt templating, answer grounding, context window optimization
5) Generation
   - Answer with citation, guard railing
6) System design
   - Multimodal, agentic, memory-based
