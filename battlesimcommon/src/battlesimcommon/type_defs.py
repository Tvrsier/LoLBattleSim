from dataclasses import dataclass
from enum import StrEnum
from typing import TypeGuard

from starlette.websockets import WebSocket


class MessageType(StrEnum):
    JOIN = "JOIN"
    JOINED = "JOINED"
    QUEUED = "QUEUED"
    MATCH_FOUND = "MATCH_FOUND"
    PING = "PING"
    PONG = "PONG"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"
    EXIT = "EXIT"


_CLIENT_MESSAGE_TYPES: frozenset[MessageType] = frozenset({
    MessageType.JOIN,
    MessageType.PING,
})


_SERVER_MESSAGE_TYPES: frozenset[MessageType] = frozenset({
    MessageType.JOINED,
    MessageType.QUEUED,
    MessageType.MATCH_FOUND,
    MessageType.PONG,
    MessageType.ERROR,
    MessageType.UNKNOWN,
    MessageType.EXIT,
})


def is_client_message(message_type: MessageType) -> TypeGuard[MessageType]:
    return message_type in _CLIENT_MESSAGE_TYPES


def is_server_message(message_type: MessageType) -> TypeGuard[MessageType]:
    return message_type in _SERVER_MESSAGE_TYPES


@dataclass
class Player:
    id: str
    name: str
    ws: WebSocket


@dataclass
class Room:
    id: str
    p1: Player
    p2: Player

