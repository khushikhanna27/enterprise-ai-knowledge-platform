"""
Thin wrapper around LangChain's OpenAI embeddings client. Centralizing this
means every caller gets the same model/config and the same clear error if
no API key is configured, instead of a cryptic exception from deep inside
LangChain.
"""
from typing import List
from fastapi import HTTPException, status

from app.config import settings, openai_configured


def _get_embeddings_client():
    from langchain_openai import OpenAIEmbeddings
    return OpenAIEmbeddings(model=settings.EMBEDDING_MODEL, api_key=settings.OPENAI_API_KEY)


def require_openai():
    if not openai_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OPENAI_API_KEY is not configured on the server. "
                   "Set it in your .env file to enable embeddings and AI features.",
        )


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Embeds a batch of text chunks. Raises 503 if OpenAI isn't configured."""
    require_openai()
    if not texts:
        return []
    client = _get_embeddings_client()
    return client.embed_documents(texts)


def embed_query(text: str) -> List[float]:
    require_openai()
    client = _get_embeddings_client()
    return client.embed_query(text)
