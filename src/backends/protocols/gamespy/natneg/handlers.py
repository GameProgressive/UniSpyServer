from core.settings import runtime_options
from datetime import datetime
from time import sleep

from backends.library.abstractions.contracts import OKResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import InitPacketCaches, NatResultCaches
from core.contracts.natneg.enums import (
    ConnectPacketStatus,
    NatClientIndex,
    NatPortType,
)
from core.contracts.natneg.exceptions import NatNegException
from core.contracts.natneg.results import ConnectResult

from . import data as data
from .helpers import NatProtocolHelper, NatStrategy
from .requests import (
    ConnectRequest,
    InitRequest,
    ReportRequest,
)
from .responses import ConnectResponse


class InitHandler(HandlerBase):
    _request: InitRequest
    response: OKResponse

    def __init__(self, request: InitRequest) -> None:
        assert isinstance(request, InitRequest)
        super().__init__(request)

    def _data_operate(self) -> None:
        data.clean_expired_init_cache(self._session)
        info = data.get_init_cache(
            self._request.data.cookie,
            self._request.data.client_index,
            self._request.data.port_type,
            self._session,
        )
        if info is None:
            info = InitPacketCaches(
                server_id=self._request.info.server_id,
                public_ip=self._request.info.client_ip,
                public_port=self._request.info.client_port,
                cookie=self._request.data.cookie,
                version=self._request.data.version,
                port_type=self._request.data.port_type,
                client_index=self._request.data.client_index,
                game_name=self._request.data.game_name,
                use_game_port=self._request.data.use_game_port,
                private_ip=self._request.data.private_ip,
                private_port=self._request.data.private_port,
                update_time=datetime.now(),
            )
            data.add_init_packet(info, self._session)
        else:
            info.public_ip = self._request.info.client_ip
            info.public_port = self._request.info.client_port
            info.private_ip = self._request.data.private_ip
            info.private_port = self._request.data.private_port
            info.use_game_port = self._request.data.use_game_port
            info.update_time = datetime.now()  # type: ignore
            data.update_init_info(info, self._session)


