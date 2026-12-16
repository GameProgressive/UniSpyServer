from frontends.library.transport.commands import PacketHandler as Base


class CmdHandlerBase(Base):
    def dispatch(self, path, fields):
        data = fields.copy()
        if "data" in data:
            data["command"] = data.pop("data")
        return self.execute(path, data)
