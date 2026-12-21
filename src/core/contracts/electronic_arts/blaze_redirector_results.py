from core.contracts.gateway import GatewayResultBase


class BlazeRedirectorResult(GatewayResultBase):
    """Backend result for blaze redirector."""

    endpoint: tuple[str, int, bool] | None = None
