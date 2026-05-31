# Interview Prep — Mini AI Agent Assessment

## 1. Project Summary

- This app is a small FastAPI service that exposes one `POST /chat` endpoint for an internal chat assistant.
- FastAPI was used because it is lightweight, async-friendly, and works cleanly with Pydantic request and response validation.
- OpenAI's `AsyncOpenAI` client was used so the main LLM call path can use `async/await` instead of blocking the server while waiting for network responses.
- The `/chat` endpoint accepts `{ "message": "..." }`, sends the message to the model, handles any requested tool call, and returns the final answer.
- The mock `search_knowledge_base` tool represents a small internal company knowledge base for PTO, expenses, IT support, office hours, and onboarding.
- The async flow is: validate request, call OpenAI with the tool schema, optionally execute the tool, send the tool result back to OpenAI, then return the final response.
- The response always contains `reply`, `tool_called`, `tool_result`, and `model` so callers get a predictable shape.

## 2. Code Walkthrough Script

### app/main.py

- Responsibility: Creates the FastAPI app and defines the single `POST /chat` endpoint.
- Why it exists: Keeps HTTP concerns separate from the LLM/tool-calling logic.
- Design choice: The endpoint delegates to `ChatService` and converts expected service errors into simple HTTP responses.
- Talking point: "I kept the route thin so the API layer handles validation and HTTP status codes, while the service owns the model flow."

### app/config.py

- Responsibility: Loads `OPENAI_API_KEY`, `OPENAI_MODEL`, and `LLM_TIMEOUT_SECONDS` from environment variables.
- Why it exists: Keeps runtime configuration out of code and avoids hardcoded secrets.
- Design choice: Uses `pydantic-settings` because it is small and fits naturally with a FastAPI/Pydantic project.
- Talking point: "The API key comes from the environment, and `.env.example` documents what needs to be configured without committing secrets."

### app/schemas.py

- Responsibility: Defines the request and response models.
- Why it exists: The assessment requires structured input/output, and Pydantic gives clear validation.
- Design choice: `ChatRequest` rejects empty or whitespace-only messages; `ChatResponse` fixes the response shape.
- Talking point: "The response model helps ensure every successful call returns the same four fields."

### app/tools.py

- Responsibility: Defines the async mock tool, its OpenAI tool schema, and the tool registry.
- Why it exists: The model needs at least one callable tool, and the app needs a safe way to map tool names to functions.
- Design choice: The knowledge base is intentionally small and mocked so the assessment stays focused on tool calling.
- Talking point: "The model sees the tool schema, but the application only executes a tool if the model explicitly requests one."

### app/chat_service.py

- Responsibility: Owns the LLM interaction, tool-call detection, tool execution, and final response assembly.
- Why it exists: This is the core workflow and should be testable outside the HTTP layer.
- Design choice: Uses `AsyncOpenAI`, `asyncio.wait_for`, a simple registry, and one tool call per request.
- Talking point: "The important part is the two-step model flow: first ask the model with tools available, then send the tool result back for the final answer."

### app/errors.py

- Responsibility: Defines minimal custom exceptions for expected service failures.
- Why it exists: It lets the route map timeouts and provider failures to clear HTTP responses.
- Design choice: Only a few exception types were added because the project is intentionally small.
- Talking point: "I avoided a large error hierarchy and only separated the cases the API needs to report differently."

### tests/test_chat.py

- Responsibility: Tests request validation, response shape, tool/no-tool API responses, error mapping, and the service tool-call flow.
- Why it exists: Tests should prove the core behavior without calling the real OpenAI API.
- Design choice: API tests override the service, and one service test uses a fake async OpenAI client.
- Talking point: "The API tests mock the service boundary, and the service test fakes the OpenAI client so the important branches stay deterministic."

## 3. Main Design Decisions and Why

### FastAPI instead of Flask

- Decision: Use FastAPI.
- Reason: It has first-class async support and Pydantic validation built in.
- Tradeoff: Flask is simpler in some cases, but async request handling usually needs more explicit setup.
- Improve later: Add OpenAPI examples or stronger validation docs if this became a shared internal API.

### AsyncOpenAI instead of synchronous OpenAI client

- Decision: Use `AsyncOpenAI`.
- Reason: The assessment explicitly asks for async/await and no synchronous blocking calls in the main path.
- Tradeoff: Async code requires a little more care in tests and error handling.
- Improve later: Add request cancellation handling and more detailed timeout configuration.

