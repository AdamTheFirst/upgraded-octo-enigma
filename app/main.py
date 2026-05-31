from fastapi import Depends, FastAPI, HTTPException

from app.chat_service import ChatService
from app.errors import LLMProviderError, LLMTimeoutError
from app.schemas import ChatRequest, ChatResponse

app = FastAPI(title="Senior AI Engineer Assessment")


def get_chat_service() -> ChatService:
    return ChatService()


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, service: ChatService = Depends(get_chat_service)) -> ChatResponse:
    try:
        return await service.chat(request.message)
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail="The language model request timed out.") from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Unexpected chat service error.") from exc