from pydantic import BaseModel, Field


class Frame(BaseModel):
    kind: str
    identifier: int
    fields: dict[str, str] = Field(repr=False)
