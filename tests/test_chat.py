from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from app.chat_service import ChatService
from app.config import Settings
from app.errors import LLMProviderError, LLMTimeoutError
from app.main import app, get_chat_service
from app.schemas import ChatResponse


class StubChatService:
    def __init__(self, response: ChatResponse | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error

    async def chat(self, message: str) -> ChatResponse:
        if self.error:
            raise self.error
        assert self.response is not None
        return self.response


@pytest.fixture(autouse=True)
def clear_overrides() -> None:
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


async def request_client() -> AsyncClient:
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_empty_message_is_rejected() -> None:
    async with await request_client() as client:
        response = await client.post("/chat", json={"message": "   "})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_returns_required_response_shape() -> None:
    app.dependency_overrides[get_chat_service] = lambda: StubChatService(
        ChatResponse(reply="Hello", tool_called=None, tool_result=None, model="gpt-4.1-mini")
    )

    async with await request_client() as client:
        response = await client.post("/chat", json={"message": "Hi"})

    assert response.status_code == 200
    assert set(response.json()) == {"reply", "tool_called", "tool_result", "model"}


@pytest.mark.asyncio
async def test_tool_call_response_includes_tool_fields() -> None:
    tool_result = {"answer": "IT support is in #it-help.", "source": "kb:it"}
    app.dependency_overrides[get_chat_service] = lambda: StubChatService(
        ChatResponse(
            reply="IT support is available in #it-help.",
            tool_called="search_knowledge_base",
            tool_result=tool_result,
            model="gpt-4.1-mini",
        )
    )

    async with await request_client() as client:
        response = await client.post("/chat", json={"message": "How do I contact IT?"})

    assert response.status_code == 200
    body = response.json()
    assert body["tool_called"] == "search_knowledge_base"
    assert body["tool_result"] == tool_result


@pytest.mark.asyncio
async def test_no_tool_response_has_null_tool_fields() -> None:
    app.dependency_overrides[get_chat_service] = lambda: StubChatService(
        ChatResponse(reply="I can help with that.", tool_called=None, tool_result=None, model="gpt-4.1-mini")
    )

    async with await request_client() as client:
        response = await client.post("/chat", json={"message": "Say hello"})

    assert response.status_code == 200
    body = response.json()
    assert body["tool_called"] is None
    assert body["tool_result"] is None


@pytest.mark.asyncio
async def test_timeout_returns_controlled_response() -> None:
    app.dependency_overrides[get_chat_service] = lambda: StubChatService(error=LLMTimeoutError("timeout"))

    async with await request_client() as client:
        response = await client.post("/chat", json={"message": "What is PTO?"})

    assert response.status_code == 504
    assert response.json() == {"detail": "The language model request timed out."}


@pytest.mark.asyncio
async def test_provider_error_returns_controlled_response() -> None:
    app.dependency_overrides[get_chat_service] = lambda: StubChatService(error=LLMProviderError("provider failed"))

    async with await request_client() as client:
        response = await client.post("/chat", json={"message": "What is PTO?"})

    assert response.status_code == 502
    assert response.json() == {"detail": "provider failed"}


class FakeToolCall:
    id = "call_123"
    function = SimpleNamespace(name="search_knowledge_base", arguments='{"query":"What is the PTO policy?"}')

    def model_dump(self) -> dict[str, object]:
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.function.name,
                "arguments": self.function.arguments,
            },
        }


class FakeCompletions:
    def __init__(self) -> None:
        self.requests: list[dict[str, object]] = []

    async def create(self, **request: object) -> SimpleNamespace:
        self.requests.append(request)
        if len(self.requests) == 1:
            message = SimpleNamespace(content=None, tool_calls=[FakeToolCall()])
            return SimpleNamespace(model="gpt-4.1-mini", choices=[SimpleNamespace(message=message)])

        message = SimpleNamespace(content="Full-time employees receive 20 PTO days per year.", tool_calls=None)
        return SimpleNamespace(model="gpt-4.1-mini", choices=[SimpleNamespace(message=message)])


@pytest.mark.asyncio
async def test_chat_service_executes_requested_tool_and_returns_final_reply() -> None:
    completions = FakeCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    service = ChatService(
        app_settings=Settings(OPENAI_API_KEY="test-key", OPENAI_MODEL="gpt-4.1-mini", LLM_TIMEOUT_SECONDS=5),
        client=client,
    )

    response = await service.chat("What is the PTO policy?")

    assert response.reply == "Full-time employees receive 20 PTO days per year."
    assert response.tool_called == "search_knowledge_base"
    assert response.tool_result == {
        "answer": "Full-time employees receive 20 PTO days per year. Requests should be submitted at least two weeks in advance when possible.",
        "source": "kb:pto",
    }
    assert response.model == "gpt-4.1-mini"
    assert completions.requests[0]["tool_choice"] == "auto"
    assert completions.requests[1]["messages"][-1]["role"] == "tool"