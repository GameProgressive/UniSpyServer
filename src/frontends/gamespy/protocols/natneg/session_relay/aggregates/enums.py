from enum import StrEnum


class Route(StrEnum):
    NODE = "/v1/node"
    CLUSTER = "/v1/cluster/nodes"
    SESSIONS = "/v1/sessions"
