# Walkthrough Notes — Mini AI Agent Assessment

## 1. 60-Second Project Explanation

This is a small FastAPI app with one endpoint: `POST /chat`. It accepts a user message, sends it to OpenAI using the async SDK, lets the model decide whether to call a tool, optionally executes a mocked internal knowledge-base tool, sends the tool result back to the model, and returns a fixed JSON response.

I kept it intentionally small because the assessment is about fundamentals: async flow, tool calling, structured responses, clean error handling, and code I can explain. There is no LangChain, vector database, auth, database, Docker, or extra infrastructure. The knowledge base is mocked because the goal is the tool-calling loop, not building a real retrieval system.

## 2. 3-Minute Code Walkthrough By File

### `app/main.py`

Defines the FastAPI app and the single `POST /chat` route. The route validates the request through Pydantic, calls `ChatService`, and maps expected service errors to simple HTTP responses: timeout to 504, provider/tool failures to 502, and unexpected errors to 500.

Talking point: "The route is thin. HTTP handling stays here, and the LLM workflow lives in the service."

### `app/config.py`

Loads `OPENAI_API_KEY`, `OPENAI_MODEL`, and `LLM_TIMEOUT_SECONDS` from environment variables using `pydantic-settings`. The default model is `gpt-4.1-mini`.

Talking point: "Secrets and runtime config come from the environment, not from hardcoded values."

### `app/schemas.py`

Defines `ChatRequest` and `ChatResponse`. `ChatRequest` rejects empty or whitespace-only messages. `ChatResponse` keeps successful responses consistent with `reply`, `tool_called`, `tool_result`, and `model`.

Talking point: "Pydantic makes the API contract explicit."

### `app/tools.py`

Defines the async `search_knowledge_base` mock tool, the OpenAI tool schema, and `TOOL_REGISTRY`. The mock data covers PTO, expenses, IT support, office hours, and onboarding.

Talking point: "The model sees the tool schema, and the app uses the registry to execute only known tools."

### `app/chat_service.py`

Contains the core flow. It sends the user message to OpenAI with the tool schema, checks whether the model requested a tool, executes one requested tool call, sends the tool result back to OpenAI, and returns the final `ChatResponse`.

Talking point: "The important part is the two-step model interaction: first call with tools available, then final call after tool output."

### `app/errors.py`

Defines small custom exceptions: a base service error, timeout error, and provider error.

Talking point: "I kept the error model small and only separated the cases the API maps differently."

### `tests/test_chat.py`

Tests request validation, response shape, tool-call-shaped API responses, no-tool-shaped API responses, timeout/provider error mapping, and the actual service tool-call path with a fake async OpenAI client.

Talking point: "Tests do not hit the real OpenAI API, so they are deterministic and cheap to run."

## 3. Exact Async Flow Explanation

1. A request enters `POST /chat`.
2. FastAPI/Pydantic validates `{ "message": "..." }`.
3. The endpoint awaits `service.chat(request.message)`.
4. `ChatService` awaits the first OpenAI chat completion call with `OPENAI_TOOLS` configured.
5. If the model answers directly, the service returns `ChatResponse` with `tool_called=None` and `tool_result=None`.
6. If the model returns a tool call, the service validates the tool name and arguments.
7. The service awaits the async tool function.
8. The service sends the tool result back to OpenAI in a second awaited chat completion call.
9. The final model reply is returned as `reply`, along with `tool_called`, `tool_result`, and `model`.

Where async is used: the FastAPI route is async, `ChatService.chat` is async, OpenAI calls are awaited, and `search_knowledge_base` is async. This matters because OpenAI calls are network I/O, and awaiting them avoids blocking the event loop.

## 4. Exact Tool-Calling Flow Explanation

1. `app/tools.py` defines the OpenAI function schema for `search_knowledge_base`.
2. `ChatService` sends that schema to OpenAI with `tool_choice="auto"`.
3. The app does not decide tool use with keyword matching.
4. The model either returns normal assistant content or a tool call.
5. If there is no tool call, the app returns the model answer directly.
6. If there is a tool call, the app checks that the tool name exists in `TOOL_REGISTRY`.
7. For `search_knowledge_base`, the app checks that `query` is a non-empty string.
8. The app executes the async tool and stores the result.
9. The result is sent back to OpenAI as a tool message.
10. The final model answer is returned to the user.

Important limitation: the service handles the first tool call only. It does not currently support multiple tool calls in one request.

## 5. Why I Did Not Use RAG, Vector DB, Or LangChain

I did not use RAG or a vector database because there is no real document corpus in this assessment. The brief allows a mocked tool, and adding retrieval infrastructure would make the project bigger without proving the core async tool-calling flow better.

I did not use LangChain or LlamaIndex because one endpoint and one tool do not need an orchestration framework. Direct SDK usage makes the message flow, tool call, and tool result handling easier to see and explain.

