from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


def parse(model: type[T], handler, limit: int) -> T:
    return model.model_validate_json(handler.read_body(limit))
