import structlog
from fastapi import WebSocket
from collections import defaultdict

logger = structlog.get_logger("ws.connection")


class ConnectionManager:
    def __init__(self):
        # room_id -> user_id -> [WebSocket, ...]
        self.rooms: dict[str, dict[str, list[WebSocket]]] = defaultdict(dict)
        # FIXED: Initialize state for RTP capabilities
        self._rtp_capabilities: dict[str, dict[str, dict]] = defaultdict(dict)
        self.room_producers = defaultdict(dict)  # room_id -> producer_id -> meta
        self.room_user_profiles: dict[str, dict[str, dict]] = defaultdict(dict)
        # Real-time participant media state cache:
        # room_id -> user_id -> { audioOn, videoOn, screenOn, userId, userName }
        self.room_user_states: dict[str, dict[str, dict]] = defaultdict(dict)

    async def connect(self, room_id: str, user_id: str, websocket: WebSocket):
        user_sockets = self.rooms[room_id].setdefault(user_id, [])
        if websocket not in user_sockets:
            user_sockets.append(websocket)
        self.room_user_profiles[room_id][user_id] = {
            "userId": user_id,
            "userName": user_id,
        }
        self.room_user_states[room_id][user_id] = {
            "audioOn": True,
            "videoOn": True,
            "screenOn": False,
            "userId": user_id,
            "userName": user_id,
        }
        logger.info(
            "WebSocket connected",
            room_id=room_id,
            user_id=user_id,
        )

    def set_user_profile(self, room_id: str, user_id: str, profile: dict | None = None):
        next_profile = {
            "userId": user_id,
            "userName": user_id,
        }

        if isinstance(profile, dict):
            user_name = profile.get("userName")
            if isinstance(user_name, str) and user_name.strip():
                next_profile["userName"] = user_name.strip()

        self.room_user_profiles[room_id][user_id] = next_profile
        current_state = self.room_user_states.get(room_id, {}).get(user_id, {})
        self.room_user_states[room_id][user_id] = {
            **current_state,
            "userId": next_profile["userId"],
            "userName": next_profile["userName"],
        }

    def get_user_profile(self, room_id: str, user_id: str) -> dict:
        profile = self.room_user_profiles.get(room_id, {}).get(user_id) or {}
        return {
            "userId": profile.get("userId") or user_id,
            "userName": profile.get("userName") or user_id,
        }

    # Update and persist participant media state for real-time icon sync.
    def set_user_state(self, room_id: str, user_id: str, state: dict | None = None) -> dict:
        profile = self.get_user_profile(room_id, user_id)
        previous = self.room_user_states.get(room_id, {}).get(user_id, {})
        next_state = {
            "audioOn": bool(previous.get("audioOn", True)),
            "videoOn": bool(previous.get("videoOn", True)),
            "screenOn": bool(previous.get("screenOn", False)),
            "userId": profile["userId"],
            "userName": profile["userName"],
        }

        if isinstance(state, dict):
            if "audioOn" in state:
                next_state["audioOn"] = bool(state.get("audioOn"))
            if "videoOn" in state:
                next_state["videoOn"] = bool(state.get("videoOn"))
            if "screenOn" in state:
                next_state["screenOn"] = bool(state.get("screenOn"))

        self.room_user_states[room_id][user_id] = next_state
        return next_state

    def get_user_state(self, room_id: str, user_id: str) -> dict:
        return self.room_user_states.get(room_id, {}).get(user_id) or self.set_user_state(room_id, user_id, {})

    def get_room_user_states(self, room_id: str) -> dict[str, dict]:
        return dict(self.room_user_states.get(room_id, {}))

    def disconnect(self, room_id: str, user_id: str, websocket: WebSocket | None = None) -> bool:
        """
        Remove one websocket (or all sockets for user if websocket is None).
        Returns True if user is fully disconnected from room after removal.
        """
        user_fully_disconnected = False

        if room_id in self.rooms and user_id in self.rooms[room_id]:
            if websocket is None:
                self.rooms[room_id].pop(user_id, None)
                user_fully_disconnected = True
            else:
                sockets = self.rooms[room_id][user_id]
                self.rooms[room_id][user_id] = [ws for ws in sockets if ws is not websocket]
                if not self.rooms[room_id][user_id]:
                    del self.rooms[room_id][user_id]
                    user_fully_disconnected = True

            # Clean up empty room
            if not self.rooms[room_id]:
                del self.rooms[room_id]

        if not user_fully_disconnected:
            return False

        # Clean up RTP capabilities
        if room_id in self._rtp_capabilities and user_id in self._rtp_capabilities[room_id]:
            del self._rtp_capabilities[room_id][user_id]

        if room_id in self.room_producers:
            stale_ids = [
                producer_id
                for producer_id, meta in self.room_producers[room_id].items()
                if meta.get("peerId") == user_id
            ]
            for producer_id in stale_ids:
                del self.room_producers[room_id][producer_id]

            if not self.room_producers[room_id]:
                del self.room_producers[room_id]

        if room_id in self.room_user_profiles and user_id in self.room_user_profiles[room_id]:
            del self.room_user_profiles[room_id][user_id]
            if not self.room_user_profiles[room_id]:
                del self.room_user_profiles[room_id]

        if room_id in self.room_user_states and user_id in self.room_user_states[room_id]:
            del self.room_user_states[room_id][user_id]
            if not self.room_user_states[room_id]:
                del self.room_user_states[room_id]

        logger.info(
            "WebSocket disconnected",
            room_id=room_id,
            user_id=user_id,
        )
        return True

    async def broadcast(self, room_id: str, message: dict, exclude: str | None = None):
        """Broadcast to all users in room, optionally excluding one."""
        if room_id not in self.rooms:
            return

        disconnected_sockets: list[tuple[str, WebSocket]] = []
        for uid, ws_list in list(self.rooms[room_id].items()):
            if exclude and uid == exclude:
                continue
            for ws in list(ws_list):
                try:
                    await ws.send_json(message)
                except Exception as e:
                    logger.warning(
                        "Failed to send message, marking socket for cleanup",
                        room_id=room_id,
                        user_id=uid,
                        error=str(e),
                    )
                    disconnected_sockets.append((uid, ws))

        # Clean up disconnected sockets
        for uid, ws in disconnected_sockets:
            self.disconnect(room_id, uid, ws)

        logger.debug(
            "Broadcast message",
            room_id=room_id,
            message_type=message.get("type"),
            recipients=len(self.rooms.get(room_id, {})),
        )

    async def send_to_user(self, room_id: str, user_id: str, message: dict) -> bool:
        """Send message to specific user."""
        ws_list = list(self.rooms.get(room_id, {}).get(user_id) or [])
        if not ws_list:
            return False
        sent = False
        for ws in ws_list:
            try:
                await ws.send_json(message)
                sent = True
            except Exception as e:
                logger.warning(
                    "Failed to send to user socket",
                    room_id=room_id,
                    user_id=user_id,
                    error=str(e),
                )
                self.disconnect(room_id, user_id, ws)
        return sent

    def set_rtp_capabilities(
        self,
        room_id: str,
        user_id: str,
        rtp_capabilities: dict,
    ):
        # FIXED: Use self._rtp_capabilities instead of undefined self.state
        self._rtp_capabilities[room_id][user_id] = rtp_capabilities
        logger.info(
            "Set RTP capabilities",
            room_id=room_id,
            user_id=user_id,
        )

    def get_rtp_capabilities(
        self,
        room_id: str,
        user_id: str,
    ) -> dict | None:
        return self._rtp_capabilities.get(room_id, {}).get(user_id)

    def get_room_users(self, room_id: str) -> list[str]:
        """Get list of user IDs in room."""
        return list(self.rooms.get(room_id, {}).keys())
