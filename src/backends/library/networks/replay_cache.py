"""Shared replay protection for signed partner requests."""

from redis import Redis
from core.configs import CONFIG

replay_cache = Redis.from_url(
    CONFIG.backend.redis.url,
    socket_connect_timeout=2,
    socket_timeout=2,
    decode_responses=True,
)
