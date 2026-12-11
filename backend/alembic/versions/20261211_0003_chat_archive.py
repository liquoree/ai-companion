"""add dated conversations and link existing messages

Revision ID: 20261211_0003
Revises: 20261211_0002
Create Date: 2026-12-11
"""
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import sqlalchemy as sa
from alembic import op

revision = "20261211_0003"
down_revision = "20261211_0002"
branch_labels = None
depends_on = None


def _as_utc(value) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    if not inspector.has_table("conversations"):
        op.create_table(
            "conversations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("day", sa.String(length=10), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    conversation_indexes = {item["name"] for item in sa.inspect(connection).get_indexes("conversations")}
    if "ix_conversations_day" not in conversation_indexes:
        op.create_index("ix_conversations_day", "conversations", ["day"])
    if "ix_conversations_updated_at" not in conversation_indexes:
        op.create_index("ix_conversations_updated_at", "conversations", ["updated_at"])

    message_columns = {item["name"] for item in sa.inspect(connection).get_columns("messages")}
    message_foreign_keys = {item.get("name") for item in sa.inspect(connection).get_foreign_keys("messages")}
    if "conversation_id" not in message_columns or "fk_messages_conversation_id_conversations" not in message_foreign_keys:
        with op.batch_alter_table("messages") as batch:
            if "conversation_id" not in message_columns:
                batch.add_column(sa.Column("conversation_id", sa.Integer(), nullable=True))
            if "fk_messages_conversation_id_conversations" not in message_foreign_keys:
                batch.create_foreign_key(
                    "fk_messages_conversation_id_conversations", "conversations",
                    ["conversation_id"], ["id"], ondelete="CASCADE",
                )
    message_indexes = {item["name"] for item in sa.inspect(connection).get_indexes("messages")}
    if "ix_messages_conversation_id" not in message_indexes:
        op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])

    timezone_row = connection.execute(
        sa.text("SELECT value FROM app_state WHERE key = 'timezone'")
    ).first()
    timezone_name = timezone_row[0] if timezone_row else "Europe/Moscow"
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        zone = ZoneInfo("Europe/Moscow")

    rows = connection.execute(sa.text(
        "SELECT id, created_at FROM messages WHERE conversation_id IS NULL ORDER BY id"
    )).all()
    grouped = defaultdict(list)
    for message_id, created_value in rows:
        created_at = _as_utc(created_value) if created_value else datetime.now(timezone.utc)
        day = created_at.astimezone(zone).date().isoformat()
        grouped[day].append((message_id, created_at))

    conversations = sa.table(
        "conversations",
        sa.column("id", sa.Integer()),
        sa.column("day", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    messages = sa.table(
        "messages",
        sa.column("id", sa.Integer()),
        sa.column("conversation_id", sa.Integer()),
    )
    next_id = (connection.scalar(sa.text("SELECT COALESCE(MAX(id), 0) FROM conversations")) or 0) + 1
    for day, day_messages in sorted(grouped.items()):
        timestamps = [created_at for _, created_at in day_messages]
        conversation_id = connection.scalar(sa.select(conversations.c.id).where(conversations.c.day == day))
        if conversation_id is None:
            conversation_id = next_id
            next_id += 1
            connection.execute(sa.insert(conversations).values(
                id=conversation_id, day=day, created_at=min(timestamps), updated_at=max(timestamps),
            ))
        update_message = sa.update(messages).where(
            messages.c.id == sa.bindparam("target_message_id")
        ).values(conversation_id=conversation_id)
        connection.execute(update_message, [
            {"target_message_id": message_id} for message_id, _ in day_messages
        ])


def downgrade() -> None:
    with op.batch_alter_table("messages") as batch:
        indexes = {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("messages")}
        if "ix_messages_conversation_id" in indexes:
            batch.drop_index("ix_messages_conversation_id")
        foreign_keys = {item.get("name") for item in sa.inspect(op.get_bind()).get_foreign_keys("messages")}
        if "fk_messages_conversation_id_conversations" in foreign_keys:
            batch.drop_constraint("fk_messages_conversation_id_conversations", type_="foreignkey")
        if "conversation_id" in {item["name"] for item in sa.inspect(op.get_bind()).get_columns("messages")}:
            batch.drop_column("conversation_id")
    op.drop_index("ix_conversations_updated_at", table_name="conversations")
    op.drop_index("ix_conversations_day", table_name="conversations")
    op.drop_table("conversations")