### Mock knowledge-base tool instead of real external API

- Decision: Use a small mocked `search_knowledge_base` function.
- Reason: The brief allows mock tools, and the point is tool-calling flow rather than data integration.
- Tradeoff: It is not a real retrieval system and has limited coverage.
- Improve later: Replace it with a real internal search service, database, or vector retrieval layer.

### Simple tool registry instead of larger framework

- Decision: Use a dictionary mapping tool names to async functions.
- Reason: It is easy to explain, easy to test, and enough for one tool.
- Tradeoff: It does not include advanced orchestration, retries, or permissions per tool.
- Improve later: Add typed tool definitions and a small execution wrapper if tool count grows.

### No LangChain/LlamaIndex/vector database

- Decision: Avoid agent frameworks and vector databases.
- Reason: The assessment asks for a small one-day implementation and clean fundamentals.
- Tradeoff: Less built-in orchestration and retrieval functionality.
- Improve later: Consider those tools only if the requirements justify them.

### Pydantic request/response models

- Decision: Use Pydantic models for input and output.
- Reason: They enforce the expected request and response shapes cleanly.
- Tradeoff: Small amount of extra structure for a tiny endpoint.
- Improve later: Add stricter field length limits or request metadata if needed.

### One tool call per request

- Decision: Handle one model-requested tool call.
- Reason: The brief requires at least one callable tool, and one tool call keeps the flow clear for interview discussion.
- Tradeoff: It does not support multiple sequential or parallel tool calls.
- Improve later: Add a small loop that executes multiple tool calls and aggregates tool results.

### Environment variables instead of hardcoded config

- Decision: Load secrets and model settings from environment variables.
- Reason: API keys should never be committed, and reviewers can configure the app locally.
- Tradeoff: Local setup requires creating a `.env` file.
- Improve later: Add deployment-specific configuration validation.

### Tests mocking OpenAI instead of calling real API

- Decision: Mock/fake OpenAI interactions in tests.
- Reason: Tests should be deterministic, fast, and not depend on network, credentials, cost, or model variability.
- Tradeoff: They do not prove the live provider contract end to end.
- Improve later: Add an optional manual smoke test or a separate integration test gated by an API key.

## 4. Async Flow Explanation

1. Request enters `POST /chat`.
2. FastAPI and Pydantic validate the request body and reject empty messages.
3. `ChatService` sends the user message to OpenAI with the `search_knowledge_base` tool schema.
4. The model either answers directly or returns a tool call request.
5. If a tool call exists, the app validates the tool name and arguments, then executes the async tool.
6. The tool result is appended as a tool message and sent back to OpenAI.
7. The final model response is assembled into a `ChatResponse`.
8. The API returns `reply`, `tool_called`, `tool_result`, and `model`.

Short answer: `async/await` is used in the FastAPI endpoint, the chat service, the OpenAI completion calls, and the tool function. It matters because the app waits on network I/O from OpenAI without blocking the event loop for other requests.

## 5. Tool-Calling Explanation

- The model decides when to call the tool because the OpenAI request includes the tool schema and `tool_choice="auto"`.
- The app does not use keyword `if/else` logic to decide whether a tool is needed.
- The app only executes a tool when the model returns a tool call.
- Unknown tool names are rejected with a controlled provider error.
- Bad tool arguments are rejected before calling the tool.
- The tool result is sent back to the model before returning the final answer to the API caller.

## 6. Error Handling Explanation

- Empty messages are rejected by `ChatRequest` validation before the service runs.
- Timeouts are handled with `asyncio.wait_for` and mapped to HTTP 504.
- OpenAI/API connection failures are mapped to HTTP 502.
- Unknown tool calls are treated as provider/tool-contract failures and mapped to HTTP 502.
- Bad tool arguments are handled before tool execution and returned as controlled errors.
- Stack traces are not included in API responses; callers get simple `detail` messages.
- Controlled HTTP errors are better than raw exceptions because they are predictable for clients and safer for debugging.

## 7. Tests Explanation

- Unit/API tests do not call the real OpenAI API.
- OpenAI is mocked/faked so tests are deterministic.
- Tests check the required response shape.
- API tests check tool-call-shaped responses include `tool_called` and `tool_result`.
- API tests check no-tool-shaped responses return `null` for `tool_called` and `tool_result`.
- Tests check timeout and provider errors return controlled HTTP responses.
- A service-level test with a fake OpenAI client verifies that a model-requested tool call is executed and sent back before the final answer.

