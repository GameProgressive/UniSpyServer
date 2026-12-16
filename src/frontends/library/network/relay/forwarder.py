"""Connected UDP forwarder with bounded buffering during endpoint setup."""

import asyncio


class UdpForwarder(asyncio.DatagramProtocol):
    task: asyncio.Task

    def __init__(self):
        self.transport = None
        self.pending = []

    def control(self, data):
        if self.transport:
            self.transport.sendto(data)
        elif len(self.pending) < 8:
            self.pending.append(data)

    def connection_made(self, transport):
        self.transport = transport
        for data in self.pending:
            transport.sendto(data)
        self.pending.clear()

    def close(self):
        self.task.cancel()
        if self.transport:
            self.transport.close()
