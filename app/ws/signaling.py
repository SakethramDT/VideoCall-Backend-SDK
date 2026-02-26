from fastapi import WebSocket, WebSocketDisconnect
import structlog

from app.ws.auth import authenticate_ws
from app.ws.connection import ConnectionManager
from app.ws.chat_bus import ChatBus
from app.db.session import AsyncSessionLocal
from app.repositories.chat_repo import ChatRepository
from app.repositories.participant_repo import ParticipantRepository
from app.services.chat_service import ChatService
from app.services.media_orchestrator import MediaOrchestrator
from app.services.mediasoup_client import MediasoupClient
from app.core.settings import settings

logger = structlog.get_logger("ws.signaling")

manager = ConnectionManager()
chat_bus = ChatBus()


async def _handle_chat_bus_message(payload: dict):
    room_id = payload.get("room_id")
    message = payload.get("message")
    exclude_user_id = payload.get("exclude_user_id")
    if not room_id or not message:
        return
    await manager.broadcast(room_id, message, exclude=exclude_user_id)


async def startup_ws_services():
    await chat_bus.start(_handle_chat_bus_message)


async def shutdown_ws_services():
    await chat_bus.stop()


async def signaling_endpoint(ws: WebSocket):
    # --------------------------------------------------
    # AUTH
    # --------------------------------------------------
    token = ws.query_params.get("token")
    auth_payload = authenticate_ws(token)

    room_id = auth_payload["room_id"]
    user_id = auth_payload["sub"]
    tenant_id = auth_payload.get("tenant_id", "local-tenant")

    await ws.accept()

    joined = False

    orchestrator = MediaOrchestrator(
        mediasoup=MediasoupClient(
            base_url=settings.media_base_url,
            room_id=room_id,
            user_id=user_id,
            media_jwt=token,
        ),
        room_id=room_id,
        user_id=user_id,
    )

    await manager.connect(room_id, user_id, ws)

    try:
        while True:
            msg = await ws.receive_json()
            msg_type = msg.get("type")
            payload = msg.get("payload", {})

            logger.info(
                "[WS] message received",
                room_id=room_id,
                user_id=user_id,
                type=msg_type,
            )

            # ==================================================
            # JOIN
            # ==================================================
             
            if msg_type == "join":

                if joined:
                    logger.warning("Duplicate join ignored", user_id=user_id)
                    continue

                joined = True

                #  FIX: extract iceServers from payload
                ice_servers = payload.get("iceServers")
                requested_user_name = (
                    payload.get("userName")
                    or (payload.get("metadata") or {}).get("userName")
                    or user_id
                )
                manager.set_user_profile(
                    room_id,
                    user_id,
                    {
                        "userId": user_id,
                        "userName": str(requested_user_name),
                    },
                )
                # Initialize state snapshot for this participant so other peers
                # can render correct mic/cam/screen icons even before track events.
                manager.set_user_state(
                    room_id,
                    user_id,
                    {
                        "audioOn": True,
                        "videoOn": True,
                        "screenOn": False,
                    },
                )

                await orchestrator.handle_join(ice_servers=ice_servers)

                await ws.send_json({
                    "type": "room-joined",
                    "payload": { "roomId": room_id }
                })

                caps = await orchestrator.handle_router_rtp_caps()
                await ws.send_json({
                    "type": "router-rtp-capabilities",
                    "payload": { "rtpCapabilities": caps }
                })

                # ðŸ”¥ REPLAY ALL EXISTING ROOM PRODUCERS
                for producer_id, meta in manager.room_producers[room_id].items():
                    if meta["peerId"] == user_id:
                        continue
                    profile = manager.get_user_profile(room_id, meta["peerId"])

                    await ws.send_json({
                        "type": "new-producer",
                        "payload": {
                            "producerId": producer_id,
                            "peerId": meta["peerId"],
                            "kind": meta["kind"],
                            "source": meta.get("source"),
                            "userId": profile.get("userId"),
                            "userName": profile.get("userName"),
                        },
                    })

                # Replay current participant state cache to newly joined peer.
                for state_peer_id, state in manager.get_room_user_states(room_id).items():
                    if state_peer_id == user_id:
                        continue
                    await ws.send_json(
                        {
                            "type": "participant-state",
                            "payload": {
                                "peerId": state_peer_id,
                                "participantId": state_peer_id,
                                "userId": state.get("userId") or state_peer_id,
                                "userName": state.get("userName") or state_peer_id,
                                "audioOn": bool(state.get("audioOn", True)),
                                "videoOn": bool(state.get("videoOn", True)),
                                "screenOn": bool(state.get("screenOn", False)),
                            },
                        }
                    )



            # ==================================================
            # CLIENT RTP CAPABILITIES
            # ==================================================
            elif msg_type == "client-rtp-capabilities":
                rtp_capabilities = payload.get("rtpCapabilities")
                if not rtp_capabilities:
                    logger.error("CLIENT RTP CAPS MISSING", user_id=user_id)
                    return

                await orchestrator.set_client_rtp_capabilities(rtp_capabilities)

                # Create SEND + RECV transports
                for direction in ("send", "recv"):
                    transport = await orchestrator.handle_create_transport(direction)

                    await ws.send_json({
                        "type": "create-transport",
                        "payload": {
                            "direction": direction,
                            "transportOptions": transport,
                        },
                    })

               

            # ==================================================
            # CONNECT TRANSPORT (DTLS)
            # ==================================================
            elif msg_type == "connect-transport":
                await orchestrator.handle_connect_transport(
                    room_id=payload["roomId"],
                    transport_id=payload["transportId"],
                    dtls_parameters=payload["dtlsParameters"],
                )

                # âœ… CRITICAL ACK (unblocks client)
                await ws.send_json({
                    "type": "transport-connected",
                    "payload": {
                        "transportId": payload["transportId"]
                    }
                })

            # ==================================================
            # PRODUCE
            # ==================================================
            elif msg_type == "produce":
                logger.info(
                    "[PRODUCE] from client",
                    room_id=room_id,
                    user_id=user_id,
                    kind=payload["kind"],
                )

                app_data = payload.get("appData") or {}
                source = (
                    app_data.get("source")
                    or ("camera" if payload["kind"] == "video" else "microphone")
                )

                result = await orchestrator.handle_produce(
                    payload["transportId"],
                    payload["kind"],
                    payload["rtpParameters"],
                )

                producer_id = result["producerId"]

                # âœ… GLOBAL ROOM REGISTRY
                manager.room_producers[room_id][producer_id] = {
                    "peerId": user_id,
                    "kind": payload["kind"],
                    "source": source,
                }
                profile = manager.get_user_profile(room_id, user_id)

                # ACK producer
                await ws.send_json({
                    "type": "produced",
                    "payload": { "producerId": producer_id }
                })

                # Notify everyone else
                for uid in manager.get_room_users(room_id):
                    if uid == user_id:
                        continue

                    await manager.send_to_user(
                        room_id,
                        uid,
                        {
                            "type": "new-producer",
                            "payload": {
                                "producerId": producer_id,
                                "peerId": user_id,
                                "kind": payload["kind"],
                                "source": source,
                                "userId": profile.get("userId"),
                                "userName": profile.get("userName"),
                            },
                        },
                    )


            # ==================================================
            # CONSUME
            # ==================================================
            elif msg_type == "consume":
                if not payload.get("transportId"):
                    logger.error("CONSUME missing transportId", payload=payload)
                    return

                result = await orchestrator.handle_consume(
                    payload["transportId"],
                    payload["producerId"],
                    payload["rtpCapabilities"],
                )

                producer_meta = manager.room_producers.get(room_id, {}).get(
                    payload["producerId"],
                    {},
                )
                producer_peer_id = (
                    result.get("appData", {}).get("peerId")
                    or result.get("peerId")
                    or producer_meta.get("peerId")
                )

                if not producer_peer_id:
                    logger.warning(
                        "Producer peer mapping missing for consume",
                        room_id=room_id,
                        consumer_user_id=user_id,
                        producer_id=payload["producerId"],
                    )
                    producer_peer_id = user_id

                producer_source = producer_meta.get("source")
                producer_profile = manager.get_user_profile(room_id, producer_peer_id)

                await ws.send_json({
                    "type": "consume",
                    "payload": {
                        "consumerOptions": {
                            "id": result["id"],
                            "producerId": payload["producerId"],
                            "kind": result["kind"],
                            "rtpParameters": result["rtpParameters"],
                            "appData": {
                                "peerId": producer_peer_id,
                                "source": producer_source,
                                "userId": producer_profile.get("userId"),
                                "userName": producer_profile.get("userName"),
                            },
                        }
                    }
                })

            # ==================================================
            # CLOSE PRODUCER
            # ==================================================
            elif msg_type == "close-producer":
                producer_id = payload.get("producerId")
                if not producer_id:
                    logger.warning("close-producer missing producerId", payload=payload)
                    continue

                producer_meta = manager.room_producers.get(room_id, {}).pop(
                    producer_id,
                    None,
                ) or {}

                await orchestrator.close_producer(producer_id)

                close_source = (
                    payload.get("source")
                    or producer_meta.get("source")
                    or ("camera" if (payload.get("kind") or producer_meta.get("kind")) == "video" else "microphone")
                )
                close_kind = payload.get("kind") or producer_meta.get("kind")

                for uid in manager.get_room_users(room_id):
                    if uid == user_id:
                        continue
                    await manager.send_to_user(
                        room_id,
                        uid,
                        {
                            "type": "producer-closed",
                            "payload": {
                                "producerId": producer_id,
                                "peerId": user_id,
                                "kind": close_kind,
                                "source": close_source,
                            },
                        },
                    )

            # ==================================================
            # RESUME CONSUMER
            # ==================================================
            elif msg_type == "resume-consumer":
                await orchestrator.resume_consumer(payload["consumerId"])

            # ==================================================
            # PARTICIPANT STATE UPDATE (mic/cam/screen)
            # ==================================================
            elif msg_type == "participant-state:update":
                # Persist participant state in backend cache and fan out to room.
                state = manager.set_user_state(
                    room_id,
                    user_id,
                    {
                        "audioOn": payload.get("audioOn"),
                        "videoOn": payload.get("videoOn"),
                        "screenOn": payload.get("screenOn"),
                    },
                )
                state_payload = {
                    "peerId": user_id,
                    "participantId": user_id,
                    "userId": state.get("userId") or user_id,
                    "userName": state.get("userName") or user_id,
                    "audioOn": bool(state.get("audioOn", True)),
                    "videoOn": bool(state.get("videoOn", True)),
                    "screenOn": bool(state.get("screenOn", False)),
                }
                await manager.broadcast(
                    room_id,
                    {"type": "participant-state", "payload": state_payload},
                    exclude=user_id,
                )

            # ==================================================
            # CHAT SEND
            # ==================================================
            elif msg_type == "chat:send":
                if not settings.chat_enabled:
                    await ws.send_json(
                        {
                            "type": "chat:error",
                            "payload": {
                                "clientMessageId": payload.get("clientMessageId"),
                                "error": "Chat is disabled",
                            },
                        }
                    )
                    continue

                if not joined:
                    await ws.send_json(
                        {
                            "type": "chat:error",
                            "payload": {
                                "clientMessageId": payload.get("clientMessageId"),
                                "error": "Join room first",
                            },
                        }
                    )
                    continue

                async with AsyncSessionLocal() as db:
                    chat_service = ChatService(
                        chat_repo=ChatRepository(db),
                        participant_repo=ParticipantRepository(db),
                        max_message_length=settings.chat_max_message_length,
                    )
                    try:
                        await chat_service.ensure_room_membership(
                            room_id=room_id,
                            user_id=user_id,
                        )
                        saved = await chat_service.save_message(
                            tenant_id=tenant_id,
                            room_id=room_id,
                            user_id=user_id,
                            sender_name=payload.get("senderName"),
                            text=payload.get("text"),
                            client_message_id=payload.get("clientMessageId"),
                            metadata=payload.get("metadata"),
                        )
                    except Exception as exc:
                        await ws.send_json(
                            {
                                "type": "chat:error",
                                "payload": {
                                    "clientMessageId": payload.get("clientMessageId"),
                                    "error": str(exc),
                                },
                            }
                        )
                        continue

                await ws.send_json(
                    {
                        "type": "chat:ack",
                        "payload": {
                            "clientMessageId": payload.get("clientMessageId"),
                            "messageId": saved["id"],
                            "createdAt": saved["created_at"],
                        },
                    }
                )

                outbound = {
                    "type": "chat:new",
                    "payload": saved,
                }
                await ws.send_json(outbound)

                published = await chat_bus.publish_room_event(
                    room_id=room_id,
                    payload={
                        "room_id": room_id,
                        "exclude_user_id": user_id,
                        "message": outbound,
                    },
                )
                if not published:
                    await manager.broadcast(room_id, outbound, exclude=user_id)

            # ==================================================
            # CHAT READ
            # ==================================================
            elif msg_type == "chat:read":
                if not settings.chat_enabled:
                    continue

                read_payload = {
                    "type": "chat:read",
                    "payload": {
                        "room_id": room_id,
                        "user_id": user_id,
                        "last_read_message_id": payload.get("lastReadMessageId"),
                        "read_at": payload.get("readAt"),
                    },
                }
                published = await chat_bus.publish_room_event(
                    room_id=room_id,
                    payload={
                        "room_id": room_id,
                        "exclude_user_id": user_id,
                        "message": read_payload,
                    },
                )
                if not published:
                    await manager.broadcast(room_id, read_payload, exclude=user_id)

            # ==================================================
            # UNKNOWN
            # ==================================================
            else:
                logger.warning("Unknown WS message", msg_type=msg_type)

    except WebSocketDisconnect:
        logger.info("WS disconnected", user_id=user_id)

    finally:
        user_fully_left = manager.disconnect(room_id, user_id, ws)
        if user_fully_left:
            # Notify peers only when this user's final socket leaves the room.
            for uid in manager.get_room_users(room_id):
                await manager.send_to_user(
                    room_id,
                    uid,
                    {
                        "type": "peer-left",
                        "payload": {"peerId": user_id},
                    },
                )
            await orchestrator.cleanup()