Why not test against the real OpenAI API? Real API tests cost money, depend on network availability, require credentials, and can be nondeterministic because model output varies. For CI and local development, mocked tests are more stable. A manual smoke test with a real API key can still be done before submission.

## 8. Likely Interview Questions and Strong Answers

### 1. Walk me through your project.

It is a small FastAPI app with one `POST /chat` endpoint. The endpoint validates a user message, sends it to OpenAI with a mock knowledge-base tool available, executes the tool only if the model requests it, sends the tool result back, and returns a structured JSON response.

### 2. Why did you choose FastAPI?

FastAPI fits this task because it supports async endpoints naturally and gives Pydantic validation without much boilerplate. For a small API assessment, it keeps the code readable.

### 3. Why did you use OpenAI?

The assessment allowed any LLM provider, and OpenAI has a mature official Python SDK with straightforward tool-calling support. That let me focus on the application flow instead of provider plumbing.

### 4. Why AsyncOpenAI?

The brief asks for async/await and no synchronous blocking calls in the main execution path. `AsyncOpenAI` lets the service await model calls instead of blocking the event loop.

### 5. How does the model decide to call the tool?

The request includes the tool schema and uses `tool_choice="auto"`. That means the model can either answer directly or return a tool call based on the user message.

### 6. How do you know your app is not just using keyword matching?

The app does not inspect the user message to decide whether to use a tool. It always sends the message and tool schema to the model first, then only executes a tool if the model returns a tool call.

### 7. Why did you choose search_knowledge_base as the tool?

It matches the internal assistant scenario. A company knowledge-base search is realistic enough to show tool calling without needing a real external system.

### 8. Why is the knowledge base mocked?

The assessment says a mock response is fine. I kept it mocked so the project demonstrates the LLM/tool execution loop clearly without adding database or search infrastructure.

### 9. Why did you not use RAG or a vector database?

That would be more than this one-day assessment needs. A vector database would make sense with a real document corpus, but here the goal is clean tool-calling and async control flow.

### 10. Why not use LangChain?

For one endpoint and one tool, LangChain would add abstraction without much benefit. I wanted the code to show exactly how messages, tool calls, and tool results move through the system.

### 11. How do you handle tool errors?

The service validates the requested tool name and arguments. Unknown tools or invalid arguments are converted into controlled provider errors instead of raw exceptions.

### 12. What happens if the model asks for an unknown tool?

The tool name is checked against `TOOL_REGISTRY`. If it is not registered, the service raises a controlled error and the API returns a 502.

### 13. What happens if the model sends invalid tool arguments?

The service parses the JSON arguments and checks that `query` is a non-empty string for `search_knowledge_base`. Invalid arguments are rejected before the tool runs.

### 14. What happens if OpenAI times out?

The OpenAI call is wrapped with `asyncio.wait_for`. Timeout errors become `LLMTimeoutError`, and the API returns HTTP 504 with a simple message.

### 15. What happens if OpenAI returns no content?

The code falls back to an empty string for `reply`, so the response shape stays valid. In a production version I would probably treat that as a provider error or add a fallback message.

### 16. Why do you return tool_called and tool_result?

The assessment requires those fields. They also make the behavior easy to inspect during testing and review because you can see whether a tool was used.

### 17. Why use Pydantic schemas?

They keep validation and response shape explicit. FastAPI can reject invalid requests and serialize responses consistently.

### 18. How did you keep the response structure consistent?

The endpoint uses `response_model=ChatResponse`, and the service returns a `ChatResponse` in both the tool and no-tool branches.

### 19. Where is async used?

The route handler is async, `ChatService.chat` is async, OpenAI calls are awaited, and the mock tool is async. That covers the main request path.

### 20. What could still block the event loop?

The current code does not use blocking HTTP calls. The mock tool is in-memory and tiny. If future tools used file I/O, CPU-heavy work, or sync libraries, those would need async versions or offloading.

### 21. How would you improve this with more time?

I would add multiple tool-call handling, stronger tool argument schemas, structured logging, tracing, and an optional integration smoke test with a real API key.

### 22. How would you make it production-ready?

I would add authentication, rate limiting, request IDs, structured logs, monitoring, stricter configuration validation, deployment settings, and better handling for provider retries and fallback behavior.

### 23. How would you add multiple tools?

I would add more tool schemas to `OPENAI_TOOLS` and register the matching async functions in `TOOL_REGISTRY`. The service already has the basic lookup pattern.

