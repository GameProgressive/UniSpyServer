from pydantic import BaseModel


def parse(model: type[BaseModel], handler, limit: int):
    return model.model_validate_json(handler.read_body(limit))
