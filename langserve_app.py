from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from youtube_transcript_api import TranscriptsDisabled, YouTubeTranscriptApi
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_huggingface import HuggingFaceEndpointEmbeddings
from langserve import add_routes
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()

STORES_DIR = Path(__file__).parent / "vectorstores"
STORES_DIR.mkdir(exist_ok=True)

PROMPT = PromptTemplate(
    template=(
        "You are a helpful assistant. Answer ONLY from the provided transcript context. "
        "If the context is insufficient, say you don't know.\n\n"
        "{context}\n\nQuestion: {question}"
    ),
    input_variables=["context", "question"],
)


class IndexInput(BaseModel):
    videoId: str = Field(..., description="YouTube video id")


class IndexOutput(BaseModel):
    vectorStoreId: Optional[str] = Field(None, description="Saved vector store id")
    chunkCount: Optional[int] = Field(None, description="Number of chunks indexed")
    transcriptSample: Optional[str] = Field(None, description="First 500 chars of transcript")
    error: Optional[str] = None
    message: Optional[str] = None


class ChatInput(BaseModel):
    vectorStoreId: str = Field(..., description="ID returned from index")
    message: str = Field(..., description="User question")


class ChatSource(BaseModel):
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatOutput(BaseModel):
    answer: str
    sources: List[ChatSource]


def _chunk_text(chunk: Any) -> str:
    if isinstance(chunk, dict):
        return chunk.get("text", "")
    return getattr(chunk, "text", "") or ""


def _validate_keys() -> None:
    missing: List[str] = []
    if not os.getenv("GEMINI_API_KEY"):
        missing.append("GEMINI_API_KEY")
    if not os.getenv("HUGGINGFACEHUB_API_TOKEN"):
        missing.append("HUGGINGFACEHUB_API_TOKEN")
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")


def _get_embeddings() -> HuggingFaceEndpointEmbeddings:
    return HuggingFaceEndpointEmbeddings(
        model="sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
    )


def _get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(model="gemini-3-flash-preview")

def _content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    # Gemini responses can be list[dict] parts
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                if "text" in part and isinstance(part["text"], str):
                    parts.append(part["text"])
                elif "content" in part and isinstance(part["content"], str):
                    parts.append(part["content"])
            elif isinstance(part, str):
                parts.append(part)
        return "\n".join(parts)
    return str(content)


def index_video(inputs: Dict[str, Any]) -> Dict[str, Any]:
    _validate_keys()
    video_id = inputs.get("videoId")
    if not video_id:
        raise ValueError("videoId is required")

    api = YouTubeTranscriptApi()
    transcript_list = None
    used_hindi = False
    try:
        transcript_list = api.fetch(video_id, languages=["hi"])
        used_hindi = True
    except TranscriptsDisabled as exc:
        return {"error": "transcripts_disabled", "message": str(exc)}
    except Exception:
        # Fall back to English if Hindi is unavailable
        transcript_list = None

    if transcript_list is None:
        try:
            transcript_list = api.fetch(video_id, languages=["en"])
            used_hindi = False
        except TranscriptsDisabled as exc:
            return {"error": "transcripts_disabled", "message": str(exc)}

    if transcript_list is None:
        return {"error": "no_transcript", "message": "No transcript found in Hindi or English"}

    transcript = " ".join(_chunk_text(chunk) for chunk in transcript_list)
    info_msg = "Hindi transcript used" if used_hindi else "English transcript used"

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    docs = splitter.create_documents([transcript])

    embeddings = _get_embeddings()
    vector_store = FAISS.from_documents(docs, embeddings)

    store_id = f"{video_id}_{uuid.uuid4().hex[:8]}"
    store_path = STORES_DIR / store_id
    vector_store.save_local(str(store_path))

    return {
        "vectorStoreId": store_id,
        "chunkCount": len(docs),
        "transcriptSample": transcript[:500],
        "message": info_msg,
    }


def _load_store(store_id: str) -> FAISS:
    store_path = STORES_DIR / store_id
    if not store_path.exists():
        raise FileNotFoundError(f"Vector store {store_id} not found")
    embeddings = _get_embeddings()
    return FAISS.load_local(
        str(store_path),
        embeddings,
        allow_dangerous_deserialization=True,
    )


def chat(inputs: Dict[str, Any]) -> Dict[str, Any]:
    _validate_keys()
    store_id = inputs.get("vectorStoreId")
    question = inputs.get("message")
    if not store_id or not question:
        raise ValueError("vectorStoreId and message are required")

    vector_store = _load_store(store_id)
    retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 4})
    docs = retriever.invoke(question)

    context_text = "\n\n".join(doc.page_content for doc in docs)
    llm = _get_llm()
    answer = llm.invoke(PROMPT.format(context=context_text, question=question))
    answer_text = _content_to_text(getattr(answer, "content", answer))

    return {
        "answer": answer_text,
        "sources": [
            {
                "text": doc.page_content,
                "metadata": getattr(doc, "metadata", {}) or {},
            }
            for doc in docs
        ],
    }


app = FastAPI(title="LangServe YouTube RAG")

# Allow browser requests from local files / localhost without auth
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

add_routes(
    app,
    RunnableLambda(index_video).with_types(
        input_type=IndexInput,
        output_type=IndexOutput,
    ),
    path="/routines/index",
)

add_routes(
    app,
    RunnableLambda(chat).with_types(
        input_type=ChatInput,
        output_type=ChatOutput,
    ),
    path="/routines/chat",
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
