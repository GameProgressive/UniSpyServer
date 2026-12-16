from enum import StrEnum


class ServicePath(StrEnum):
    SAKE = "SakeStorageServer/StorageServer.asmx"
    PUBLIC = "SakeStorageServer/Public/StorageServer.asmx"
    AUTH = "AuthService/AuthService.asmx"
    COMPETITION = "/CompetitionService/CompetitionService.asmx"
    SUBMISSION = "/ATLAS/SubmissionService/2.0/SubmissionService.asmx"
    CONFIG = "/AtlasDataServices/GameConfig.asmx"
    STATISTICS = "/ATLAS/DataService/2.0/StatisticsService.svc"
