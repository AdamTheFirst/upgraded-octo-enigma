import asyncio
import json
from typing import Any

from openai import APIConnectionError, APIError, APITimeoutError, AsyncOpenAI, OpenAIError

from app.config import Settings, settings
from app.errors import LLMProviderError, LLMTimeoutError
from app.schemas import ChatResponse
from app.tools import OPENAI_TOOLS, TOOL_REGISTRY


class ChatService:
    def __init__(self, app_settings: Settings = settings, client: AsyncOpenAI | None = None) -> None:
        self.settings = app_settings
        self._client = client

    async def chat(self, message: str) -> ChatResponse:
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": "You are a concise internal company assistant. Use tools only when company policy or internal knowledge is needed.",
            },
            {"role": "user", "content": message},
        ]

        first_response = await self._create_completion(messages, tools=OPENAI_TOOLS)
        first_message = first_response.choices[0].message
        tool_calls = first_message.tool_calls or []

        if not tool_calls:
            return ChatResponse(
                reply=first_message.content or "",
                tool_called=None,
                tool_result=None,
                model=first_response.model,
            )

        tool_call = tool_calls[0]
        tool_name = tool_call.function.name
        tool_result = await self._execute_tool(tool_name, tool_call.function.arguments)

        messages.append(
            {
                "role": "assistant",
                "content": first_message.content,
                "tool_calls": [tool_call.model_dump()],
            }
        )
        messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(tool_result),
            }
        )

        final_response = await self._create_completion(messages)
        final_message = final_response.choices[0].message

        return ChatResponse(
            reply=final_message.content or "",
            tool_called=tool_name,
            tool_result=tool_result,
            model=final_response.model,
        )

    async def _create_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Any:
        request: dict[str, Any] = {
            "model": self.settings.openai_model,
            "messages": messages,
        }
        if tools:
            request["tools"] = tools
            request["tool_choice"] = "auto"

        try:
            return await asyncio.wait_for(
                self._get_client().chat.completions.create(**request),
                timeout=self.settings.llm_timeout_seconds,
            )
        except (asyncio.TimeoutError, APITimeoutError) as exc:
            raise LLMTimeoutError("The language model request timed out.") from exc
        except (APIConnectionError, APIError) as exc:
            raise LLMProviderError("The language model provider request failed.") from exc

    def _get_client(self) -> AsyncOpenAI:
        if self._client is None:
            try:
                self._client = AsyncOpenAI(
                    api_key=self.settings.openai_api_key,
                    timeout=self.settings.llm_timeout_seconds,
                )
            except OpenAIError as exc:
                raise LLMProviderError("OpenAI credentials are not configured.") from exc
        return self._client

    async def _execute_tool(self, tool_name: str, arguments_json: str) -> dict[str, Any] | str:
        tool = TOOL_REGISTRY.get(tool_name)
        if tool is None:
            raise LLMProviderError(f"The model requested an unknown tool: {tool_name}")

        try:
            arguments = json.loads(arguments_json or "{}")
        except json.JSONDecodeError as exc:
            raise LLMProviderError("The model provided invalid tool arguments.") from exc

        if tool_name == "search_knowledge_base":
            query = arguments.get("query")
            if not isinstance(query, str) or not query.strip():
                raise LLMProviderError("The model provided invalid tool arguments.")
            return await tool(query=query)

        try:
            return await tool(**arguments)
        except TypeError as exc:
            raise LLMProviderError("The model provided unsupported tool arguments.") from exc