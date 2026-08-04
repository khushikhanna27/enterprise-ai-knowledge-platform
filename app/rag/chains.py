"""
LangChain-based generation chains, all grounded in retrieved/stored content
so answers stay traceable to source documents rather than the model's
unconstrained knowledge.
"""
from typing import List
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.config import settings
from app.rag.embeddings import require_openai


def _get_chat_model(temperature: float = 0.2):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=settings.CHAT_MODEL, temperature=temperature, api_key=settings.OPENAI_API_KEY)


QA_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are an enterprise knowledge assistant. Answer the user's question "
     "using ONLY the context provided below. If the context doesn't contain "
     "the answer, say you don't have enough information in the indexed "
     "documents rather than guessing. Cite which document each fact comes "
     "from using the document titles given.\n\nContext:\n{context}"),
    ("human", "{question}"),
])

SUMMARY_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You write clear, concise executive summaries of internal documents "
     "for busy team members. Summarize the following document in 3-5 "
     "sentences, capturing the key points and any action items."),
    ("human", "{document_text}"),
])

FAQ_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You generate frequently-asked-questions for internal documentation. "
     "Given the document below, produce {n} question-and-answer pairs that "
     "team members would realistically ask, with answers grounded strictly "
     "in the document content. Respond ONLY as a JSON array of objects with "
     "keys 'question' and 'answer', and nothing else."),
    ("human", "{document_text}"),
])


def answer_question(question: str, retrieved_chunks: List[dict]) -> str:
    require_openai()
    if not retrieved_chunks:
        return ("I couldn't find any relevant content in the indexed documents "
                 "for this workspace to answer that question.")

    context = "\n\n".join(
        f"[Source: {c['document_title']}]\n{c['chunk_content']}"
        for c in retrieved_chunks
    )
    chain = QA_PROMPT | _get_chat_model() | StrOutputParser()
    return chain.invoke({"context": context, "question": question})


def summarize_document(document_text: str) -> str:
    require_openai()
    from app.rag.chunking import chunk_text

    chunks = chunk_text(document_text, chunk_size=3000, overlap=0)
    if len(chunks) <= 1:
        chain = SUMMARY_PROMPT | _get_chat_model() | StrOutputParser()
        return chain.invoke({"document_text": document_text})

    # Map-reduce: summarize each chunk, then summarize the summaries.
    chain = SUMMARY_PROMPT | _get_chat_model() | StrOutputParser()
    partial_summaries = [chain.invoke({"document_text": c}) for c in chunks]
    combined = "\n\n".join(partial_summaries)
    return chain.invoke({"document_text": combined})


def generate_faqs(document_text: str, n: int = 5) -> List[dict]:
    require_openai()
    import json

    chain = FAQ_PROMPT | _get_chat_model(temperature=0.4) | StrOutputParser()
    raw = chain.invoke({"document_text": document_text, "n": n})

    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
    try:
        parsed = json.loads(raw)
        return [{"question": item["question"], "answer": item["answer"]} for item in parsed]
    except (json.JSONDecodeError, KeyError, TypeError):
        # Fall back to a single item so the caller still gets something
        # sensible instead of a hard failure if the model didn't return
        # strict JSON.
        return [{"question": "Summary", "answer": raw}]
