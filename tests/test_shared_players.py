"""Credential state is owned by a connection, never by the listener or source IP."""

from frontends.library.network.players import PlayerContext, continuation


def grant(name):
    return dict(client_session_id=name, client_session_token="token-" + name)


def test_interleaved_players_and_stale_responses():
    alice, bob = PlayerContext(), PlayerContext()
    a, _ = alice.snapshot()
    b, _ = bob.snapshot()
    bob.apply(b, grant("B"))
    alice.apply(a, grant("A"))
    assert alice.snapshot()[1] == grant("A")
    generation, copy = alice.snapshot()
    copy.clear()
    assert alice.snapshot()[1] == grant("A")
    alice.apply(generation, {"detached": True})
    alice.apply(generation, grant("A"))
    assert not alice
    assert bob.snapshot()[1] == grant("B")
    bob.close()
    bob.apply(b, grant("B"))
    assert not bob


def test_new_session_on_same_socket_cannot_be_cleared_by_old_failure():
    player = PlayerContext()
    player.apply(0, grant("A"))
    player.apply(1, {"closed": True})
    player.apply(2, grant("B"))
    player.apply(1, {"closed": True})
    assert player.snapshot()[1] == grant("B")


def test_ambiguous_identity_is_not_a_continuation():
    assert (
        continuation(dict(nick="alice", ip="127.0.0.1", account_name="alice")) is None
    )
    assert continuation(dict(ticket="short")) is None
    assert continuation(dict(attributes={"LKEY": "a" * 24})) == "a" * 24
