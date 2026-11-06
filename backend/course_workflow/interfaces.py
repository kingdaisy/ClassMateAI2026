from typing import Any, Protocol

from pydantic import BaseModel, Field

from .schemas import Passage


class ModelReply(BaseModel):
    text: str
    usage: dict[str, int] | None = None
    transport_attempts: list[dict[str, Any]] = Field(default_factory=list)


class Retriever(Protocol):
    mode: str

    def retrieve(self, question: str, corpus_id: str, limit: int) -> list[Passage]: ...


class StructuredModel(Protocol):
    model_id: str
    mode: str

    def complete(
        self, *, task: str, system: str, payload: dict[str, Any], schema: type[BaseModel]
    ) -> ModelReply: ...


class Recorder(Protocol):
    def write(self, record: dict[str, Any]) -> None: ...
