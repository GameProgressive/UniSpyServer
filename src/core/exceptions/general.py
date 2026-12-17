from pydantic import BaseModel


class UniSpyExceptionValidator(BaseModel):
    """
    The unispy exception validator
    convert http exception data to correct format
    """

    message: str


class UniSpyException(Exception):
    message: str
    """the error message"""
    _validator: type[UniSpyExceptionValidator] = UniSpyExceptionValidator

    def __init__(self, message: str) -> None:
        self.message = message

    def __repr__(self) -> str:
        # return super().__repr__()
        return f'Error message: "{self.message}"'

    def to_dict(self) -> dict:
        """Only publish fields declared by the protocol validator."""
        return self._validator.model_validate(self, from_attributes=True).model_dump(
            mode="json"
        )

    @classmethod
    def from_dict(cls, data: dict) -> "UniSpyException":
        return cls(**cls._validator.model_validate(data).model_dump())


class DatabaseConnectionException(UniSpyException):
    def __init__(self, message: str = "Can not connect to database.") -> None:
        super().__init__(message)


def get_exceptions_dict(module_name: str) -> dict[str, type[UniSpyException]]:
    import inspect
    import sys

    modules = inspect.getmembers(sys.modules[module_name], inspect.isclass)
    exceptions_dict = {}
    for exc_class in modules:
        class_name, class_type = exc_class
        if issubclass(class_type, UniSpyException):
            exceptions_dict[class_name] = class_type
    return exceptions_dict
