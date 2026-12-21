from pydantic import BaseModel, Field


class Frame(BaseModel):
    kind: str
    identifier: int
    fields: dict[str, str] = Field(repr=False)

    def get(self, key: str, default: str = "") -> str:
        key = key.lower()
        for original, value in self.fields.items():
            if original.lower() == key:
                return value
        return default

    @property
    def tid(self) -> str:
        return self.get("TID", "0")
