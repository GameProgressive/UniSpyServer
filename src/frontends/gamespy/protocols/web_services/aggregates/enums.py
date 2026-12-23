from enum import StrEnum


class ServicePath(StrEnum):
    SAKE = "SakeStorageServer/StorageServer.asmx"
    PUBLIC = "SakeStorageServer/Public/StorageServer.asmx"
    DIRECT2GAME = "/Direct2Game/Direct2Game.asmx"
    COMMERCE = "/CommerceService/CommerceService.asmx"
    AUTH = "AuthService/AuthService.asmx"
    COMPETITION = "/CompetitionService/CompetitionService.asmx"
    SUBMISSION = "/ATLAS/SubmissionService/2.0/SubmissionService.asmx"
    CONFIG = "/AtlasDataServices/GameConfig.asmx"
    STATISTICS = "/ATLAS/DataService/2.0/StatisticsService.svc"
