from typing import Literal

import core.contracts.gateway as gateway


class Recovery(gateway.Message):
    page_key: str
    email: str = ""


class AccountWebRequest(gateway.FlatRequest, Recovery):
    listener: Literal["AccountWeb"] = "AccountWeb"
