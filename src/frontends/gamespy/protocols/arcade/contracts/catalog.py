import json
from html import escape
from urllib.parse import quote_plus


def manifest(files):
    output = []
    for i, file in enumerate(files or []):
        output.append(
            f"[{i}]\r\nfilename={file['name']}\r\nmd5={file['md5']}\r\naver=-1\r\nsver=-1\r\ndelete=0\r\n"
            f"mand={file['mandatory']}\r\ndltime={file['download_time']}\r\nwritefail=0\r\nsize={file['size']}\r\n"
        )
    return "".join(output)


def index(mode, services):
    output = []
    for s in services:
        key = s["key"]
        if mode == "modified":
            output.append(
                f"{key} - {s['detection_modified']} {s['definition_modified']} {s['files_modified']}\n"
            )
        elif mode == "files":
            output.append(
                f"[{key}]\nfmt={s['files_modified']}\nfsvid={s['file_set_version']}\n"
            )
            for item in s["files"] or []:
                output.append(
                    f"{item['name']}={item['mandatory']}\\{item['download_time']}\\{item['md5']}\n"
                )
        else:
            section, label = (
                ("detection", "dmt") if mode == "detect" else ("definition", "fpmt")
            )
            output.append(f"[{key}]\n{label}={s[section + '_modified']}\n")
            output.extend(f"{k}={v}\n" for k, v in s["entries"])
    return "".join(output)


def search(term, start, total, matches):
    results = [
        {
            "N": i,
            "U": "http://www.gamespyarcade.com/software/gamenews.asp?Game="
            + quote_plus(key),
            "T": title,
            "S": "",
            "RK": i,
            "LANG": "en",
            "L": 1,
        }
        for i, (key, title) in enumerate(matches, start)
    ]
    payload = {
        "GSP": {
            "TM": "0.0",
            "Q": term,
            "RES": {
                "SN": start + 1 if results else 0,
                "EN": start + len(results),
                "M": total,
                "R": results,
            },
        }
    }
    body = json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")
    return f"callback.success({body});\r\n".encode()


def features_xml(features):
    xml = '<?xml version="1.0" encoding="utf-8"?>\r\n<ArrayOfUserSubscriptionFeature xmlns="http://gamespy.net/">'
    xml += "".join(
        f"<UserSubscriptionFeature><FeatureID>{v}</FeatureID></UserSubscriptionFeature>"
        for v in features
    )
    return (xml + "</ArrayOfUserSubscriptionFeature>").encode()


ROOM_MESSAGES = {
    "invalid_profile_credentials": "ERR_FAILURE\\Invalid profile credentials",
    "unknown_user_room_command": "ERR_FAILURE\\Unknown User Room command",
    "invalid_user_room_channel": "ERR_FAILURE\\Invalid User Room channel",
    "notsub": "ERR_NOTSUB\\You must be a Game Tools or Founders' Club subscriber to create a User Room",
    "destroy": "OK_DESTROY",
    "notowner": "ERR_NOTOWNER\\You do not own that User Room",
    "internal_error": "ERR_FAILURE\\Internal error",
    "nodesc": "ERR_NODESC\\A User Room needs a title",
    "invalid_user_room_password": "ERR_FAILURE\\Invalid User Room password",
    "private_rooms_unavailable": "ERR_FAILURE\\Private rooms unavailable",
    "clublimit": "ERR_CLUBLIMIT\\You have reached the maximum limit of 5 userrooms",
    "titleinuse": "ERR_TITLEINUSE\\That User Room title is already in use",
}


def room(d):
    key = d["room"]
    if key in ("create", "modify"):
        return chr(92).join(("OK_" + key.upper(), d["channel"], d["title"]))
    if key == "description":
        return "OK_GETDESC" + chr(92) + d["title"]
    if key == "password":
        return "OK_GETPW" + chr(92) + d["token"]
    return ROOM_MESSAGES[key]


def encode(result):
    d = result.catalog
    if d is None:
        return result.body
    if "close" in d:
        result.headers["content-type"] = "text/xml; charset=Windows-1252"
        return b"<Close />"
    if "counts" in d:
        return counts(result.body, d["counts"])
    if "inputs" in d:
        return inputs(result.body, d["inputs"])
    if "unauthenticated" in d:
        return b"serverAuthed = false;\r\n"
    if "standings" in d:
        return ",".join(map(str, d["standings"])).encode()
    if "ratings" in d:
        entries = []
        for ladder, key in [(58938, "Ranked_1v1"), (58940, "Ranked_2v2")]:
            rank, rating = d["ratings"].get(key, (-1, -1))
            entries.append(f"{ladder},-1,{rank},{rating}")
        return ",".join(entries).encode()
    if "search" in d:
        return search(*d["search"])
    if "features" in d:
        return features_xml(d["features"])
    if "room" in d:
        text = room(d)
    elif "files" in d:
        text = manifest(d["files"])
    elif "versions" in d:
        text = "".join(f"[{key}]\r\nrsrcvers={v}\r\n" for key, v in d["versions"])
    elif "mode" in d:
        text = index(d["mode"], d["services"])
    else:
        text = d["text"]
    return text.encode("cp1252", "replace")


def counts(template, values):
    counts = {k.encode(): str(v).encode() for k, v in values.items()}
    body = bytearray()
    for line in template.splitlines(keepends=True):
        fields = line.split(b'"', 4)
        end = line.rfind(b"]")
        start = line.rfind(b",", 0, end) + 1
        if len(fields) == 5 and end > start > 0 and line[start:end].isdigit():
            line = line[:start] + counts.get(fields[3].lower(), b"0") + line[end:]
        body.extend(line)
    return bytes(body)


def inputs(body, fields):
    for key, val in fields.items():
        value = escape(val).encode("ascii", "xmlcharrefreplace")
        tag = f'<input type="hidden" value="" id="{key}" name="{key}" />'.encode()
        body = body.replace(tag, tag.replace(b'value=""', b'value="' + value + b'"'), 1)
        if key == "gSearchText":
            search = b"""<input id="googleSearchText" name="googleSearchText" type="text"  value=''"""
            body = body.replace(search, search[:-1] + value + b"'", 1)
    return body
