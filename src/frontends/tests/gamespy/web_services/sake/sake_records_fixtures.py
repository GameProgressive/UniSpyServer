FIELDS = "<fields><string>score</string><string>recordid</string></fields>"


def soap(command, params="", table="players", credentials=""):
    return (
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        f'<soap:Body><{command} xmlns="http://gamespy.net/sake">'
        f"<gameid>1</gameid><tableid>{table}</tableid>{credentials}{params}"
        f"</{command}></soap:Body></soap:Envelope>"
    )


def score(value):
    return (
        "<values><RecordField><name>score</name><value><intValue>"
        f"<value>{value}</value></intValue></value></RecordField></values>"
    )


def specific(record_id):
    return f"<recordids><int>{record_id}</int></recordids>{FIELDS}"


def vote(record_id, rating):
    return f"<recordid>{record_id}</recordid><rating>{rating}</rating>"
