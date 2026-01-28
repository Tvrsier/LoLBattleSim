from __future__ import annotations

from typing import Any, Dict, Union

from pydantic import BaseModel, Field

from src.battlesimcommon.type_defs import MessageType
from src.battlesimcommon.version import PROTOCOL_VERSION


# ===== Payload Models =====

class PlayerInfo(BaseModel):
    """Information about a player."""
    id: str
    name: str


class JoinPayload(BaseModel):
    """Client sends this to join the matchmaking queue."""
    name: str = Field(default="player", min_length=1, max_length=50)


class JoinedPayload(BaseModel):
    """Server confirms client has joined."""
    id: str
    name: str


class QueuedPayload(BaseModel):
    """Server notifies client they're in the queue."""
    message: str


class MatchFoundPayload(BaseModel):
    """Server notifies both players a match has been created."""
    room_id: str
    you: PlayerInfo
    opponent: PlayerInfo


class ErrorPayload(BaseModel):
    """Server sends error information."""
    message: str
    server_version: int | None = None
    client_version: int | None = None


class EmptyPayload(BaseModel):
    """For messages with no payload (PING, PONG, EXIT)."""
    pass


# ===== Union of all payloads =====

Payload = Union[
    JoinPayload,
    JoinedPayload,
    QueuedPayload,
    MatchFoundPayload,
    ErrorPayload,
    EmptyPayload,
]


# ===== Message Envelope =====

class Message(BaseModel):
    """Base message structure for WebSocket communication."""
    v: int = Field(default=PROTOCOL_VERSION)
    type: MessageType
    payload: Dict[str, Any] = Field(default_factory=dict)

    def model_dump_json(self, **kwargs) -> str:
        """Override to ensure consistent serialization."""
        return super().model_dump_json(by_alias=True, exclude_none=False, **kwargs)


# ===== Typed Message Constructors =====

def create_join_message(payload: JoinPayload) -> Message:
    return Message(type=MessageType.JOIN, payload=payload.model_dump())


def create_joined_message(payload: JoinedPayload) -> Message:
    return Message(type=MessageType.JOINED, payload=payload.model_dump())


def create_queued_message(payload: QueuedPayload) -> Message:
    return Message(type=MessageType.QUEUED, payload=payload.model_dump())


def create_match_found_message(payload: MatchFoundPayload) -> Message:
    return Message(type=MessageType.MATCH_FOUND, payload=payload.model_dump())


def create_error_message(payload: ErrorPayload) -> Message:
    return Message(type=MessageType.ERROR, payload=payload.model_dump())


def create_ping_message() -> Message:
    return Message(type=MessageType.PING, payload={})


def create_pong_message() -> Message:
    return Message(type=MessageType.PONG, payload={})


def create_exit_message() -> Message:
    return Message(type=MessageType.EXIT, payload={})