Tradeoff: this is less flexible than a full agent framework. That is intentional for this scope.

## 6. How I Handled Errors And Timeouts

- Empty or whitespace messages are rejected by Pydantic with a validation error.
- OpenAI calls are wrapped in `asyncio.wait_for` using `LLM_TIMEOUT_SECONDS`.
- Timeout errors become `LLMTimeoutError` and return HTTP 504.
- OpenAI API/connection errors become `LLMProviderError` and return HTTP 502.
- Missing OpenAI credentials are caught when the client is created and returned as a provider error.
- Unknown tool names return a controlled provider error.
- Invalid tool arguments return a controlled provider error.
- Unexpected exceptions return HTTP 500 with a generic message.

The API does not return stack traces. Responses stay simple and reviewer-friendly.

## 7. How Tests Work

- Tests use `pytest`, `pytest-asyncio`, and `httpx` ASGI transport.
- API tests override the FastAPI `get_chat_service` dependency with a stub service.
- Those API tests check validation, response shape, tool-call-shaped output, no-tool-shaped output, timeout handling, and provider error handling.
- One service-level test uses a fake async OpenAI client.
- That service test verifies the actual tool-call flow: fake model requests `search_knowledge_base`, the app executes it, sends the tool result back, and returns the final reply.
- Tests do not call the real OpenAI API because real calls cost money, require credentials, depend on the network, and can be nondeterministic.

## 8. Honest Limitations

- One tool call only. Acceptable here because the assessment requires at least one callable tool, not a full multi-tool agent.
- Mock knowledge base. Acceptable because the assessment allows mock tools.
- No auth or rate limiting. Acceptable because the brief did not ask for production security.
- No persistence or chat history. The endpoint is stateless by design.
- Limited observability. There is clean error handling, but no structured logging or metrics yet.
- Tests fake SDK behavior. Good for deterministic tests, but not a full provider contract test.
- Live `tool_choice="auto"` behavior is model-dependent. A policy-style prompt should trigger the tool, but the model can still choose to answer directly.

## 9. What I Would Improve With More Time

- Support multiple sequential or parallel tool calls with a small loop.
- Add more strongly typed tool argument validation.
- Replace the mock KB with a real internal search source.
- Add authentication, authorization, and rate limiting.
- Add structured logging, request IDs, metrics, and tracing.
- Add optional integration smoke tests gated by an API key.
- Add clearer handling for empty final model content.

## 10. Top 15 Likely Interview Questions With Short Answers

### 1. Walk me through the project.

It is a FastAPI app with one `/chat` endpoint. It validates a message, sends it to OpenAI with a tool schema, executes the tool only if the model requests it, sends the tool result back, and returns a fixed JSON response.

### 2. Why FastAPI?

FastAPI gives async route support and Pydantic validation with very little boilerplate. That fits a small API assessment well.

### 3. Why OpenAI?

The assessment allowed any provider, and OpenAI's official Python SDK has clear async and tool-calling support.

### 4. Why `AsyncOpenAI`?

The main work is network I/O. `AsyncOpenAI` lets the app await provider calls instead of blocking the event loop.

### 5. How does the model decide to call the tool?

The app sends the tool schema with `tool_choice="auto"`. The model chooses whether to answer directly or return a tool call.

### 6. Is the app using keyword matching to decide tool use?

No. The app does not inspect the user message to decide tool use. It waits for the model to request a tool call.

### 7. Why mock the knowledge base?

The brief allows mock tools. Mocking keeps the focus on async LLM tool calling rather than external data integration.

### 8. Why no RAG or vector database?

There is no real corpus to retrieve from. Adding vector search would be unnecessary complexity for this assessment.

### 9. Why no LangChain?

For one endpoint and one tool, direct SDK usage is clearer. LangChain would add abstraction without much benefit here.

### 10. What happens if OpenAI times out?

The OpenAI call is wrapped with `asyncio.wait_for`. A timeout becomes a controlled 504 response.

### 11. What happens if the model asks for an unknown tool?

The service checks `TOOL_REGISTRY`. If the tool name is not registered, it returns a controlled provider error through HTTP 502.

### 12. What happens if tool arguments are invalid?

The service parses the JSON arguments and checks that `query` is a non-empty string for `search_knowledge_base`. Bad arguments return a controlled error.

### 13. How do you keep the response shape consistent?

Successful responses use the `ChatResponse` Pydantic model, and both tool and no-tool branches return the same four fields.

### 14. Why do tests mock OpenAI?

Real OpenAI tests cost money, require credentials, depend on network availability, and can vary between runs. Mocked tests are stable and CI-friendly.

### 15. What would you improve next?

I would add multiple tool-call support, real knowledge-base search, stronger tool validation, auth/rate limiting, structured logging, and optional integration smoke tests.
