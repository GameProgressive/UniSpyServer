from core.settings import runtime_options

MAX_PACKET = 65507


def setting(name: str, default: int) -> int:
    number = int(runtime_options.get("UNISPY_NWMASTER_" + name, str(default)))
    if not 1 <= number <= 2**31 - 1:
        raise ValueError("Invalid NWMaster limit")
    return number
