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

    @staticmethod
    def get_validator(
        exp_cls: type["UniSpyException"],
    ) -> type[UniSpyExceptionValidator]:
        return exp_cls._validator

    @staticmethod
    def get_init_params(exp_cls: type["UniSpyException"], data: dict) -> dict:
        validator_cls = exp_cls.get_validator(exp_cls)
        v_instance = validator_cls.model_validate(data)
        init_params = v_instance.model_dump()
        import inspect

        init_signature = inspect.signature(exp_cls.__init__)
        init_params_filterd = {
            key: value
            for key, value in init_params.items()
            if key in init_signature.parameters
        }
        return init_params_filterd


class DatabaseConnectionException(UniSpyException):
    def __init__(self, message: str = "Can not connect to database.") -> None:
        super().__init__(message)


class RedisConnectionException(UniSpyException):
    def __init__(self, message: str = "Can not connect to redis") -> None:
        super().__init__(message)


def get_exceptions_dict(module_name: str) -> dict[str, type[UniSpyException]]:
    import inspect
    import sys

    modules = inspect.getmembers(sys.modules[module_name], inspect.isclass)
    exceptions_dict = {}
    for exc_class in modules:
        class_name, class_type = exc_class
        if "Exception" in class_name:
            exceptions_dict[class_name] = class_type
    return exceptions_dict
