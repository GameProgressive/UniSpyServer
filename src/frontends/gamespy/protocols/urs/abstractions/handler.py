from ..node import Node


class CmdHandlerBase:
    def __init__(self, node: Node):
        self.node = node
