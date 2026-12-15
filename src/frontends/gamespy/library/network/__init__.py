import abc

from frontends.library.network import DATA_SIZE as DATA_SIZE


class Server(abc.ABC):
    @abc.abstractmethod
    def start(self):
        pass
