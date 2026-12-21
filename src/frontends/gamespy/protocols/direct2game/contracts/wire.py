NAMESPACE = "http://gamespy.net/commerce/2009/02"
SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
from core.contracts.gateway import Response

PUBLIC = {
    "GetAllItems",
    "GetItemsByCategory",
    "GetItemDetails",
    "GetStoreAvailability",
    "GetStoreExtensionData",
}
ENDPOINTS = {
    "/catalogservice.svc": PUBLIC
    | {"GetDownloadInfo", "GetItemActivationData", "CheckForContentUpdates"},
    "/accountservice.svc": {"GetUserCreditCards"},
    "/purchaseservice.svc": {
        "GetOrderTotal",
        "PlaceOrder",
        "GetPlacedOrder",
        "GetPurchaseHistory",
    },
}


def exchange(name, request, call):
    if request.path not in ENDPOINTS:
        return Response(status=404)
    if request.method == "GET":
        return Response(
            body=b"GameSpy Direct2Game endpoint",
            headers={"content-type": "text/plain; charset=utf-8"},
        )
    if request.method != "POST":
        return Response(status=405)
    if len(request.body) > 2 * 1024**2:
        return Response(status=413)
    reply = call(request)
    if reply.status == 400:
        reply.body = b"Invalid SOAP request"
    return reply
