"""SQLAlchemy ORM 模型"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Integer, Date, DateTime,
    ForeignKey, CheckConstraint, Index, text
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def _uuid():
    return uuid.uuid4()


def _now():
    return datetime.now(timezone.utc)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    title = Column(String(255), nullable=False, default="新会话")
    status = Column(String(50), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    # 关系
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan",
                           order_by="Message.created_at")
    trip_setting = relationship("TripSetting", back_populates="conversation", uselist=False,
                               cascade="all, delete-orphan")
    trip_plans = relationship("TripPlan", back_populates="conversation", cascade="all, delete-orphan",
                             order_by="TripPlan.version.desc()")

    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="ck_conversation_status"),
        Index("idx_conversations_updated_at", text("updated_at DESC")),
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "title": self.title,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Message(Base):
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"),
                            nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    metadata_ = Column("metadata", JSONB, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    conversation = relationship("Conversation", back_populates="messages")

    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant', 'system')", name="ck_message_role"),
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "conversation_id": str(self.conversation_id),
            "role": self.role,
            "content": self.content,
            "metadata": self.metadata_ or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class TripSetting(Base):
    __tablename__ = "trip_settings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"),
                            nullable=False, unique=True, index=True)
    destination = Column(String(255), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    transportation = Column(String(100), nullable=False, default="公共交通")
    accommodation = Column(String(100), nullable=False, default="经济型酒店")
    preferences = Column(JSONB, default=list)
    extra_notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    conversation = relationship("Conversation", back_populates="trip_setting")

    def to_dict(self):
        return {
            "id": str(self.id),
            "conversation_id": str(self.conversation_id),
            "destination": self.destination,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "transportation": self.transportation,
            "accommodation": self.accommodation,
            "preferences": self.preferences or [],
            "extra_notes": self.extra_notes or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class TripPlan(Base):
    __tablename__ = "trip_plans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"),
                            nullable=False, index=True)
    plan_json = Column(JSONB, nullable=False, default=dict)
    status = Column(String(50), nullable=False, default="draft")
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    conversation = relationship("Conversation", back_populates="trip_plans")

    __table_args__ = (
        CheckConstraint("status IN ('draft', 'final', 'archived')", name="ck_plan_status"),
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "conversation_id": str(self.conversation_id),
            "plan_json": self.plan_json,
            "status": self.status,
            "version": self.version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# KnowledgeBase 已迁移至 Chroma 向量数据库
# 不再使用 PostgreSQL 的 ORM 模型
