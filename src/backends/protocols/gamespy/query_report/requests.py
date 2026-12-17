import backends.library.abstractions.contracts as lib
import core.contracts.query_report.v1.requests as fnt_v1
import core.contracts.query_report.v2.requests as fnt_v2


class RequestBase(lib.RequestBase):
    data: fnt_v1.RequestBase | fnt_v2.RequestBase


# region v2


class AvaliableRequest(RequestBase):
    data: fnt_v2.AvaliableRequest


class ChallengeRequest(RequestBase):
    data: fnt_v2.ChallengeRequest


class ClientMessageAckRequest(RequestBase):
    data: fnt_v2.ClientMessageAckRequest


class ClientMessageRequest(RequestBase):
    data: fnt_v2.ClientMessageRequest


class HeartBeatRequest(RequestBase):
    data: fnt_v2.HeartbeatRequest


class EchoRequest(RequestBase):
    data: fnt_v2.EchoRequest


class KeepAliveRequest(RequestBase):
    data: fnt_v2.KeepAliveRequest


# region v1
class HeartbeatRequestV1(RequestBase):
    data: fnt_v1.LegacyHeartbeatRequest
