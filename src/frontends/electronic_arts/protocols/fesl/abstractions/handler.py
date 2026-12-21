from frontends.library.transport.commands import OperationHandler as Base

from ..aggregates.enums import CommandName


class CmdHandlerBase(Base):
    commands = CommandName

    def _data_operate(self):
        super()._data_operate()
        from frontends.electronic_arts.library.frames import message

        r = self._result
        frame = self._request.frame
        if r.values is None or frame is None:
            return
        fields = {"TXN": frame.get("TXN")}
        if any(k.lower() == "tid" for k in frame.fields):
            fields["TID"] = frame.tid
        fields.update(r.values)
        if r.sequence is None:
            r.frames = [message("fsys", frame.identifier, fields)]
        else:
            r.frames = [
                message(
                    frame.kind,
                    0x80000000 | (((r.sequence - 1) % 0xFFFFFFFF) + 1),
                    fields,
                )
            ]
        r.values = None
