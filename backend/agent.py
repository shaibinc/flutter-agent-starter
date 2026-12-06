"""A small Claude agent with three tools, driven by the SDK's tool runner."""

from __future__ import annotations

import ast
import datetime as dt
import json
import operator
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import anthropic
from anthropic import beta_tool

MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
NOTES_FILE = Path(__file__).parent / "notes.json"

SYSTEM = """You are a helpful assistant inside a mobile app.
Use the tools when they help: the clock for dates and times, the calculator for any arithmetic,
and the notes tools to save or find the user's notes. Keep answers short enough to read on a phone."""

client = anthropic.Anthropic()


# ---------- Tools ----------

@beta_tool
def current_time(timezone: str = "UTC") -> str:
    """Get the current date and time.

    Args:
        timezone: IANA time zone name, for example Asia/Qatar or Europe/London.
    """
    try:
        now = dt.datetime.now(ZoneInfo(timezone))
    except Exception:
        return f"Unknown time zone: {timezone}"
    return now.strftime("%A %d %B %Y, %H:%M (%Z)")


_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers and + - * / % ** are allowed")


@beta_tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression exactly.

    Args:
        expression: Arithmetic using numbers, parentheses and + - * / % **, for example (1200 * 12) / 3.
    """
    try:
        return str(_eval(ast.parse(expression, mode="eval").body))
    except Exception as e:  # bad input goes back to the model as text
        return f"Could not evaluate: {e}"


def _load_notes() -> list[str]:
    return json.loads(NOTES_FILE.read_text()) if NOTES_FILE.exists() else []


@beta_tool
def save_note(text: str) -> str:
    """Save a short note for the user.

    Args:
        text: The note to save.
    """
    notes = _load_notes()
    notes.append(text)
    NOTES_FILE.write_text(json.dumps(notes, indent=2))
    return f"Saved. The user now has {len(notes)} notes."


@beta_tool
def search_notes(query: str) -> str:
    """Find the user's saved notes that contain a word or phrase. Use an empty query to list all notes.

    Args:
        query: Word or phrase to look for, case-insensitive.
    """
    hits = [n for n in _load_notes() if query.lower() in n.lower()]
    return json.dumps(hits) if hits else "No matching notes."


TOOLS = [current_time, calculator, save_note, search_notes]


# ---------- Agent ----------

def run_agent(messages: list[dict]) -> dict:
    """Run one user turn. Returns the reply text and the tools that were called."""
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        tools=TOOLS,
        messages=messages,
        thinking={"type": "adaptive"},
        output_config={"effort": "low"},  # chat-style turns: fast and cheap
        max_iterations=8,
        # If a safety classifier declines, the API retries on a suitable model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )

    steps: list[dict] = []
    final = None
    for message in runner:
        final = message
        for block in message.content:
            if block.type == "tool_use":
                steps.append({"tool": block.name, "input": block.input})

    if final is None or final.stop_reason == "refusal":
        return {"reply": "Sorry, I can't help with that one.", "steps": steps}
    text = "".join(b.text for b in final.content if b.type == "text")
    return {"reply": text.strip(), "steps": steps}
