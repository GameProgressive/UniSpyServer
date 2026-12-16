"""Redis owns session lifetimes across backend workers and restarts."""

from uuid import UUID

import core.contracts.relay_requests as fnt
from core.contracts.relay import address
from core.settings import runtime_options
from backends.services.register import leases

from .sessions import plan

# The TTL and membership change in one Redis operation. Expired IDs cannot
# be revived by a delayed activity report.
_UPDATE = """
local ttl = redis.call('HGET', KEYS[1], 'ttl')
if not ttl then return 0 end
if ARGV[1] == 'join' then
    if redis.call('HGET', KEYS[1], 'kind') ~= 'peerchat' then return 0 end
    local field = 'peer:' .. ARGV[2]
    if redis.call('HEXISTS', KEYS[1], field) == 0 then
        local limit = tonumber(redis.call('HGET', KEYS[1], 'capacity'))
        if tonumber(redis.call('HGET', KEYS[1], 'count')) >= limit then return 0 end
        redis.call('HINCRBY', KEYS[1], 'count', 1)
        redis.call('HSET', KEYS[1], field, 1)
    end
end
redis.call('EXPIRE', KEYS[1], ttl)
return tonumber(ttl)
"""

_OPEN = """
if redis.call('EXISTS', KEYS[1]) == 1 then return 0 end
redis.call('HSET', KEYS[1], 'ttl', ARGV[1], 'kind', ARGV[2],
    'capacity', ARGV[3], 'count', #ARGV - 3)
for i=4,#ARGV do redis.call('HSET', KEYS[1], 'peer:' .. ARGV[i], 1) end
redis.call('EXPIRE', KEYS[1], ARGV[1])
return 1
"""


def execute(owner: UUID, command: fnt.LeaseCommand) -> fnt.LeaseResult:
    result = fnt.LeaseResult()
    ids = command.sessions
    keys = [f"unispy:relay:{owner.hex}:{sid}" for sid in ids]
    if command.action == "close":
        leases.delete(*keys)
        return result
    if command.action == "open":
        if len(ids) != 1 or not command.allocation:
            return result
        try:
            request = plan(command.allocation)
            result = fnt.LeaseResult(
                packets_per_second=int(
                    runtime_options.get("UNISPY_URS_SESSION_PACKETS_PER_SEC", "10000")
                ),
                bytes_per_second=int(
                    runtime_options.get(
                        "UNISPY_URS_SESSION_BYTES_PER_SEC", str(10 * 1024**2)
                    )
                ),
            )
        except ValueError:
            return result
        ttl, capacity = request.ttl_secs, request.max_participants
        assert ttl and capacity
        if leases.eval(
            _OPEN, 1, keys[0], ttl, request.kind, capacity, *request.participants
        ):
            result.durations[ids[0]] = ttl
            result.capacity = capacity
        return result
    member = ""
    if command.action == "join":
        if len(ids) != 1 or not command.participant:
            return result
        try:
            host, port = address(command.participant)
        except ValueError:
            return result
        member = f"{host}:{port}"
    with leases.pipeline(transaction=False) as pipeline:
        for key in keys:
            pipeline.eval(_UPDATE, 1, key, command.action, member)
        result.durations = {
            sid: ttl for sid, ttl in zip(ids, pipeline.execute()) if ttl
        }
    return result
