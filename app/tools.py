from collections.abc import Awaitable, Callable
from typing import Any


async def search_knowledge_base(query: str) -> dict[str, str]:
    normalized_query = query.lower()
    articles = {
        "pto": "Full-time employees receive 20 PTO days per year. Requests should be submitted at least two weeks in advance when possible.",
        "expense": "Expense reports are due within 30 days. Receipts are required for purchases over $25.",
        "it": "IT support is available at it-support@example.com or in the #it-help Slack channel.",
        "office": "Core office hours are 10:00 AM to 3:00 PM local time, Monday through Friday.",
        "onboarding": "New hires complete onboarding in the first week, including HR setup, security training, and team orientation.",
    }

    for keyword, answer in articles.items():
        if keyword in normalized_query:
            return {"answer": answer, "source": f"kb:{keyword}"}

    return {
        "answer": "No matching internal policy was found in the mock knowledge base.",
        "source": "kb:none",
    }


OPENAI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "Search the internal company knowledge base for policy and workplace information.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The employee question or search query.",
                    }
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    }
]

ToolFunction = Callable[..., Awaitable[dict[str, Any] | str]]

TOOL_REGISTRY: dict[str, ToolFunction] = {
    "search_knowledge_base": search_knowledge_base,
}