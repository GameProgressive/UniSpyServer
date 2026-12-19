from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


def parse(model: type[T], handler, limit: int) -> T:
    body = handler.read_body(limit)
    handler.conn._client.log_network_receving(body)
    return model.model_validate_json(body)
