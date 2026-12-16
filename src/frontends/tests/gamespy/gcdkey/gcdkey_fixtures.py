from frontends.gamespy.protocols.gcdkey.contracts.requests import xcode

HASH = "018723ee49ad18040af6e7d49501ab50"

AUTH = HASH + "00112233d707085e3bd0e51c010b8c04c028f37f"


def frame(product: int = 42, skey: int | str = -1, response: str = AUTH) -> bytes:
    return xcode(
        f"\\auth\\\\pid\\{product}\\ch\\test-challenge\\resp\\{response}\\ip\\-2147483648\\skey\\{skey}\\reqproof\\1\\".encode()
    )
