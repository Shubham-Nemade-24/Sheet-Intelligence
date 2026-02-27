"""
RAG retriever — per-user question answering.
"""

import logging
from typing import Optional

from app.services.llm import call_llm
from app.rag.vector_store import search

logger = logging.getLogger(__name__)

QA_SYSTEM_PROMPT = """You are a precise data Q&A assistant.
Answer ONLY using the provided context from the user's Google Sheet data.
If the answer is not found in the context, say so clearly.
Do not hallucinate or make up data.
Cite specific row numbers when possible."""

QA_USER_PROMPT = """Context from sheet data:
{context}

Question: {question}

Answer based ONLY on the context above:"""


def retrieve_and_answer(
    user_id: int,
    sheet_id: int,
    question: str,
    top_k: int = 5,
) -> dict:
    """
    Retrieve relevant data and answer using LLM.

    Returns:
        dict with keys: answer, sources, found_results
    """
    # Search
    results = search(user_id, sheet_id, question, top_k=top_k)

    if not results:
        return {
            "answer": "No data indexed yet for this sheet. Please rebuild the index first.",
            "sources": [],
            "found_results": False,
        }

    # Build context
    context_parts = []
    sources = []
    for doc_text, score in results:
        context_parts.append(doc_text)
        sources.append({"text": doc_text, "score": round(score, 3)})

    context = "\n\n".join(context_parts)

    # Call LLM
    prompt = QA_USER_PROMPT.format(context=context, question=question)

    try:
        answer = call_llm(prompt, system_prompt=QA_SYSTEM_PROMPT)
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        answer = f"Failed to generate answer: {str(e)}"

    return {
        "answer": answer,
        "sources": sources,
        "found_results": True,
    }
