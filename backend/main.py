"""FastAPI server the Flutter app talks to."""

from __future__ import annotations

from typing import Literal

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

load_dotenv()

from agent import run_agent  # noqa: E402  (needs the env loaded first)

app = FastAPI(title="Flutter agent starter")


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: list[Turn]


class Step(BaseModel):
    tool: str
    input: dict


class ChatResponse(BaseModel):
    reply: str
    steps: list[Step]


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    if not req.messages or req.messages[-1].role != "user":
        raise HTTPException(400, "The last message must come from the user.")
    try:
        result = await run_in_threadpool(run_agent, [m.model_dump() for m in req.messages])
    except anthropic.RateLimitError:
        raise HTTPException(429, "Too many requests. Try again in a moment.")
    except anthropic.APIStatusError as e:
        raise HTTPException(502, f"Model error: {e.status_code}")
    except anthropic.APIConnectionError:
        raise HTTPException(503, "Could not reach the model.")
    return ChatResponse(**result)