class ConnectHandler(HandlerBase):
    _request: ConnectRequest
    _strategy: NatStrategy | None
    _is_valid: bool
    response: ConnectResponse

    def __init__(self, request: ConnectRequest, *, direct_only: bool = False) -> None:
        self.direct_only = direct_only
        super().__init__(request)
        assert isinstance(request, ConnectRequest)
        self._strategy = None

    def _data_operate(self) -> None:
        # first sleep 5 time to
        sleep(2)
        self._get_client_pair()

    def _get_client_pair(self) -> None:
        # analysis NAT of both parties and find the proper ips
        init_infos_1 = data.get_init_caches(
            self._request.data.cookie, self._request.data.client_index, self._session
        )
        # choose the other index of the currect client
        if self._request.data.client_index == NatClientIndex.GAME_CLIENT:
            client_index_2 = NatClientIndex.GAME_SERVER
        else:
            client_index_2 = NatClientIndex.GAME_CLIENT
        init_infos_2 = data.get_init_caches(
            self._request.data.cookie, client_index_2, self._session
        )
        if len(init_infos_1) == 0 or len(init_infos_2) == 0:
            self._is_valid = False
            self.logger.info(
                f"client1 init count:{len(init_infos_1)}, client2 init count:{len(init_infos_2)}"
            )
            return
        else:
            self._is_valid = True

        assert isinstance(init_infos_1[0].public_ip, str)
        assert isinstance(init_infos_2[0].public_ip, str)
        nat_fail_infos = data.get_nat_result_info_by_ip(
            init_infos_1[0].public_ip, self._session
        )
        if not self.direct_only:
            # Both sides must select the same relay, even when only one reported failure.
            if init_infos_1[0].public_ip != init_infos_2[0].public_ip:
                nat_fail_infos = nat_fail_infos + data.get_nat_result_info_by_ip(
                    init_infos_2[0].public_ip, self._session
                )
            self._relay_peers = []
            self._local_peers = []
            for infos in (init_infos_1, init_infos_2):
                ports = {entry.port_type: entry for entry in infos}
                peer = (
                    ports.get(NatPortType.GP) or ports.get(NatPortType.NN3) or infos[0]
                )
                if peer.use_game_port and NatPortType.GP not in ports:
                    self._is_valid = False
                    return
                if peer.server_id == self._request.info.server_id:
                    self._local_peers.append((peer.public_ip, peer.public_port))
                self._relay_peers.append(f"{peer.public_ip}:{peer.public_port}")
        self._strategy = NatStrategy.USE_GAME_TRAFFIC_RALEY
        if not self.direct_only and any(
            not report.is_success for report in nat_fail_infos
        ):
            self._strategy = NatStrategy.USE_GAME_TRAFFIC_RALEY
        else:
            self._helper1 = NatProtocolHelper(init_infos_1)
            self._helper2 = NatProtocolHelper(init_infos_2)
            self._strategy = NatProtocolHelper.choose_nat_strategy(
                self._helper1, self._helper2
            )

    def _result_construct(self) -> None:
        if not self._is_valid:
            self._result = ConnectResult(
                is_both_client_ready=False,
                ip=None,
                port=None,
                status=None,
                version=self._request.data.version,
                cookie=self._request.data.cookie,
            )
            return

        if self._strategy == NatStrategy.USE_PRIVATE_IP:
            self._result = ConnectResult(
                is_both_client_ready=True,
                ip=self._helper2.private_ip,
                port=self._helper2.private_port,
                status=ConnectPacketStatus.NO_ERROR,
                version=self._request.data.version,
                cookie=self._request.data.cookie,
            )
        elif self._strategy == NatStrategy.USE_PUBLIC_IP:
            self._result = ConnectResult(
                is_both_client_ready=True,
                ip=self._helper2.public_ip,
                port=self._helper2.public_port,
                status=ConnectPacketStatus.NO_ERROR,
                version=self._request.data.version,
                cookie=self._request.data.cookie,
            )

        elif self._strategy == NatStrategy.USE_GAME_TRAFFIC_RALEY:
            if self.direct_only:
                self._result = ConnectResult(
                    is_both_client_ready=True,
                    ip="0.0.0.0",
                    port=0,
                    status=ConnectPacketStatus.INIT_PACKET_TIMEOUT,
                    version=self._request.data.version,
                    cookie=self._request.data.cookie,
                )
                return
            if runtime_options.get("UNISPY_URS_API_URL"):
                from backends.protocols.gamespy.urs import allocate
                from core.contracts.urs import CreateRelay

                cookie = self._request.data.cookie
                allocated = allocate(
                    self._request.info,
                    CreateRelay(
                        kind="natneg",
                        label=f"natneg:{cookie & 0xFFFFFFFF:08x}",
                        reuse_label=True,
                        participants=self._relay_peers,
                        max_participants=2,
                    ),
                    self._session,
                )
                self._result = ConnectResult(
                    is_both_client_ready=True,
                    ip=allocated[1] if allocated else "0.0.0.0",
                    port=allocated[2] if allocated else 0,
                    status=ConnectPacketStatus.NO_ERROR
                    if allocated
                    else ConnectPacketStatus.INIT_PACKET_TIMEOUT,
                    version=self._request.data.version,
                    cookie=cookie,
                )
                return
            # Only the listener which observed both game sockets can reserve them.
            # The frontend fills in the bound address before encoding CONNECT.
            ready = len(set(self._local_peers)) == 2
            self._result = ConnectResult(
                is_both_client_ready=True,
                ip="0.0.0.0",
                port=0,
                relay_peers=tuple(self._local_peers) if ready else None,
                status=ConnectPacketStatus.NO_ERROR
                if ready
                else ConnectPacketStatus.INIT_PACKET_TIMEOUT,
                version=self._request.data.version,
                cookie=self._request.data.cookie,
            )


class ReportHandler(HandlerBase):
    _request: ReportRequest
    response: OKResponse

    def _data_operate(self) -> None:
        init_cache = data.get_init_cache(
            self._request.data.cookie,
            self._request.data.client_index,
            self._request.data.port_type,
            self._session,
        )
        # The SDK reports GP even when it only opened a negotiation socket.
        if init_cache is None and self._request.data.port_type == NatPortType.GP:
            init_cache = data.get_init_cache(
                self._request.data.cookie,
                self._request.data.client_index,
                NatPortType.NN1,
                self._session,
            )
            if init_cache is not None and init_cache.use_game_port:
                init_cache = None
        if init_cache is None:
            raise NatNegException(
                f"No init package found for report pacakge cookie: {self._request.data.cookie} client_index: {self._request.data.client_index}"
            )
        report_cache = NatResultCaches(
            cookie=self._request.data.cookie,
            public_ip=init_cache.public_ip,
            private_ip=init_cache.private_ip,
            is_success=self._request.data.is_nat_success,
            port_mapping_scheme=self._request.data.mapping_scheme,
            nat_type=self._request.data.nat_type,
            port_type=self._request.data.port_type,
            client_index=self._request.data.client_index,
            game_name=self._request.data.game_name,
        )
        data.update_nat_result_info(report_cache, self._session)
