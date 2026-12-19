import os

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import or_, select

from participant.models import PersonParticipant
from collocutor.models import PersonCollocutor
from channel.models import GroupChat
from auth_privileged.opt_slc import get_privileged_user

from .models import OneOneChat


def group_fernet(group_id) -> Fernet:
    save_path = f"./static/group/{int(group_id)}/"
    os.makedirs(save_path, exist_ok=True)
    key_path = os.path.join(save_path, "key.txt")
    if not os.path.exists(key_path):
        with open(key_path, "wb") as fh:
            fh.write(Fernet.generate_key())
    with open(key_path, "rb") as fh:
        return Fernet(fh.read().strip())


def decrypt_message(f: Fernet, token: str | None) -> str:
    if not token:
        return ""
    try:
        return f.decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return "[сообщение недоступно]"


async def prv_true(self, websocket, session):
    prv = await get_privileged_user(websocket, session)
    if not prv:
        return None
    stmt = await session.execute(
        select(PersonParticipant).where(
            PersonParticipant.owner == prv.id,
            PersonParticipant.community == self.group_name,
            PersonParticipant.permission.is_(True),
        )
    )
    return stmt.scalars().first()


async def user_true(self, websocket, session):
    stmt = await session.execute(
        select(PersonParticipant).where(
            PersonParticipant.owner == websocket.user.user_id,
            PersonParticipant.community == self.group_name,
            PersonParticipant.permission.is_(True),
        )
    )
    return stmt.scalars().first()


async def prv_admin_true(self, websocket, session):
    prv = await get_privileged_user(websocket, session)
    if not prv:
        return None
    stmt = await session.execute(
        select(GroupChat).where(
            GroupChat.id == self.group_name, GroupChat.owner == prv.id
        )
    )
    return stmt.scalars().first()


async def user_admin_true(self, websocket, session):
    stmt = await session.execute(
        select(GroupChat).where(
            GroupChat.id == self.group_name,
            GroupChat.owner == websocket.user.user_id,
        )
    )
    return stmt.scalars().first()


async def in_obj_participant(session, obj, id):
    stmt = await session.execute(
        select(PersonParticipant).where(
            PersonParticipant.owner == obj,
            PersonParticipant.permission.is_(False),
            PersonParticipant.community == id,
        )
    )
    return stmt.scalars().first()


async def in_obj_accepted(session, obj, id):
    stmt = await session.execute(
        select(PersonParticipant).where(
            PersonParticipant.owner == obj,
            PersonParticipant.permission.is_(True),
            PersonParticipant.community == id,
        )
    )
    return stmt.scalars().first()


async def prv_owner(self, websocket, session):
    prv = await get_privileged_user(websocket, session)
    if not prv:
        return None
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.owner == prv.id,
            PersonCollocutor.ref_num == self.group_name,
        )
    )
    return stmt.scalars().first()


async def user_owner(self, websocket, session):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.owner == websocket.user.user_id,
            PersonCollocutor.ref_num == self.group_name,
        )
    )
    return stmt.scalars().first()


async def prv_community(self, websocket, session):
    prv = await get_privileged_user(websocket, session)
    if not prv:
        return None
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.community == prv.id,
            PersonCollocutor.ref_num == self.group_name,
        )
    )
    return stmt.scalars().first()


async def user_community(self, websocket, session):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.community == websocket.user.user_id,
            PersonCollocutor.ref_num == self.group_name,
        )
    )
    return stmt.scalars().first()


async def group_ref_num(self, session):
    stmt = await session.execute(
        select(PersonCollocutor).where(PersonCollocutor.ref_num == self.group_name)
    )
    return stmt.scalars().first()


async def one_one_group(session, ref_num):
    stmt = await session.execute(
        select(OneOneChat)
        .join(PersonCollocutor, OneOneChat.one_one == PersonCollocutor.id)
        .where(PersonCollocutor.ref_num == ref_num)
        .order_by(OneOneChat.id)
    )
    return stmt.scalars().all()


async def one_one_select(session, ref_num, obj):
    stmt = await session.execute(
        select(OneOneChat)
        .join(PersonCollocutor, OneOneChat.one_one == PersonCollocutor.id)
        .where(
            or_(PersonCollocutor.owner == obj, PersonCollocutor.community == obj),
            PersonCollocutor.ref_num == ref_num,
        )
    )
    return stmt.scalars().first()
