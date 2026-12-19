import logging
import os
from copy import copy
from logging.handlers import TimedRotatingFileHandler

from .configs import CONFIG
from .listener import LogWriter as LogWriter


def create_dir(path):
    """
    创建对应目录,如果该目录不存在
    """
    log_path = os.path.dirname(path)
    if not os.path.exists(log_path):
        os.makedirs(log_path)


# Keep logger identities and filenames intact. Only shorten the displayed columns.
_LABEL_LIMIT = 5
_SERVICE_ALIASES = {
    "ea.theater": "theat",
    "ea.theaterudp": "thudp",
    "ea.theaterserver": "thsrv",
    "ea.theaterserverudp": "thsud",
    "dwc.pokemongamesync": "pksyn",
    "dwc.pokemonglobalterminalgen4": "pkgt4",
    "dwc.pokemonglobalterminalgen5": "pkgt5",
    "dwc.pokemongts": "pkgts",
    "dwc.pokemonplaza": "pkplz",
    "dwc.pokemonvalidation": "pkval",
}


def service_labels(name: str) -> tuple[str, str]:
    module, _, service = name.partition(".")
    if not service:
        return module, ""
    return module[:_LABEL_LIMIT], _SERVICE_ALIASES.get(name, service[:_LABEL_LIMIT])


class LogFormatter(logging.Formatter):
    widths: tuple[int, int] = (0, 0)
    levels = {"WARNING": "WARN", "CRITICAL": "FATAL"}

    def __init__(self):
        super().__init__(
            "%(asctime)s %(labels)s %(display_level)s %(message)s", "%Y-%m-%d %H:%M:%S"
        )

    def level_label(self, level, *, global_log: bool):
        label = f"[{self.levels.get(level, level)}]"
        return label + ":" if global_log else label.ljust(7)

    def format(self, record):
        record = copy(record)
        module, service = service_labels(record.name)
        mw, sw = self.widths
        if service:
            record.labels = f"[{module}]".ljust(mw) + " " + f"[{service}]".ljust(sw)
        else:
            record.labels = f"[{module}]".ljust(mw + sw + 1)
        record.display_level = self.level_label(
            record.levelname, global_log=not service
        )
        return super().format(record)


class ColoredFormatter(LogFormatter):
    COLORS = {
        "DEBUG": "\033[94m",  # Blue
        "INFO": "\033[92m",  # Green
        "WARNING": "\033[93m",  # Yellow
        "ERROR": "\033[91m",  # Red
        "CRITICAL": "\033[41m",  # White text on Red background
    }
    RESET = "\033[0m"  # Reset to default color

    def level_label(self, level, *, global_log: bool):
        return (
            self.COLORS.get(level, self.RESET)
            + super().level_label(level, global_log=global_log)
            + self.RESET
        )


class LogManager:
    @staticmethod
    def configure_widths(names: list[str]) -> None:
        labels = [service_labels(name) for name in names]
        LogFormatter.widths = (
            max((len(module) + 2 for module, _ in labels), default=0),
            max((len(service) + 2 for _, service in labels), default=0),
        )

    @staticmethod
    def create(logger_name: str) -> "LogWriter":
        log_file_path = CONFIG.logging.path
        create_dir(log_file_path)
        file_name = f"{log_file_path}/{logger_name}.log"
        log_level = logging.getLevelName(CONFIG.logging.min_log_level.upper())

        if not logging.getLogger().handlers:
            root_file = logging.FileHandler(file_name, encoding="utf-8")
            root_file.setFormatter(LogFormatter())
            logging.basicConfig(handlers=[root_file], level=log_level)
        # 滚动日志文件
        file_handler = TimedRotatingFileHandler(
            file_name,
            when="midnight",
            interval=1,
            backupCount=7,
            encoding="utf-8",
        )
        file_handler.setFormatter(LogFormatter())

        # create console log handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(ColoredFormatter())
        # create logger
        logger = logging.getLogger(logger_name)
        logger.propagate = False
        logger.setLevel(log_level)
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        return LogWriter(logger)

    @staticmethod
    def logger_exists(name) -> bool:
        logger = logging.getLogger(name)
        is_exist = len(logger.handlers) > 0
        return is_exist


GLOBAL_LOGGER = LogManager.create("unispy")
"""
the global logger of unispy
"""
