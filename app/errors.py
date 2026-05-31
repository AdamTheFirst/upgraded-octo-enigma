class ChatServiceError(Exception):
    """Base error for expected chat service failures."""


class LLMTimeoutError(ChatServiceError):
    pass


class LLMProviderError(ChatServiceError):
    pass