from frontends.library.transport.commands import OperationHandler as Base

from ..aggregates.enums import CommandName


class CmdHandlerBase(Base):
    commands = CommandName

    def _data_operate(self):
        self.fields.pop("frame", None)
        if frame := self._request.frame:
            fields = frame.fields
            self.fields["account_name"] = fields.get(
                "name", fields.get("subAccount", "")
            )
            self.fields["filters"] = {
                col: fields[key].strip().lower()
                for key, col in {
                    "entitlementTag": "entitlement_tag",
                    "groupName": "group_name",
                    "productCatalog": "product_catalog",
                    "productId": "product_id",
                    "status": "status",
                }.items()
                if fields.get(key, "").strip()
            }
        super()._data_operate()
        from frontends.electronic_arts.library.frames import message

        r = self._result
        frame = self._request.frame
        if r.values is None or frame is None:
            return
        fields = {"TXN": frame.fields.get("TXN", "")}
        if any(k.lower() == "tid" for k in frame.fields):
            fields["TID"] = frame.fields.get("TID", "0")
        from ..contracts.encoding import render

        fields.update(render(fields["TXN"], r.values))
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
