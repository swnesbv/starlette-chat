from __future__ import annotations

from datetime import datetime
import secrets
import string

import bcrypt
from sqlalchemy import select

from collocutor.models import PersonCollocutor
from participant.models import PersonParticipant
from channel.models import GroupChat, MessageGroup, OneOneChat
from channel.opt_slc import group_fernet
from account.models import User
from auth_privileged.models import Privileged
from db_config.storage_config import Base, engine, async_session


def get_random_string():
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(32))


async def on_app_startup() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        exists = await session.execute(select(User.id).limit(1))
        if exists.first() is not None:
            return

        password_hash = bcrypt.hashpw(b"password", bcrypt.gensalt()).decode("utf-8")
        now = datetime.now()

        one = User(
            name="one",
            email="one@example.com",
            password=password_hash,
            is_admin=True,
            is_active=True,
            privileged=True,
            email_verified=True,
            created_at=now,
        )
        two = User(
            name="two",
            email="two@example.com",
            password=password_hash,
            is_active=True,
            privileged=True,
            email_verified=True,
            created_at=now,
        )
        three = User(
            name="three",
            email="three@example.com",
            password=password_hash,
            is_active=True,
            email_verified=True,
            created_at=now,
        )
        four = User(
            name="four",
            email="four@example.com",
            password=password_hash,
            is_active=True,
            email_verified=True,
            created_at=now,
        )
        session.add_all([one, two, three, four])
        await session.flush()

        prv = Privileged(prv_key=get_random_string(), prv_in=one.id)
        group = GroupChat(
            title="chat group (one)",
            description="description group (one) owner: one@example.com",
            owner=one.id,
            created_at=now,
        )
        session.add_all([prv, group])
        await session.flush()

        f = group_fernet(group.id)
        session.add_all(
            [
                MessageGroup(
                    message=f.encrypt(b"message").decode("utf-8"),
                    owner=one.id,
                    id_group=group.id,
                    created_at=now,
                ),
                PersonParticipant(
                    explanatory_note="gr-1 admin - note",
                    permission=True,
                    owner=one.id,
                    community=group.id,
                    created_at=now,
                ),
                PersonParticipant(
                    explanatory_note="gr-1 three - note",
                    permission=False,
                    owner=three.id,
                    community=group.id,
                    created_at=now,
                ),
            ]
        )

        c12 = PersonCollocutor(
            ref_num="1-2",
            explanatory_note="note..1+2",
            permission=True,
            owner=one.id,
            community=two.id,
            created_at=now,
        )
        c23 = PersonCollocutor(
            explanatory_note="note..2+3",
            permission=False,
            owner=two.id,
            community=three.id,
            created_at=now,
        )
        c43 = PersonCollocutor(
            explanatory_note="note..4+3",
            permission=False,
            owner=four.id,
            community=three.id,
            created_at=now,
        )
        session.add_all([c12, c23, c43])
        await session.flush()

        session.add(
            OneOneChat(
                message="OneOneChat message",
                owner=one.id,
                one_one=c12.id,
                created_at=now,
            )
        )
        await session.commit()


async def on_app_shutdown() -> None:
    await engine.dispose()
