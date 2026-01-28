from __future__ import annotations

import json
from typing import Any, Dict, Optional, Type, TypeVar

from pydantic import ValidationError

from src.battlesimcommon.messages import (
    Message,
    Payload,
    JoinPayload,
    JoinedPayload,
    QueuedPayload,
    MatchFoundPayload,
    ErrorPayload,
    EmptyPayload,
)
from src.battlesimcommon.type_defs import MessageType
from src.battlesimcommon.version import PROTOCOL_VERSION

T = TypeVar('T', bound=Payload)

# Mapping from MessageType to expected Payload class
PAYLOAD_TYPES: Dict[MessageType, Type[Payload]] = {
    MessageType.JOIN: JoinPayload,
    MessageType.JOINED: JoinedPayload,
    MessageType.QUEUED: QueuedPayload,
    MessageType.MATCH_FOUND: MatchFoundPayload,
    MessageType.ERROR: ErrorPayload,
    MessageType.PING: EmptyPayload,
    MessageType.PONG: EmptyPayload,
    MessageType.EXIT: EmptyPayload,
    MessageType.UNKNOWN: EmptyPayload,
}


def encode(msg_type: MessageType, payload: Optional[Dict[str, Any]] = None) -> str:
    """
    Legacy encode function for backward compatibility.
    Consider using Message.model_dump_json() directly instead.
    """
    message = Message(
        v=PROTOCOL_VERSION,
        type=msg_type,
        payload=payload or {}
    )
    return message.model_dump_json()


def encode_message(message: Message) -> str:
    """Encode a Message object to JSON string."""
    return message.model_dump_json()


def decode(raw: str) -> Dict[str, Any]:
    """
    Legacy decode function returning raw dict.
    Consider using decode_message() for type-safe parsing.
    """
    return json.loads(raw)


def decode_message(raw: str) -> Message:
    """
    Decode a JSON string into a Message object with validation.
    Raises ValidationError if the message structure is invalid.
    """
    return Message.model_validate_json(raw)


def parse_payload(message: Message, payload_class: Type[T]) -> T:
    """
    Parse and validate the payload of a message into a specific Pydantic model.

    Args:
        message: The decoded Message
        payload_class: The expected Pydantic model class for the payload

    Returns:
        Validated payload instance

    Raises:
        ValidationError: If payload doesn't match the expected schema
    """
    return payload_class.model_validate(message.payload)


def parse_typed_payload(message: Message) -> Payload:
    """
    Automatically parse the payload based on the message type.

    Returns:
        The appropriate Payload subclass instance

    Raises:
        ValidationError: If payload doesn't match the expected schema
        KeyError: If message type is not recognized
    """
    payload_class = PAYLOAD_TYPES.get(message.type)
    if payload_class is None:
        raise KeyError(f"Unknown message type: {message.type}")

    return parse_payload(message, payload_class)
