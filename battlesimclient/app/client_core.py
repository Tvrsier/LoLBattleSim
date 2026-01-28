from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional, Dict
from prompt_toolkit import PromptSession

import websockets
from battlesimcommon import protocol
from battlesimcommon.messages import (
    Message,
    JoinPayload,
    JoinedPayload,
    QueuedPayload,
    MatchFoundPayload,
    ErrorPayload,
)
from battlesimcommon.type_defs import MessageType
from pydantic import ValidationError
from websockets.legacy.client import WebSocketClientProtocol
from app.utils.input_backend import AsyncInput

Handler = Callable[[Message], Awaitable[None]]
logger = logging.getLogger("battlesim.client")


class LoLClient:
    def __init__(self, uri: str, name: str):
        self.uri = uri
        self.name = name
        self.ws: Optional[WebSocketClientProtocol] = None
        self.session = AsyncInput()
        self.stop_event = asyncio.Event()
        self.match_ready = asyncio.Event()

        self.player_id: Optional[str] = None
        self.room_id: Optional[str] = None

        self.handlers: Dict[MessageType, Handler] = {
            MessageType.JOINED: self.on_joined,
            MessageType.QUEUED: self.on_queued,
            MessageType.MATCH_FOUND: self.on_match_found,
            MessageType.PONG: self.on_pong,
            MessageType.ERROR: self.on_error,
            MessageType.UNKNOWN: self.on_unknown,
        }

    async def connect(self):
        self.ws = await websockets.connect(self.uri)
        logger.info(f"Connected to {self.uri}")

    async def send(self, msg_type: MessageType, payload: dict | None = None):
        assert self.ws is not None
        await self.ws.send(protocol.encode(msg_type, payload))

    async def run(self):
        assert self.ws is not None

        # Send JOIN message
        join_payload = JoinPayload(name=self.name)
        await self.send(MessageType.JOIN, join_payload.model_dump())
        logger.debug(f">> Sent JOIN with name {self.name}")

        recv_task = asyncio.create_task(self._recv_loop(), name="ws-recv")
        cli_task = asyncio.create_task(self._cli_loop(), name="cli")

        done, pending = await asyncio.wait(
            {recv_task, cli_task},
            return_when=asyncio.FIRST_COMPLETED
        )

        self.stop_event.set()
        for t in pending:
            t.cancel()

        await self.close_connection()

    async def _recv_loop(self):
        assert self.ws is not None
        try:
            while not self.stop_event.is_set():
                raw = await self.ws.recv()
                try:
                    msg = protocol.decode_message(raw)
                except ValidationError as e:
                    logger.error(f"Invalid message received: {e}")
                    continue

                handler = self.handlers.get(msg.type, self.on_unknown)
                logger.debug(f"<< Received {msg.type} message")
                await handler(msg)
        except websockets.exceptions.ConnectionClosed as e:
            logger.warning(f">> WS Closed: code={getattr(e, 'code', None)}, reason={getattr(e, 'reason', None)}")
            self.stop_event.set()

    async def _cli_loop(self):
        if self.session is None:
            self.session = PromptSession()
        while not self.stop_event.is_set() and not self.match_ready.is_set():
            cmd = (await self.session.prompt("queue>> ")).strip().lower()
            if cmd in ("q", "quit", "exit"):
                self.stop_event.set()
                return
            if cmd == "ping":
                await self.send(MessageType.PING, {})
            else:
                logger.info(">> You are in queue. Commands: ping, quit")

        while not self.stop_event.is_set():
            cmd = (await self.session.prompt("match>> ")).strip().lower()
            if cmd in ("q", "quit", "exit"):
                await self.send(MessageType.EXIT, {})
                self.stop_event.set()
                return

            elif cmd == "ping":
                await self.send(MessageType.PING, {})
                continue

            elif cmd == "status":
                logger.info(f">> player_id={self.player_id}, room_id={self.room_id}")
                continue

            else:
                logger.info(">> Unknown command. Commands: ping, quit, status")

    async def close_connection(self):
        if self.ws is not None:
            await self.ws.close()
            logger.info("Connection closed")

    async def on_joined(self, msg: Message):
        try:
            payload = protocol.parse_payload(msg, JoinedPayload)
            self.player_id = payload.id
            logger.info(f"<< Joined as {payload.name} (ID: {payload.id})")
        except ValidationError as e:
            logger.error(f"Invalid JOINED payload: {e}")

    async def on_queued(self, msg: Message):
        try:
            payload = protocol.parse_payload(msg, QueuedPayload)
            logger.info(f"<< {payload.message}")
        except ValidationError as e:
            logger.error(f"Invalid QUEUED payload: {e}")

    async def on_match_found(self, msg: Message):
        try:
            payload = protocol.parse_payload(msg, MatchFoundPayload)
            self.room_id = payload.room_id
            logger.info(f"<< Match found! Room: {payload.room_id}")
            logger.info(f"   You: {payload.you.name} (ID: {payload.you.id})")
            logger.info(f"   Opponent: {payload.opponent.name} (ID: {payload.opponent.id})")
            self.match_ready.set()
        except ValidationError as e:
            logger.error(f"Invalid MATCH_FOUND payload: {e}")

    async def on_pong(self, msg: Message):
        logger.info("<< PONG received", extra={"ping": msg.payload})

    async def on_error(self, msg: Message):
        try:
            payload = protocol.parse_payload(msg, ErrorPayload)
            logger.error(f"<< Server error: {payload.message}")
            if payload.server_version and payload.client_version:
                logger.error(
                    f"   Version mismatch - Server: {payload.server_version}, Client: {payload.client_version}")
        except ValidationError as e:
            logger.error(f"Invalid ERROR payload: {e}")

    async def on_unknown(self, msg: Message):
        logger.warning(f"<< Unknown message type: {msg.type}")
