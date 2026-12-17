# Coding conventions

Declare per-instance attributes on the class for type checking. Initialize mutable state inside the constructor so that two connections cannot share buffers.

```python
class ConnectionState:
    pending: list[bytes]

    def __init__(self) -> None:
        self.pending = []
```

Keep wire parsing and response encoding in the frontend. Share requests and results through Core. Use backend handlers for persistence and transaction boundaries. See [the protocol checklist](docs/architecture.md#17-adding-a-protocol) and [contributing guidelines](CONTRIBUTING.md).
