from xml.etree import ElementTree as ET


def operation(
    body: bytes, *, limit: int = 2 * 1024**2, allow_body=False, strict=False, soap=True
) -> list[tuple[int, str, str | None]]:
    if len(body) > limit:
        raise ValueError
    xml = body.decode()
    if (
        "<!DOCTYPE" in xml
        or "<!ENTITY" in xml
        or chr(0) in xml
        or (strict and "<!" in xml)
    ):
        raise ValueError
    root = ET.fromstring(xml)
    for index, node in enumerate(root.iter()):
        if index >= 16384:
            raise ValueError
        node.tag = node.tag.rsplit("}", 1)[-1]
    if soap:
        if root.tag == "Envelope":
            bodies = root.findall("Body")
            if len(bodies) != 1 or len(bodies[0]) != 1:
                raise ValueError
            root = bodies[0][0]
        elif allow_body and root.tag == "Body" and len(root) == 1:
            root = root[0]
    nodes = []
    stack = [(-1, root)]
    while stack:
        parent, node = stack.pop()
        stack.extend((len(nodes), child) for child in reversed(node))
        nodes.append((parent, node.tag, node.text))
    return nodes
