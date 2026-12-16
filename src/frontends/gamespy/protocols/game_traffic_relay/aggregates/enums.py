from enum import Enum


class ConnectStatus(Enum):
    WAITING_FOR_ANOTHER = 0
    CONNECTING = 1
    FINISHED = 2
