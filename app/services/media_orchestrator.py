import structlog
from app.services.mediasoup_client import MediasoupClient
from app.repositories.media_repo import MediaRepository
from app.core.security.jwt import VideoJWTService

logger = structlog.get_logger("service.media")


class MediaOrchestrator:
    """
    One MediaOrchestrator instance == one peer connection.

    Responsibilities:
    - Join / leave mediasoup room
    - Create transports
    - Produce tracks
    - Consume tracks (client-driven)
    """

    def __init__(
        self,
        mediasoup: MediasoupClient,
        room_id: str,
        user_id: str,
        repo: MediaRepository | None = None,
    ):
        self.ms = mediasoup
        self.room_id = room_id
        self.user_id = user_id
        self.repo = repo
        self.jwt_service = VideoJWTService()

        self._joined = False

        # transportId -> { id, direction, ... }
        self._transports: dict[str, dict] = {}

        # producerId -> { transportId, kind }
        self._producers: dict[str, dict] = {}

        # consumerId -> consumerInfo
        self._consumers: dict[str, dict] = {}

        # authoritative RTP caps from client
        self._client_rtp_capabilities: dict | None = None

    # =====================================================
    # JOIN / RTP
    # =====================================================

    async def handle_join(self, ice_servers: list | None = None):
        """
        Register peer with Media SDK.
        """
        await self.ms.join(self.room_id, self.user_id, ice_servers)
        self._joined = True

        logger.info(
            "Peer joined media room",
            room_id=self.room_id,
            user_id=self.user_id,
            ice_servers=ice_servers,
        )

    async def handle_router_rtp_caps(self):
        """
        Get router RTP capabilities.
        """
        return await self.ms.get_rtp_capabilities(self.room_id)

    async def set_client_rtp_capabilities(self, rtp_capabilities: dict):
        """
        Store and forward client RTP capabilities.
        """
        self._client_rtp_capabilities = rtp_capabilities

        await self.ms.set_rtp_capabilities(
            room_id=self.room_id,
            peer_id=self.user_id,
            rtp_capabilities=rtp_capabilities,
        )

        logger.info(
            "Client RTP capabilities set",
            room_id=self.room_id,
            user_id=self.user_id,
        )

    # =====================================================
    # TRANSPORT
    # =====================================================

    async def handle_create_transport(self, direction: str):
        """
        Create send or recv transport.
        """
        transport = await self.ms.create_transport(
            room_id=self.room_id,
            peer_id=self.user_id,
            direction=direction,
        )

        self._transports[transport["id"]] = {
            **transport,
            "direction": direction,
        }

        logger.info(
            "Transport created",
            room_id=self.room_id,
            user_id=self.user_id,
            transport_id=transport["id"],
            direction=direction,
        )

        return transport

    async def handle_connect_transport(
        self,
        room_id: str,
        transport_id: str,
        dtls_parameters: dict,
    ):
        """
        Connect transport (DTLS).
        """
        if transport_id not in self._transports:
            raise ValueError(f"Transport not found: {transport_id}")

        await self.ms.connect_transport(
            room_id=room_id,
            transport_id=transport_id,
            dtls_parameters=dtls_parameters,
        )

        logger.info(
            "Transport connected",
            room_id=room_id,
            transport_id=transport_id,
        )

    # =====================================================
    # PRODUCE
    # =====================================================

    async def handle_produce(
        self,
        transport_id: str,
        kind: str,
        rtp_parameters: dict,
    ):
        """
        Create producer.
        """
        if transport_id not in self._transports:
            raise ValueError(f"Transport not found: {transport_id}")

        result = await self.ms.produce(
            room_id=self.room_id,
            peer_id=self.user_id,
            transport_id=transport_id,
            produce_params={
                "kind": kind,
                "rtpParameters": rtp_parameters,
            },
        )

        producer_id = result["producerId"]

        self._producers[producer_id] = {
            "transportId": transport_id,
            "kind": kind,
        }

        logger.info(
            "Producer created",
            room_id=self.room_id,
            user_id=self.user_id,
            producer_id=producer_id,
            kind=kind,
        )

        return result

    # =====================================================
    # CONSUME (CLIENT-DRIVEN)
    # =====================================================

    async def handle_consume(
        self,
        transport_id: str,
        producer_id: str,
        rtp_capabilities: dict | None = None,
    ):
        """
        Create consumer on recv transport.

        RTP capabilities MUST already be set via set_client_rtp_capabilities().
        """
        if transport_id not in self._transports:
            raise ValueError(f"Transport not found: {transport_id}")

        if not self._client_rtp_capabilities:
            raise RuntimeError("Client RTP capabilities not set")

        result = await self.ms.consume(
            room_id=self.room_id,
            peer_id=self.user_id,
            transport_id=transport_id,
            producer_id=producer_id,
            rtp_capabilities=self._client_rtp_capabilities,
        )

        consumer_id = result["id"]

        self._consumers[consumer_id] = result

        logger.info(
            "Consumer created",
            room_id=self.room_id,
            user_id=self.user_id,
            consumer_id=consumer_id,
            producer_id=producer_id,
        )

        return result

    async def resume_consumer(self, consumer_id: str):
        """
        Resume paused consumer.
        """
        if consumer_id not in self._consumers:
            return

        await self.ms.resume_consumer(
            self.room_id,
            self.user_id,
            consumer_id,
        )

        logger.info(
            "Consumer resumed",
            room_id=self.room_id,
            user_id=self.user_id,
            consumer_id=consumer_id,
        )

    async def close_producer(self, producer_id: str):
        """
        Close a specific producer and forget local mapping.
        """
        if hasattr(self.ms, "close_producer"):
            await self.ms.close_producer(producer_id)

        self._producers.pop(producer_id, None)

        logger.info(
            "Producer closed",
            room_id=self.room_id,
            user_id=self.user_id,
            producer_id=producer_id,
        )

    # =====================================================
    # CLEANUP
    # =====================================================

    async def cleanup(self):
        """
        Cleanup all mediasoup resources for this peer.
        """
        if not self._joined:
            return

        for consumer_id in list(self._consumers.keys()):
            if hasattr(self.ms, "close_consumer"):
                await self.ms.close_consumer(consumer_id)

        for producer_id in list(self._producers.keys()):
            if hasattr(self.ms, "close_producer"):
                await self.ms.close_producer(producer_id)

        for transport_id in list(self._transports.keys()):
            if hasattr(self.ms, "close_transport"):
                await self.ms.close_transport(transport_id)

        if hasattr(self.ms, "leave"):
            await self.ms.leave(self.room_id, self.user_id)

        self._consumers.clear()
        self._producers.clear()
        self._transports.clear()

        logger.info(
            "Media resources cleaned up",
            room_id=self.room_id,
            user_id=self.user_id,
        )
