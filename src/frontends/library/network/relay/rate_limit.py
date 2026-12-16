class Budget:
    """Fixed one-second packet and byte limits including every outgoing copy."""

    def __init__(self, packets: int, size: int):
        self.packets = packets
        self.size = size
        self.second = self.used = self.total = 0

    def admit(self, now: float, size: int, copies: int) -> bool:
        if int(now) != self.second:
            self.second, self.used, self.total = int(now), 0, 0
        self.used += copies
        self.total += copies * size
        return self.used <= self.packets and self.total <= self.size
