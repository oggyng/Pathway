"""SQLite persistence layer via SQLModel.

Tables
------
ProfileRow   – one row per user (stores JSON blobs for skills / milestones / jobs)
ChatRow      – append-only chat history per profile
"""
from __future__ import annotations
import json
from typing import Optional

from sqlmodel import Field, Session, SQLModel, create_engine, select

from app.data import WONG
from app.models import ChatMessage, Job, Milestone, Profile, Skill

import os
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./pathway.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


# ── ORM models ────────────────────────────────────────────────────────────────

class ProfileRow(SQLModel, table=True):
    __tablename__ = "profiles"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    age: int
    current_role: str
    target_role: str
    readiness: int
    skills_json: str = Field(default="[]")
    milestones_json: str = Field(default="[]")
    jobs_json: str = Field(default="[]")


class ChatRow(SQLModel, table=True):
    __tablename__ = "chats"

    id: Optional[int] = Field(default=None, primary_key=True)
    profile_id: int = Field(foreign_key="profiles.id", index=True)
    role: str
    content: str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _row_to_profile(row: ProfileRow) -> Profile:
    return Profile(
        id=row.id,
        name=row.name,
        age=row.age,
        current_role=row.current_role,
        target_role=row.target_role,
        readiness=row.readiness,
        skills=[Skill(**s) for s in json.loads(row.skills_json)],
        milestones=[Milestone(**m) for m in json.loads(row.milestones_json)],
        jobs=[Job(**j) for j in json.loads(row.jobs_json)],
    )


def get_profile(profile_id: int = 1) -> Profile | None:
    with Session(engine) as session:
        row = session.get(ProfileRow, profile_id)
        return _row_to_profile(row) if row else None


def get_roadmap(profile_id: int = 1) -> list[Milestone]:
    profile = get_profile(profile_id)
    return profile.milestones if profile else []


def save_roadmap(milestones: list[Milestone], profile_id: int = 1) -> None:
    with Session(engine) as session:
        row = session.get(ProfileRow, profile_id)
        if row:
            row.milestones_json = json.dumps([m.model_dump() for m in milestones])
            session.add(row)
            session.commit()


def append_chat(message: ChatMessage, profile_id: int = 1) -> None:
    with Session(engine) as session:
        session.add(ChatRow(profile_id=profile_id, role=message.role, content=message.content))
        session.commit()


def get_chat_history(profile_id: int = 1) -> list[ChatMessage]:
    with Session(engine) as session:
        rows = session.exec(select(ChatRow).where(ChatRow.profile_id == profile_id)).all()
        return [ChatMessage(role=r.role, content=r.content) for r in rows]


# ── Startup ───────────────────────────────────────────────────────────────────

def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        existing = session.get(ProfileRow, WONG.id)
        if not existing:
            session.add(ProfileRow(
                id=WONG.id,
                name=WONG.name,
                age=WONG.age,
                current_role=WONG.current_role,
                target_role=WONG.target_role,
                readiness=WONG.readiness,
                skills_json=json.dumps([s.model_dump() for s in WONG.skills]),
                milestones_json=json.dumps([m.model_dump() for m in WONG.milestones]),
                jobs_json=json.dumps([j.model_dump() for j in WONG.jobs]),
            ))
            session.commit()
