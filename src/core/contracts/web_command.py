"""Internal web operations. Pairs preserve duplicate fields and ordering."""

from xml.etree import ElementTree as ET

from core.contracts.gateway import Message


class WebCommand(Message):
    pairs: list[tuple[str, str]] | None = []
    nodes: list[tuple[int, str, str | None]] = []
    claim: dict | None = None
    players: list[bytes | None] = []
    pid: int | None = None

    def parameters(self) -> list[tuple[str, str]]:
        if self.pairs is None:
            raise ValueError("Malformed form")
        return self.pairs

    def operation(self) -> ET.Element:
        # Materialize already decoded nodes for legacy business accessors.
        if not self.nodes:
            raise ValueError("Missing operation")
        elements = []
        for index, (parent, name, value) in enumerate(self.nodes):
            if (
                not name
                or (index == 0 and parent != -1)
                or (index and not 0 <= parent < index)
            ):
                raise ValueError("Bad operation tree")
            node = (
                ET.Element(name)
                if index == 0
                else ET.SubElement(elements[parent], name)
            )
            node.text = value
            elements.append(node)
        return elements[0]
