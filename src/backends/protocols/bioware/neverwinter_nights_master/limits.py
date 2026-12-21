from core.settings import runtime_options


def setting(name: str, default: int) -> int:
    number = int(runtime_options.get("UNISPY_NWMASTER_" + name, str(default)))
    if not 1 <= number <= 2**31 - 1:
        raise ValueError("Invalid NWMaster limit")
    return number
