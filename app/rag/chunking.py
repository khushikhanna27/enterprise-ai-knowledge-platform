"""
Splits document text into overlapping chunks sized in tokens (using
tiktoken so chunk boundaries line up with what the embedding/chat models
actually see), for embedding and retrieval.
"""
from typing import List

from app.config import settings

_encoding = None
_encoding_load_failed = False


def _get_encoding():
    """
    Lazily loads the tiktoken encoding on first use (not at import time),
    so the app can start even in environments without network access to
    fetch tiktoken's encoding file. Falls back to a simple whitespace-based
    approximation if tiktoken truly can't be loaded (e.g. fully offline).
    """
    global _encoding, _encoding_load_failed
    if _encoding is not None or _encoding_load_failed:
        return _encoding
    try:
        import tiktoken
        _encoding = tiktoken.get_encoding("cl100k_base")
    except Exception as e:
        print(f"[chunking] tiktoken encoding unavailable ({e}); falling back to word-based chunking")
        _encoding_load_failed = True
    return _encoding


def _fallback_chunk_by_words(text: str, chunk_size: int, overlap: int) -> List[str]:
    """~1 token ≈ 0.75 words, so scale the word window accordingly."""
    words = text.split()
    word_chunk_size = max(int(chunk_size * 0.75), 1)
    word_overlap = max(int(overlap * 0.75), 0)

    if len(words) <= word_chunk_size:
        return [text] if text.strip() else []

    chunks = []
    start = 0
    while start < len(words):
        end = min(start + word_chunk_size, len(words))
        chunk_str = " ".join(words[start:end])
        if chunk_str.strip():
            chunks.append(chunk_str)
        if end == len(words):
            break
        start = end - word_overlap
    return chunks


def chunk_text(text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
    chunk_size = chunk_size or settings.CHUNK_SIZE_TOKENS
    overlap = overlap or settings.CHUNK_OVERLAP_TOKENS

    encoding = _get_encoding()
    if encoding is None:
        return _fallback_chunk_by_words(text, chunk_size, overlap)

    tokens = encoding.encode(text)
    if len(tokens) <= chunk_size:
        return [text] if text.strip() else []

    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunk_tokens = tokens[start:end]
        chunk_str = encoding.decode(chunk_tokens)
        if chunk_str.strip():
            chunks.append(chunk_str)
        if end == len(tokens):
            break
        start = end - overlap  # step forward, leaving `overlap` tokens of context
    return chunks
