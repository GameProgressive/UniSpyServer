from core.contracts.electronic_arts.fesl_commands import Command

ACTIONS = {
    ("acct", "NuGetEntitlements"): "GetEntitlements",
    ("acct", "NuGetEntitlementCount"): "GetEntitlementCount",
    ("fsys", "Hello"): "Hello",
    ("fsys", "Goodbye"): "Goodbye",
    ("fsys", "GetPingSites"): "GetPingSites",
    ("acct", "GetTelemetryToken"): "GetTelemetryToken",
    ("acct", "Login"): "Login",
    ("acct", "NuLogin"): "Login",
    ("acct", "GameSpyPreAuth"): "GameSpyPreAuth",
    ("acct", "GetSubAccounts"): "GetPersonas",
    ("acct", "NuGetPersonas"): "GetPersonas",
    ("acct", "LoginSubAccount"): "LoginPersona",
    ("acct", "NuLoginPersona"): "LoginPersona",
    ("acct", "GetAccount"): "GetAccount",
    ("acct", "NuEntitleGame"): "EntitleGame",
    ("acct", "NuEntitleUser"): "EntitleUser",
}


def identify(method: str, path: str, data: Command) -> str | None:
    f = data.frame
    if f is None:
        return {"OPEN": "Connect", "TICK": "KeepAlive", "CLOSE": "Disconnect"}.get(
            method
        )
    return (
        ACTIONS.get(
            (f.kind, next((v for k, v in f.fields.items() if k.lower() == "txn"), ""))
        )
        if method == "TCP"
        else None
    )
