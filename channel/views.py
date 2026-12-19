from datetime import datetime
from collections import defaultdict

from starlette.endpoints import WebSocketEndpoint

from channel_box import Channel, ChannelBox
from db_config.storage_config import async_session
from auth_privileged.opt_slc import get_privileged_user

from .models import MessageGroup, OneChat, OneOneChat
from .img import update_file
from .opt_slc import (
    prv_true,
    user_true,
    prv_admin_true,
    user_admin_true,
    prv_owner,
    user_owner,
    prv_community,
    user_community,
    group_ref_num,
    group_fernet,
)

MAX_TEXT = 200


async def actor_id(websocket, session):
    prv_auth = websocket.scope.get("prv")
    if prv_auth is not None and prv_auth.is_authenticated:
        prv = await get_privileged_user(websocket, session)
        if prv:
            return prv.id
    user = websocket.scope.get("user")
    if user is not None and user.is_authenticated:
        return getattr(user, "user_id", None)
    return None


def _clean_payload(data):
    # Starlette >= 1.7: пустой кадр -> None; не-объектный JSON тоже возможен
    if not isinstance(data, dict):
        return None, None
    message = data.get("message")
    file = data.get("file")
    if message is not None and not isinstance(message, str):
        return None, None
    if file is not None and not isinstance(file, str):
        return None, None
    if isinstance(message, str):
        message = message.strip()[:MAX_TEXT]
    if not (message or file):
        return None, None
    return message, file


class ChannelGroup(WebSocketEndpoint):
    is_who = defaultdict(set)
    encoding = "json"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.channel = None
        self.group_name = None

    async def on_connect(self, websocket):
        self.group_name = websocket.path_params["id"]

        if not (
            websocket["user"].is_authenticated or websocket["prv"].is_authenticated
        ):
            await websocket.close(code=1008)
            return

        self.channel = Channel(websocket, expires=60 * 60, encoding="json")
        await ChannelBox.channel_add(self.group_name, self.channel)
        await websocket.accept()

        if websocket["user"].is_authenticated:
            self.is_who[self.group_name].add(str(websocket.user.email))
        if websocket["prv"].is_authenticated:
            async with async_session() as session:
                prv = await get_privileged_user(websocket, session)
                if prv:
                    self.is_who[self.group_name].add(str(prv.email))

        groups = await ChannelBox.groups()
        payload = {
            "message": len(groups.get(self.group_name, {})),
            "owner": list(self.is_who.get(self.group_name, set())),
            "created_at": datetime.now().strftime("%H:%M:%S"),
        }
        await ChannelBox.group_send(self.group_name, payload, history=False)

    async def on_disconnect(self, websocket, close_code):
        await ChannelBox.channel_remove(self.group_name, self.channel)
        if websocket["user"].is_authenticated:
            self.is_who[self.group_name].discard(str(websocket.user.email))
        if websocket["prv"].is_authenticated:
            async with async_session() as session:
                prv = await get_privileged_user(websocket, session)
                if prv:
                    self.is_who[self.group_name].discard(str(prv.email))
        if not self.is_who[self.group_name]:
            self.is_who.pop(self.group_name, None)

    async def on_receive(self, websocket, data):
        message, file = _clean_payload(data)
        if not (message or file):
            return

        async with async_session() as session:
            owner_id = await actor_id(websocket, session)
            if owner_id is None:
                return
            if websocket["prv"].is_authenticated:
                allowed = await prv_true(
                    self, websocket, session
                ) or await prv_admin_true(self, websocket, session)
            else:
                allowed = await user_true(
                    self, websocket, session
                ) or await user_admin_true(self, websocket, session)
            if not allowed:
                return

            new = MessageGroup(
                owner=owner_id,
                id_group=int(self.group_name),
                created_at=datetime.now(),
            )
            if message:
                f = group_fernet(self.group_name)
                new.message = f.encrypt(message.encode("utf-8")).decode("utf-8")
                payload = {"owner": owner_id, "message": message}
            else:
                path = await update_file(self.group_name, file)
                if path is None:
                    return
                new.file = path
                payload = {"owner": owner_id, "file": file}
            session.add(new)
            await session.commit()

        # ИСПРАВЛЕНО: рассылка только после успешного commit
        await ChannelBox.group_send(self.group_name, payload, history=True)


