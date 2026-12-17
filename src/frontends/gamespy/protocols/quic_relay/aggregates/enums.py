from enum import IntEnum


class NatCommand(IntEnum):
    INIT = 0
    INIT_ACK = 1
    CONNECT = 5
    REPORT_ACK = 14
