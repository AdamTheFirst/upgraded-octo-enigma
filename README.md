# Senior AI Engineer Assessment

Small FastAPI project for a mini internal chat assistant using OpenAI tool calling.

The assistant exposes one chat endpoint, lets the model decide whether to call a tool, executes the tool only when requested, sends the tool result back to the model, and returns a fixed response shape.

## Requirements

- Python 3.10+
- OpenAI API key

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY`.

## Environment Variables

- `OPENAI_API_KEY`: OpenAI API key. Required for real `/chat` calls.
- `OPENAI_MODEL`: model used for chat completions. Defaults to `gpt-4.1-mini`.
- `LLM_TIMEOUT_SECONDS`: timeout for OpenAI requests. Defaults to `20`.

## Run Locally

```bash
uvicorn app.main:app --reload
```

Chat request:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"What is the PTO policy?"}'
```

## Example Response With Tool Call

```json
{
  "reply": "Full-time employees receive 20 PTO days per year. Requests should be submitted at least two weeks in advance when possible.",
  "tool_called": "search_knowledge_base",
  "tool_result": {
    "answer": "Full-time employees receive 20 PTO days per year. Requests should be submitted at least two weeks in advance when possible.",
    "source": "kb:pto"
  },
  "model": "gpt-4.1-mini"
}
```

## Example Response Without Tool Call

```json
{
  "reply": "Hello. How can I help?",
  "tool_called": null,
  "tool_result": null,
  "model": "gpt-4.1-mini"
}
```

## Run Tests

```bash
pytest
```

The tests mock the service layer so they do not call the real OpenAI API.

## Design Notes

- The main request path is async from the FastAPI endpoint through the OpenAI client call and tool execution.
- `search_knowledge_base` is intentionally mocked because this assessment focuses on LLM tool calling, async flow, timeout handling, and structured responses.
- The tool registry is a small dictionary mapping model-requested tool names to async Python functions.
- Provider and timeout errors are converted into controlled HTTP responses without leaking stack traces.
- The service intentionally handles one tool call per request because the assessment only requires at least one callable tool and the goal is a clear, explainable async flow.
- With more time, I would support multiple sequential or parallel tool calls with a small loop and stricter tool-result aggregation.

## What I Would Improve With More Time

- Replace the mock knowledge base with embeddings, vector search, or a real internal knowledge source.
- Add richer integration tests around mocked OpenAI tool-call payloads.
- Add request tracing and structured logging for production debugging.