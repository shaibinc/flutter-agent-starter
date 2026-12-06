# Flutter Agent Starter

**A minimal, forkable template for putting an AI agent inside a mobile app.** A Flutter chat app talks to a small Python backend, where Claude decides which tools to call (clock, calculator, notes) and loops until it has an answer. The app shows which tools ran for every reply.

<!-- TODO: GIF of a chat where the agent calls the calculator and the notes tool -->

## What it shows

- **The agent lives on the server, not in the app.** The API key never ships inside the APK or IPA, and you can change tools or models without an app release.
- **Tool use with the Anthropic SDK's tool runner.** Tools are plain Python functions with type hints and docstrings; the SDK builds the schemas and runs the loop.
- **A thin, typed contract between app and agent.** One `POST /chat` endpoint takes the conversation and returns `reply` plus the `steps` (tools called), so the UI can show the agent's work.

## Architecture

```mermaid
flowchart LR
  A["Flutter app<br/>chat UI"] -->|"POST /chat<br/>conversation"| B["FastAPI backend"]
  B --> C["Tool runner loop"]
  C <-->|"messages + tool results"| D["Claude API"]
  C --> T1["current_time"]
  C --> T2["calculator"]
  C --> T3["save_note / search_notes"]
  B -->|"reply + steps"| A
```

## Run it

**1. Backend** (Python 3.10+)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add ANTHROPIC_API_KEY, or run `ant auth login` once instead
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**2. App** (Flutter 3.24+)

```bash
cd app
flutter create . --platforms=android,ios   # generates the platform folders, keeps lib/
flutter pub get
flutter run                                 # Android emulator reaches the backend at 10.0.2.2:8000
# On a real phone: flutter run --dart-define=API_URL=http://<your-computer-ip>:8000
```

For plain-HTTP testing on a real Android device, allow cleartext traffic for your local IP, or put the backend behind HTTPS.

## Add your own tool

```python
@beta_tool
def get_order_status(order_id: str) -> str:
    """Look up the status of an order.

    Args:
        order_id: The order number the user gave.
    """
    return my_backend.lookup(order_id)

TOOLS = [current_time, calculator, save_note, search_notes, get_order_status]
```

That's all: the docstring becomes the tool description the model reads, so write it for the model.

## Interesting decisions

**Low effort for chat.** Chat turns run at `effort: "low"` with adaptive thinking: quick answers, with the model still thinking when a question needs it. Raise it for harder agent tasks.

**Errors are answers, not crashes.** A tool that gets bad input returns a sentence explaining why, and the model recovers on its own. The server maps API errors to clear HTTP codes the app can show.

**Refusal fallback on.** If a safety check declines a request, the API retries on a suitable model within the same call, so the user rarely sees a dead end.

## Project layout

```
backend/agent.py    tools + the agent loop
backend/main.py     FastAPI endpoint and error mapping
app/lib/api.dart    HTTP client and the chat message model
app/lib/main.dart   chat screen with tool-call chips
```

## What's next

- Stream the reply token by token over SSE
- Sign-in, so each user gets their own notes
- A tool that calls a real API (calendar, orders, CRM)

## License

MIT
