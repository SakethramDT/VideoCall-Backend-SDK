import httpx
import structlog

logger = structlog.get_logger("mediasoup.client")


class MediasoupClient:
    """
    Thin async HTTP client for the Media SDK (mediasoup service).

    This class is STATELESS.
    All state (producers / consumers / transports) lives
    in MediaOrchestrator, not here.
    """

    def __init__(self, base_url: str, room_id: str, user_id: str, media_jwt: str):
        self.base_url = base_url.rstrip("/")
        self.room_id = room_id
        self.user_id = user_id
        self.headers = {
            "Authorization": f"Bearer {media_jwt}",
            "Content-Type": "application/json",
        }

    # ==================================================
    # RTP CAPABILITIES
    # ==================================================

    async def get_rtp_capabilities(self, room_id: str):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.get(
                f"{self.base_url}/rtp-capabilities",
                params={"roomId": room_id},
            )
            r.raise_for_status()
            return r.json()["rtpCapabilities"]

    # ==================================================
    # JOIN / RTP CAPS
    # ==================================================

    async def join(self, room_id: str, peer_id: str, ice_servers: list | None = None):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/join",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                    "iceServers": ice_servers,
                },
            )
            r.raise_for_status()
            return r.json()

    async def set_rtp_capabilities(
        self,
        room_id: str,
        peer_id: str,
        rtp_capabilities: dict,
    ):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/set-rtp-capabilities",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                    "rtpCapabilities": rtp_capabilities,
                },
            )
            r.raise_for_status()
            return r.json()

    # ==================================================
    # TRANSPORT
    # ==================================================

    async def create_transport(self, room_id: str, peer_id: str, direction: str):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/create-transport",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                    "direction": direction,
                },
            )
            r.raise_for_status()
            return r.json()

    async def connect_transport(
        self,
        room_id: str,
        transport_id: str,
        dtls_parameters: dict,
    ):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/connect-transport",
                json={
                    "roomId": room_id,
                    "transportId": transport_id,
                    "dtlsParameters": dtls_parameters,
                },
            )
            r.raise_for_status()
            return r.json()

    # ==================================================
    # PRODUCER
    # ==================================================

    async def produce(
        self,
        room_id: str,
        peer_id: str,
        transport_id: str,
        produce_params: dict,
    ):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/produce",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                    "transportId": transport_id,
                    "kind": produce_params["kind"],
                    "rtpParameters": produce_params["rtpParameters"],
                },
            )
            r.raise_for_status()
            return r.json()

    # ==================================================
    # CONSUMER
    # ==================================================

    async def consume(
        self,
        room_id: str,
        peer_id: str,
        transport_id: str,
        producer_id: str,
        rtp_capabilities: dict,
    ):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/consume",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                    "transportId": transport_id,
                    "producerId": producer_id,
                    "rtpCapabilities": rtp_capabilities,
                },
            )
            r.raise_for_status()
            return r.json()

    async def resume_consumer(
        self,
        room_id: str,
        peer_id: str,
        consumer_id: str,
    ):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/resume-consumer",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                    "consumerId": consumer_id,
                },
            )
            r.raise_for_status()

    # ==================================================
    # LEAVE / CLEANUP (DEFENSIVE)
    # ==================================================

    async def leave(self, room_id: str, peer_id: str):
        async with httpx.AsyncClient(headers=self.headers) as client:
            r = await client.post(
                f"{self.base_url}/leave",
                json={
                    "roomId": room_id,
                    "peerId": peer_id,
                },
            )
            r.raise_for_status()

    async def close_consumer(self, consumer_id: str):
        await self._safe_post("/close-consumer", {"consumerId": consumer_id})

    async def close_producer(self, producer_id: str):
        await self._safe_post("/close-producer", {"producerId": producer_id})

    async def close_transport(self, transport_id: str):
        await self._safe_post("/close-transport", {"transportId": transport_id})

    # ==================================================
    # INTERNAL
    # ==================================================

    async def _safe_post(self, path: str, payload: dict):
        """
        Cleanup calls must NEVER crash signaling.
        """
        try:
            async with httpx.AsyncClient(headers=self.headers) as client:
                r = await client.post(
                    f"{self.base_url}{path}",
                    json=payload,
                )
                r.raise_for_status()
        except Exception as e:
            logger.warning(
                "Cleanup request failed",
                path=path,
                payload=payload,
                error=str(e),
            )
