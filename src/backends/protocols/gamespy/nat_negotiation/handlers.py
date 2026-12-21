from datetime import datetime
from time import sleep

from backends.library.abstractions.contracts import OKResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.database.pg_orm import InitPacketCaches, NatResultCaches
from core.contracts.nat_negotiation.enums import (
    NatClientIndex,
)
from core.contracts.nat_negotiation.exceptions import NatNegException
from core.contracts.nat_negotiation.results import ConnectResult, Observation

from . import data as data
from .requests import (
    ConnectRequest,
    InitRequest,
    ReportRequest,
)
from .responses import ConnectResponse


class InitHandler(HandlerBase):
    _request: InitRequest
    _result: None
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
    _result: ConnectResult
    _observations: tuple[list[Observation], list[Observation]] | None
    response: ConnectResponse

    def __init__(self, request: ConnectRequest, *, direct_only: bool = False) -> None:
        self.direct_only = direct_only
        super().__init__(request)
        assert isinstance(request, ConnectRequest)

    def _data_operate(self) -> None:
        # first sleep 5 time to
        sleep(2)
        self._get_client_pair()

    def _get_client_pair(self) -> None:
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
        self._observations = None
        self._prior_failure = False
        if not init_infos_1 or not init_infos_2:
            return

        def observed(row):
            return Observation.model_validate(row, from_attributes=True).model_copy(
                update={
                    "local": str(row.server_id) == str(self._request.info.server_id)
                }
            )

        self._observations = (
            [observed(row) for row in init_infos_1],
            [observed(row) for row in init_infos_2],
        )
        if not self.direct_only:
            self._prior_failure = any(
                not report.is_success
                for ip in {init_infos_1[0].public_ip, init_infos_2[0].public_ip}
                for report in data.get_nat_result_info_by_ip(ip, self._session)
            )

    def _result_construct(self):
        self._result = ConnectResult(
            is_both_client_ready=bool(self._observations),
            observations=self._observations,
            relay_allowed=not self.direct_only,
            prior_failure=self._prior_failure,
            remote_relay=self._request.data.remote_relay,
            ip=None,
            port=None,
            status=None,
            version=self._request.data.version,
            cookie=self._request.data.cookie,
        )


class ReportHandler(HandlerBase):
    _request: ReportRequest
    _result: None
    response: OKResponse

    def _data_operate(self) -> None:
        init_cache = data.get_init_cache(
            self._request.data.cookie,
            self._request.data.client_index,
            self._request.data.port_type,
            self._session,
        )
        # The SDK reports GP even when it only opened a negotiation socket.
        if init_cache is None and self._request.data.fallback_port is not None:
            init_cache = data.get_init_cache(
                self._request.data.cookie,
                self._request.data.client_index,
                self._request.data.fallback_port,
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
