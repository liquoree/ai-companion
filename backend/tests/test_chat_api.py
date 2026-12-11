from sqlalchemy import select

from app.models import Character, Memory, Message
from app.modules.ai.service import AIReply
from app.modules.chat import router as chat_module


def test_chat_endpoint_persists_input_and_reply(api_client, db_session, monkeypatch):
    db_session.add(Character())
    db_session.commit()

    async def fake_generate(*args, **kwargs):
        return AIReply("Привет!", 1, [{"fact": "Любит наблюдать за лесными птицами", "category": "interest"}])

    monkeypatch.setattr(chat_module, "generate_reply", fake_generate)
    response = api_client.post("/api/chat/messages", json={"content": "Я люблю наблюдать за лесными птицами"})

    assert response.status_code == 200
    assert response.json()["reply"]["content"] == "Привет!"
    rows = db_session.scalars(select(Message).order_by(Message.id)).all()
    assert [(row.role, row.status) for row in rows] == [("user", "complete"), ("assistant", "complete")]
    assert len(db_session.scalars(select(Memory)).all()) == 1


def test_chat_input_is_validated(api_client):
    response = api_client.post("/api/chat/messages", json={"content": " "})
    assert response.status_code == 422
