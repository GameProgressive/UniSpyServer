"""Fixed-width text shared by Medius command models."""


def cstr(data: bytes) -> str:
    return data.partition(b"\0")[0].decode("utf-8", errors="replace")


def fixed(text: str, width: int) -> bytes:
    if width < 1:
        raise ValueError("Invalid field width")
    data = text.partition("\0")[0].encode()[: width - 1]
    return data.ljust(width, b"\0")
