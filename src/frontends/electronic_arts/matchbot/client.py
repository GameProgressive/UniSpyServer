"""An outbound, encrypted PeerChat client for one C&C quickmatch room."""

import asyncio
import logging
from contextlib import suppress
from ipaddress import IPv4Address
from typing import Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.configs import CONFIG
from core.listener import format_event
from core.settings import runtime_options
from frontends.gamespy.library.encryption.gs_encryption import (
    DIGITS_CRYPT,
    IP_XOR_MASK,
    ChatCrypt,
)

from .matchmaking import NICK, RA3, Matchmaker

LOG = logging.getLogger(__name__)
LINE_LIMIT = 16 * 1024


class Config(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    game: Literal["ccgenerals", "ccgenzh", "redalert3pc"]
    nick: str = Field(max_length=20)
    profileid: int = Field(gt=0, lt=2**31)
    groupid: int | None = Field(default=None, gt=0, lt=2**32)
    secret_key: str = Field(repr=False, min_length=1, max_length=256)
    cdkey: str = Field(repr=False, pattern=r"^[a-zA-Z0-9-]{1,128}$")
    peerchat: str = "127.0.0.1:6667"

    @model_validator(mode="after")
    def validate_settings(self):
        if not NICK.fullmatch(self.nick) or not self.secret_key.isascii():
            raise ValueError("Invalid MatchBot nick or game key")
        if self.game != RA3 and self.groupid is None:
            raise ValueError("Generals requires a group ID")
        host, _, port = self.peerchat.rpartition(":")
        if not host or not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise ValueError("Expected a PeerChat host and port")
        return self

    @property
    def channel(self) -> str:
        return "#GSP!redalert3pc" if self.game == RA3 else f"#GPG!{self.groupid}"

    @classmethod
    def from_config(cls):
        prefix = "UNISPY_CNC_MATCHBOT_"
        fields = {
            k.removeprefix(prefix).lower(): v
            for k, v in runtime_options.items()
            if k.startswith(prefix)
        }
        if CONFIG.client and CONFIG.client.peerchat:
            fields["peerchat"] = CONFIG.client.peerchat
        return cls.model_validate(fields)


def peer_user(address: str, profileid: int) -> str:
    ip = int.from_bytes(IPv4Address(address).packed, "little") ^ IP_XOR_MASK
    digits = "".join(DIGITS_CRYPT[(ip >> shift) & 15] for shift in range(28, -1, -4))
    return f"X{digits}X|{profileid}"


class InvalidMessage(ValueError):
    pass


class Message(NamedTuple):
    nick: str
    command: str
    params: list[str]

    @classmethod
    def parse(cls, line: str):
        if any(c in line for c in "\r\n\0"):
            raise InvalidMessage("Invalid IRC line")
        prefix = ""
        if line.startswith(":"):
            prefix, _, line = line[1:].partition(" ")
        command, _, tail = line.partition(" ")
        params = []
        while tail := tail.lstrip(" "):
            if tail.startswith(":"):
                params.append(tail[1:])
                break
            param, _, tail = tail.partition(" ")
            params.append(param)
        if not command or len(params) > 15:
            raise InvalidMessage("Malformed IRC message")
        return cls(prefix.partition("!")[0], command, params)


class Connection:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.reader = reader
        self.writer = writer
        self.cipher: ChatCrypt | None = None
        self.pending = bytearray()

    async def send(self, line: str):
        data = line.encode() + b"\r\n"
        if len(data) > LINE_LIMIT or any(c in line for c in "\0\r\n"):
            raise ValueError("Invalid IRC command")
        LOG.info(format_event("send", repr(data)))
        self.writer.write(self.cipher.encrypt(data) if self.cipher else data)
        await asyncio.wait_for(self.writer.drain(), timeout=30)

    async def receive(self) -> Message:
        # The bytes after the plaintext 705 newline can already be encrypted.
        # Keep partial decrypted lines across matchmaking timer ticks.
        if self.cipher is None:
            line = await self.reader.readline()
            if not line.endswith(b"\n"):
                raise ConnectionError
        else:
            while (end := self.pending.find(b"\n")) < 0:
                if len(self.pending) >= LINE_LIMIT:
                    raise ValueError("Oversized PeerChat line")
                data = await self.reader.read(4096)
                if not data:
                    raise ConnectionError
                self.pending.extend(self.cipher.decrypt(data))
            line = bytes(self.pending[: end + 1])
            del self.pending[: end + 1]
        if len(line) > LINE_LIMIT:
            raise ValueError("Oversized PeerChat line")
        LOG.info(format_event("recv", repr(line)))
        return Message.parse(
            line[:-1].removesuffix(b"\r").decode("utf8", errors="replace")
        )

    async def register(self, cfg: Config):
        await self.send(f"CRYPT des 1 {cfg.game}")
        expected = "705"
        while True:
            _, cmd, args = await self.receive()
            if cmd == "PING" and args:
                await self.send(f"PONG :{args[-1]}")
            elif cmd == "ERROR" or cmd.startswith(("4", "5")):
                raise ConnectionError("PeerChat registration rejected")
            elif cmd != expected:
                continue
            elif cmd == "705":
                if len(args) != 3 or not all(
                    v.isascii() and 1 <= len(v) <= 256 for v in args[1:]
                ):
                    raise ValueError("Invalid PeerChat challenges")
                self.cipher = ChatCrypt(cfg.secret_key, args[2], args[1])
                await self.send("USRIP")
                expected = "302"
            elif cmd == "302" and args:
                name = peer_user(args[-1].rsplit("@", 1)[-1], cfg.profileid)
                await self.send(f"USER {name} 127.0.0.1 peerchat :CnCMatchBot")
                await self.send(f"NICK {cfg.nick}")
                expected = "001"
            elif cmd == "001":
                if not args or args[0].lower() != cfg.nick.lower():
                    raise ConnectionError("PeerChat changed nickname")
                await self.send(f"CDKEY {cfg.cdkey}")
                expected = "706"
            elif cmd == "706":
                if len(args) < 2 or args[1] != "1":
                    raise ConnectionError("PeerChat rejected CD key")
                await self.send(f"JOIN {cfg.channel}")
                return

    async def serve(self, cfg: Config, ready: asyncio.Event):
        clock = asyncio.get_running_loop().time
        start = pinged = received = announced = clock()
        tick = start + 1
        own = cfg.nick.lower()
        room = cfg.channel.lower()
        queue = Matchmaker(cfg.game)
        joined = enumerated = False
        while True:
            now = clock()
            if now >= tick:
                tick = now + 1
                if (not ready.is_set() and now - start >= 30) or now - received >= 120:
                    raise TimeoutError
                if now - pinged >= 30:
                    await self.send("PING :cnc-matchbot")
                    pinged = now
                if ready.is_set():
                    replies = queue.matches(now)
                    if now - announced >= 10:
                        replies.extend(queue.pool_sizes())
                        announced = now
                    for target, text in replies:
                        await self.send(f"PRIVMSG {target} :{text}")
                continue
            try:
                nick, cmd, args = await asyncio.wait_for(self.receive(), tick - now)
            except (TimeoutError, InvalidMessage):
                continue
            received = clock()
            target = args[0].lower() if args else ""
            if cmd == "PING" and args:
                await self.send(f"PONG :{args[-1]}")
            elif cmd == "JOIN" and target == room:
                if nick.lower() == own:
                    joined = True
                else:
                    queue.join(nick)
            elif cmd == "353" and len(args) >= 4 and args[2].lower() == room:
                for raw in args[3].split():
                    name = raw.lstrip("@+%&~")
                    if name.lower() != own:
                        queue.join(name)
            elif cmd == "366" and len(args) >= 2 and args[1].lower() == room:
                enumerated = True
            elif (
                cmd == "QUIT"
                or (cmd == "PART" and target == room)
                or (cmd == "KICK" and target == room and len(args) >= 2)
            ):
                leaving = args[1] if cmd == "KICK" else nick
                if leaving.lower() == own:
                    raise ConnectionError("MatchBot left channel")
                queue.leave(leaving)
            elif cmd == "NICK" and args:
                if nick.lower() == own:
                    raise ConnectionError("MatchBot nickname changed")
                if nick.lower() in queue.members:
                    queue.leave(nick)
                    queue.join(args[0])
            elif (
                cmd == "PRIVMSG"
                and ready.is_set()
                and target == own
                and len(args) == 2
                and NICK.fullmatch(nick)
            ):
                reply = queue.message(nick, args[1], received)
                if reply:
                    await self.send(f"PRIVMSG {nick} :{reply}")
            elif cmd in {"ERROR", "403", "405", "471", "473", "474", "475"}:
                raise ConnectionError("PeerChat rejected channel")
            if joined and enumerated and not ready.is_set():
                ready.set()
                LOG.info("Ready in %s", cfg.channel)


async def run(cfg: Config, ready: asyncio.Event):
    host, _, port = cfg.peerchat.rpartition(":")
    while True:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host.strip("[]"), int(port), limit=LINE_LIMIT),
                30,
            )
            conn = Connection(reader, writer)
            try:
                await asyncio.wait_for(conn.register(cfg), 30)
                await conn.serve(cfg, ready)
            except asyncio.CancelledError:
                with suppress(OSError):
                    await asyncio.wait_for(conn.send("QUIT :Service shutdown"), 2)
                raise
            finally:
                ready.clear()
                writer.close()
                with suppress(OSError):
                    await writer.wait_closed()
        except (OSError, ValueError):
            LOG.warning("PeerChat disconnected. Reconnecting in five seconds.")
            await asyncio.sleep(5)
