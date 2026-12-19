from __future__ import annotations

import datetime
import logging
import os
import time
import uuid
from enum import Enum
from typing import Any

from starlette.websockets import WebSocket


class ChannelAddStatus(Enum):
    ADDED = 1
    EXIST = 2


class ChannelRemoveStatus(Enum):
    CHANNEL_REMOVED = 1
    GROUP_REMOVED = 2
    DOES_NOT_EXIST = 3


class GroupSendStatus(Enum):
    GROUP_SEND = 1
    NO_SUCH_GROUP = 2


class Channel:
    def __init__(self, websocket: WebSocket, expires: int, encoding: str) -> None:
        assert isinstance(websocket, WebSocket)
        assert isinstance(expires, int)
        assert encoding in (
            "json",
            "text",
            "bytes",
        ), "Must be in ['json', 'text', 'bytes']"
        self.websocket = websocket
        self.expires = expires
        self.encoding = encoding
        self.uuid = uuid.uuid4()
        self.created = time.time()

    async def send(self, payload: Any) -> None:
        try:
            if self.encoding == "json":
                await self.websocket.send_json(payload)
            elif self.encoding == "text":
                await self.websocket.send_text(payload)
            elif self.encoding == "bytes":
                await self.websocket.send_bytes(payload)
            else:
                await self.websocket.send(payload)
        except RuntimeError as error:  # WebSocketDisconnected — подкласс RuntimeError
            logging.debug(error)
        self.created = time.time()

    async def _is_expired(self) -> bool:
        return self.expires + int(self.created) < time.time()

    def __repr__(self) -> str:
        return (
            f"Channel uuid={self.uuid} expires={self.expires} encoding={self.encoding}"
        )


class ChannelBox:
    _GROUPS: dict = {}
    _GROUPS_HISTORY: dict = {}
    _HISTORY_SIZE: int = int(os.getenv("CHANNEL_BOX_HISTORY_SIZE", "1000"))

    @classmethod
    async def channel_add(cls, group_name: str, channel: Channel) -> Enum:
        if group_name not in cls._GROUPS:
            cls._GROUPS[group_name] = {}
            status = ChannelAddStatus.ADDED
        else:
            status = ChannelAddStatus.EXIST
        cls._GROUPS[group_name][channel] = 1
        return status

    @classmethod
    async def channel_remove(cls, group_name: str, channel: Channel) -> Enum:
        status = ChannelRemoveStatus.DOES_NOT_EXIST
        if channel in cls._GROUPS.get(group_name, {}):
            del cls._GROUPS[group_name][channel]
            status = ChannelRemoveStatus.CHANNEL_REMOVED
        if group_name in cls._GROUPS and not cls._GROUPS[group_name]:
            del cls._GROUPS[group_name]
            status = ChannelRemoveStatus.GROUP_REMOVED
        await cls._clean_expired()
        return status

    @classmethod
    async def groups(cls) -> dict:
        return cls._GROUPS

    @classmethod
    async def groups_flush(cls) -> bool:
        cls._GROUPS = {}
        return True

    @classmethod
    async def group_send(
        cls,
        group_name: str = "",
        payload: dict | None = None,
        history: bool = False,
        **kwargs,
    ) -> Enum:
        payload = payload if payload is not None else {}
        if history:
            entries = cls._GROUPS_HISTORY.setdefault(group_name, [])
            entries.append(
                {
                    "payload": payload,
                    "uuid": uuid.uuid4(),
                    "datetime": datetime.datetime.now(),
                }
            )
            overflow = len(entries) - cls._HISTORY_SIZE
            if overflow > 0:
                del entries[:overflow]

        status = GroupSendStatus.NO_SUCH_GROUP
        for channel in list(cls._GROUPS.get(group_name, {})):
            await channel.send(payload)
            status = GroupSendStatus.GROUP_SEND
        return status

    @classmethod
    async def history(cls, group_name: str = "") -> dict:
        return (
            cls._GROUPS_HISTORY.get(group_name, {})
            if group_name
            else cls._GROUPS_HISTORY
        )

    @classmethod
    async def history_flush(cls) -> bool:
        cls._GROUPS_HISTORY = {}
        return True

    @classmethod
    async def _clean_expired(cls) -> None:
        for group_name in list(cls._GROUPS):
            for channel in list(cls._GROUPS.get(group_name, {})):
                if await channel._is_expired():
                    cls._GROUPS.get(group_name, {}).pop(channel, None)
            if group_name in cls._GROUPS and not cls._GROUPS[group_name]:
                del cls._GROUPS[group_name]
