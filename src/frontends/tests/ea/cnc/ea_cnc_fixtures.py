BODY = (
    b"seed=-1,slotNum=0,sawDesync=0,sawGameEnd=1,winningTeam=0,disconEnd=0,"
    b"duration=900,numPlayers=1,isQM=1,map=maps/test,ladderIP=127.0.0.1,ladderPort=4325,"
    b"player0=Jos\xe9,side0=America,playerID0=0,locale0=0,unitsKilled0=0,unitsLost0=0,"
    b"unitsBuilt0=0,buildingsKilled0=0,buildingsLost0=0,buildingsBuilt0=0,fps0=0,"
    b"cash0=0,capturedTech0=0,discon0=0"
)


def report(body: bytes) -> bytes:
    return body + b",size=%010d" % (len(body) + 16)