class OneToOneChat(WebSocketEndpoint):
    is_who = defaultdict(set)
    encoding = "json"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.channel = None
        self.group_name = None

    async def on_connect(self, websocket):
        self.group_name = websocket.path_params["ref_num"]
        if not (
            websocket["user"].is_authenticated or websocket["prv"].is_authenticated
        ):
            await websocket.close(code=1008)
            return

        self.channel = Channel(websocket, expires=60 * 60, encoding="json")
        await ChannelBox.channel_add(self.group_name, self.channel)
        await websocket.accept()

        if websocket["user"].is_authenticated:
            self.is_who[self.group_name].add(str(websocket.user.email))
        if websocket["prv"].is_authenticated:
            self.is_who[self.group_name].add(str(websocket["prv"].prv_key))

        groups = await ChannelBox.groups()
        payload = {
            "message": len(groups.get(self.group_name, {})),
            "owner": list(self.is_who.get(self.group_name, set())),
            "created_at": datetime.now().strftime("%H:%M:%S"),
        }
        await ChannelBox.group_send(self.group_name, payload, history=False)

    async def on_disconnect(self, websocket, close_code):
        await ChannelBox.channel_remove(self.group_name, self.channel)
        if websocket["user"].is_authenticated:
            self.is_who[self.group_name].discard(str(websocket.user.email))
        if websocket["prv"].is_authenticated:
            self.is_who[self.group_name].discard(str(websocket["prv"].prv_key))
        if not self.is_who[self.group_name]:
            self.is_who.pop(self.group_name, None)

    async def on_receive(self, websocket, data):
        message, file = _clean_payload(data)
        if not (message or file):
            return

        async with async_session() as session:
            owner_id = await actor_id(websocket, session)
            one_one = await group_ref_num(self, session)
            if owner_id is None or one_one is None:
                return
            if websocket["prv"].is_authenticated:
                allowed = await prv_owner(
                    self, websocket, session
                ) or await prv_community(self, websocket, session)
            else:
                allowed = await user_owner(
                    self, websocket, session
                ) or await user_community(self, websocket, session)
            if not allowed:
                return

            new = OneOneChat(
                owner=owner_id,
                one_one=one_one.id,
                created_at=datetime.now(),
            )
            if message:
                new.message = message
                payload = {"owner": owner_id, "message": message}
            else:
                path = await update_file(self.group_name, file)
                if path is None:
                    return
                new.file = path
                payload = {"owner": owner_id, "file": file}
            session.add(new)
            await session.commit()

        await ChannelBox.group_send(self.group_name, payload, history=True)


class ChannelTwo(WebSocketEndpoint):
    is_who = defaultdict(set)
    encoding = "json"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.channel = None
        self.group_name = None

    async def on_connect(self, websocket):
        self.group_name = "all chat"
        if not (
            websocket["user"].is_authenticated or websocket["prv"].is_authenticated
        ):
            await websocket.close(code=1008)
            return

        self.channel = Channel(websocket, expires=60 * 60, encoding="json")
        await ChannelBox.channel_add(self.group_name, self.channel)
        await websocket.accept()

        if websocket["user"].is_authenticated:
            self.is_who[self.group_name].add(str(websocket.user.email))
        if websocket["prv"].is_authenticated:
            self.is_who[self.group_name].add(str(websocket["prv"].prv_key))

        groups = await ChannelBox.groups()
        payload = {
            "message": len(groups.get(self.group_name, {})),
            "owner": list(self.is_who.get(self.group_name, set())),
            "created_at": datetime.now().strftime("%H:%M:%S"),
        }
        await ChannelBox.group_send(self.group_name, payload, history=False)

    async def on_disconnect(self, websocket, close_code):
        await ChannelBox.channel_remove(self.group_name, self.channel)
        if websocket["user"].is_authenticated:
            self.is_who[self.group_name].discard(str(websocket.user.email))
        if websocket["prv"].is_authenticated:
            self.is_who[self.group_name].discard(str(websocket["prv"].prv_key))
        if not self.is_who[self.group_name]:
            self.is_who.pop(self.group_name, None)

    async def on_receive(self, websocket, data):
        message, file = _clean_payload(data)
        if not (message or file):
            return

        async with async_session() as session:
            owner_id = await actor_id(websocket, session)
            if owner_id is None:
                return

            new = OneChat(owner=owner_id, created_at=datetime.now())
            if message:
                new.message = message
                payload = {"owner": owner_id, "message": message}
            else:
                path = await update_file(self.group_name, file)
                if path is None:
                    return
                new.file = path
                payload = {"owner": owner_id, "file": file}
            session.add(new)
            await session.commit()

        await ChannelBox.group_send(self.group_name, payload, history=True)