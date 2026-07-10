from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import session as dbsession
from app.db.models import QueryLog
from app.llm import client as llm_client
from app.llm import prompts
from app.vault import retriever

router = APIRouter()


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[str]
    tool_calls: list[dict]


@router.post("/query", response_model=QueryResponse)
def post_query(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question required")
    start = time.time()
    messages = [
        {"role": "system", "content": prompts.QUERY_SYSTEM},
        {"role": "user", "content": req.question},
    ]
    try:
        result = llm_client.chat(messages)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"LLM error: {exc}")

    sources = []
    for tc in result["tool_calls_made"]:
        if tc["name"] == "search_vault" and isinstance(tc["result"], list):
            sources.extend(r.get("path", "") for r in tc["result"])
    sources = [s for s in sources if s]

    session = dbsession.get_session_factory()()
    try:
        session.add(
            QueryLog(
                question=req.question,
                answer=result["text"],
                route="agentic",
                tool_calls=result["tool_calls_made"],
                latency_ms=int((time.time() - start) * 1000),
                tokens_in=result["usage"]["tokens_in"],
                tokens_out=result["usage"]["tokens_out"],
            )
        )
        session.commit()
    finally:
        session.close()

    return QueryResponse(answer=result["text"], sources=sources, tool_calls=result["tool_calls_made"])
