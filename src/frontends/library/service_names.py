from core.service_names import PLATFORM_PACKAGES, PROTOCOL_PACKAGES


def frontend_package(family: str, module: str) -> str:
    platform = PLATFORM_PACKAGES.get(family, family)
    protocol = PROTOCOL_PACKAGES.get(family, {}).get(module, module)
    return f"frontends.{platform}.protocols.{protocol}"