### 24. How would you support multiple tool calls?

I would loop through returned tool calls, validate each one, execute them sequentially or in parallel depending on dependencies, append all tool messages, and then ask the model for the final answer.

### 25. How would you add real knowledge-base search?

I would replace the mock function with a real search implementation, likely starting with an internal API or database. If the content were unstructured documents, embeddings and vector search could be appropriate.

### 26. How would you secure this endpoint?

I would add authentication, authorization, input limits, rate limiting, audit logs, and safeguards for what tools can access. I would also avoid returning sensitive tool output directly if permissions matter.

### 27. How would you add logging/monitoring?

I would add structured logs around request start/end, model latency, tool name, tool latency, and error type. For monitoring, I would track latency, error rates, timeout rates, and tool-call frequency.

### 28. What are the weaknesses of your current implementation?

It handles one tool call, uses a mock knowledge base, has no auth or rate limiting, no chat history, and limited observability. Those are acceptable here because the brief is intentionally scoped.

### 29. What tradeoff did you intentionally make?

I chose clarity over a more general agent framework. The code is less flexible than a full orchestration system, but it is easier to explain and matches the assessment scope.

### 30. If the model hallucinates a tool result, how would you reduce that risk?

I would make the final prompt instruct the model to answer only from tool output for policy questions, include source IDs, validate tool results, and possibly return citations from the knowledge source. I would also monitor cases where the answer differs from the retrieved result.

## 9. Weaknesses I Should Admit

### One tool call only

- Acceptable here: The assessment requires at least one callable tool and a clear async flow.
- Next step: Add a loop for multiple sequential or parallel tool calls.

### Mock KB

- Acceptable here: The brief explicitly allows a mock tool.
- Next step: Replace it with a real internal API, database search, or embeddings-based retrieval.

### No auth/rate limiting

- Acceptable here: The assessment did not ask for authentication, and adding it would distract from the LLM flow.
- Next step: Add auth, authorization, and rate limits before real internal use.

### No persistence/chat history

- Acceptable here: The endpoint is stateless and simple, which matches the one-day scope.
- Next step: Store conversation state if follow-up questions or audit history are required.

### Limited observability

- Acceptable here: The code has controlled errors, but avoids adding logging infrastructure for a small assessment.
- Next step: Add structured logs, request IDs, metrics, and tracing.

### Tests mock SDK behavior, not full provider contract

- Acceptable here: Mocked tests are deterministic and do not require credentials or network access.
- Next step: Add an optional integration smoke test that runs only when an API key is available.

## 10. Manual Demo Script

Start the app:

```bash
source .venv/bin/activate
uvicorn app.main:app --reload
```

Send a normal message that should not trigger the tool:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Say hello in one short sentence."}'
```

What to show:

- The response has `reply`, `tool_called`, `tool_result`, and `model`.
- `tool_called` should be `null` if the model answers directly.
- `tool_result` should be `null` if the model answers directly.
- The model answered directly.

Send a message that should trigger the tool:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"What is the PTO policy?"}'
```

Alternative tool-triggering examples:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"How do I submit an expense reimbursement?"}'
```

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"How do I contact IT support?"}'
```

What to show:

- The response still has the same four fields.
- `tool_called` should be `search_knowledge_base` if the model requests the tool.
- `tool_result` should contain the mocked KB answer and source if the model requests the tool.
- `reply` is the final model-generated answer after seeing the tool result.

Mention tests pass:

```bash
python -m pytest
```

Expected result:

```text
7 passed
```

## 11. Final 60-Second Explanation

This project is a small FastAPI app that implements the core loop of an internal AI assistant. It has one endpoint, `POST /chat`, which accepts a user message and returns a fixed JSON shape with the final reply, whether a tool was called, the tool result, and the model name.

I used OpenAI's async client because the main work is network I/O, and the assessment specifically asks for async/await without blocking calls. The model is configured with a mocked `search_knowledge_base` tool. The app does not decide tool usage with keyword matching; it lets the model decide through `tool_choice="auto"`, then executes the tool only if the model requests it.

I kept the design deliberately small: Pydantic models for validation, a simple tool registry, environment variables for configuration, and controlled error handling for timeouts and provider failures. The knowledge base is mocked because the point of the assessment is the tool-calling flow, not building a full retrieval system. With more time, I would add multiple tool-call support, real knowledge-base search, auth, logging, and an optional integration smoke test.
