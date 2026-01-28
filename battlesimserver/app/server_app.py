from __future__ import annotations

import uuid
from logging import getLogger
from typing import Optional

from pydantic import ValidationError
from starlette.websockets import WebSocket, WebSocketDisconnect

from battlesimcommon import protocol
from battlesimcommon.messages import (
    JoinPayload,
    JoinedPayload,
    QueuedPayload,
    MatchFoundPayload,
    ErrorPayload,
    PlayerInfo,
)
from battlesimcommon.type_defs import Player, Room, is_client_message, MessageType
from battlesimcommon.version import PROTOCOL_VERSION


logger = getLogger("battlesim.server")


class ServerApp:
    def __init__(self):
        self.waiting_player: Optional[Player] = None
        self.rooms: dict[str, Room] = {}

    async def handle_connection(self, ws: WebSocket) -> None:
        await ws.accept()
        logger.info("WebSocket connection accepted.")
        player: Optional[Player] = None

        try:
            while True:
                try:
                    raw = await ws.receive_text()
                except WebSocketDisconnect as e:
                    logger.info(f"WebSocket disconnected: code={e.code}, reason={e.reason}")
                    break

                logger.debug("WebSocket received: %s", raw)

                try:
                    msg = protocol.decode_message(raw)
                except ValidationError as e:
                    logger.warning("Invalid message format: %s", e)
                    await self._safe_send_error(ws, "Invalid message format.")
                    continue

                if msg.v != PROTOCOL_VERSION:
                    await self._safe_send_error(
                        ws,
                        "Protocol version mismatch.",
                        server_version=PROTOCOL_VERSION,
                        client_version=msg.v
                    )
                    await ws.close(code=1002)
                    return

                logger.debug("Message type: %s", msg.type)

                if not is_client_message(msg.type):
                    logger.debug("Invalid message type from client: %s", msg.type)
                    await self._safe_send_error(ws, "Invalid message type from client.")
                    continue

                if msg.type == MessageType.JOIN:
                    player = await self._handle_join(ws, msg)
                elif msg.type == MessageType.PING:
                    await self._safe_send_pong(ws)
                elif msg.type == MessageType.EXIT:
                    if player:
                        await self._handle_disconnect(player.id)
                    break
                else:
                    await self._safe_send_error(ws, "Unknown message type.")
        except Exception as e:
            logger.error(f"Unexpected error in handle_connection: {e}", exc_info=True)
        finally:
            if player:
                await self._handle_disconnect(player.id)

    async def _safe_send(self, ws: WebSocket, msg_type: MessageType, payload: dict) -> bool:
        """
        Safely send a message through WebSocket, catching disconnection errors.
        Returns True if successful, False if connection is closed.
        """
        try:
            await ws.send_text(protocol.encode(msg_type, payload))
            return True
        except (WebSocketDisconnect, RuntimeError, Exception) as e:
            logger.debug(f"Failed to send message (connection likely closed): {e}")
            return False

    async def _safe_send_error(
        self,
        ws: WebSocket,
        message: str,
        server_version: int | None = None,
        client_version: int | None = None
    ) -> bool:
        payload = ErrorPayload(
            message=message,
            server_version=server_version,
            client_version=client_version
        )
        return await self._safe_send(ws, MessageType.ERROR, payload.model_dump())

    async def _safe_send_pong(self, ws: WebSocket) -> bool:
        return await self._safe_send(ws, MessageType.PONG, {})

    async def _handle_join(self, ws: WebSocket, msg: protocol.Message) -> Player:
        try:
            join_payload = protocol.parse_payload(msg, JoinPayload)
        except ValidationError as e:
            logger.warning("Invalid JOIN payload: %s", e)
            await self._safe_send_error(ws, "Invalid JOIN payload.")
            return None

        player = Player(id=str(uuid.uuid4()), name=join_payload.name, ws=ws)
        logger.debug("Joined player: %s", join_payload.name)

        # Send JOINED confirmation
        joined_payload = JoinedPayload(id=player.id, name=player.name)
        await self._safe_send(ws, MessageType.JOINED, joined_payload.model_dump())

        # Matchmaking logic
        if self.waiting_player is None:
            self.waiting_player = player
            queued_payload = QueuedPayload(message="Waiting for an opponent...")
            await self._safe_send(ws, MessageType.QUEUED, queued_payload.model_dump())
            return player

        # Create room with two players
        room_id = str(uuid.uuid4())
        room = Room(id=room_id, p1=self.waiting_player, p2=player)
        self.rooms[room_id] = room
        self.waiting_player = None

        # Notify both players
        match_found_p1 = MatchFoundPayload(
            room_id=room.id,
            you=PlayerInfo(id=room.p1.id, name=room.p1.name),
            opponent=PlayerInfo(id=room.p2.id, name=room.p2.name)
        )
        await self._safe_send(room.p1.ws, MessageType.MATCH_FOUND, match_found_p1.model_dump())

        match_found_p2 = MatchFoundPayload(
            room_id=room.id,
            you=PlayerInfo(id=room.p2.id, name=room.p2.name),
            opponent=PlayerInfo(id=room.p1.id, name=room.p1.name)
        )
        await self._safe_send(room.p2.ws, MessageType.MATCH_FOUND, match_found_p2.model_dump())

        return player

    async def _handle_disconnect(self, player_id: str) -> None:
        logger.debug("Disconnected from player: %s", player_id)

        # Remove from waiting queue if present
        if self.waiting_player and self.waiting_player.id == player_id:
            self.waiting_player = None
            logger.debug("Removed player from waiting queue")
            return

        # Check if player is in an active room
        room_to_remove = None
        opponent = None

        # Create a list copy to avoid modification during iteration
        for room_id, room in list(self.rooms.items()):
            if room.p1.id == player_id:
                room_to_remove = room_id
                opponent = room.p2
                break
            elif room.p2.id == player_id:
                room_to_remove = room_id
                opponent = room.p1
                break

        if room_to_remove:
            # Remove room first to avoid race conditions
            self.rooms.pop(room_to_remove, None)
            logger.debug(f"Removed room {room_to_remove} due to player disconnect")

            # Notify opponent about disconnect
            if opponent:
                await self._safe_send_error(
                    opponent.ws,
                    "Your opponent has disconnected."
                )
                try:
                    await opponent.ws.close(code=1000)
                except Exception as e:
                    logger.debug(f"Failed to close opponent WebSocket: {e}")
