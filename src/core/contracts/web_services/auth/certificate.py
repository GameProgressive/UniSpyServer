from struct import pack


def signed_data(certificate: dict[str, str]) -> bytes:
    fields = {key.lower(): value for key, value in certificate.items()}
    numbers = (
        "length",
        "version",
        "partnercode",
        "namespaceid",
        "userid",
        "profileid",
        "expiretime",
    )
    return (
        pack("<7I", *(int(fields[key]) for key in numbers))
        + fields["profilenick"].encode("ascii")
        + fields["uniquenick"].encode("ascii")
        + fields.get("cdkeyhash", "").encode("ascii")
        + bytes.fromhex(fields["peerkeymodulus"])
        + bytes.fromhex(fields["peerkeyexponent"]).lstrip(b"\0")
        + bytes.fromhex(fields["serverdata"])
    )
