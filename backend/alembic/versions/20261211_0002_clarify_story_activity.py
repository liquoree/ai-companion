"""clarify the river trail story

Revision ID: 20261211_0002
Revises: 20261211_0001
Create Date: 2026-12-11
"""
from alembic import op

revision = "20261211_0002"
down_revision = "20261211_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE life_events SET title = 'Тихая тропа у ручья', detail = 'Сегодня Ийри показала мне тихую тропу у ручья. Мы послушали журчание воды и увидели пару синиц.' WHERE title = 'Карта у ручья'")
    op.execute("UPDATE characters SET activity = 'гуляет по тихой тропе у ручья' WHERE activity = 'карта у ручья'")
    op.execute("UPDATE characters SET activity = 'гуляет по лесным тропам' WHERE activity = 'разглядывает карту лесных троп'")


def downgrade() -> None:
    op.execute("UPDATE life_events SET title = 'Карта у ручья', detail = 'Сегодня Ийри показала мне тихую тропу у ручья. Я отметил её на своей карте.' WHERE title = 'Тихая тропа у ручья'")
    op.execute("UPDATE characters SET activity = 'карта у ручья' WHERE activity = 'гуляет по тихой тропе у ручья'")
    op.execute("UPDATE characters SET activity = 'разглядывает карту лесных троп' WHERE activity = 'гуляет по лесным тропам'")
