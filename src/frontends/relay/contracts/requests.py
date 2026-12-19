from core.contracts.relay import AddParticipant, CreateRelay
from frontends.relay.abstractions.contracts import parse


def session(h):
    return parse(CreateRelay, h, 16384)


def participant(h):
    return parse(AddParticipant, h, 1024)
