from sqlalchemy import select

from app.models import Character, Conversation, Memory, Message
from app.modules.ai.service import AIReply
from app.modules.chat import router as chat_module


def test_calendar_keeps_multiple_chats_for_a_day_and_retrieves_global_memory(api_client, db_session, monkeypatch):
    db_session.add(Character())
    db_session.add(Memory(fact="В октябре ребёнок ходил в лес с папой и видел белку.", category="event"))
    db_session.commit()

    first = api_client.get("/api/chats/current").json()
    second = api_client.post("/api/chats").json()
    assert first["id"] != second["id"]
    assert first["day"] == second["day"]

    calls = []

    async def fake_generate(_db, _character, message, history, memories, _adaptation, **_kwargs):
        calls.append({"message": message, "history": history, "memories": memories})
        return AIReply("Я помню твою историю о лесе.", 0, [])

    monkeypatch.setattr(chat_module, "generate_reply", fake_generate)
    api_client.post(f"/api/chats/{first['id']}/messages", json={"content": "Я ходил в магазин."})
    response = api_client.post(f"/api/chats/{second['id']}/messages", json={"content": "Ты помнишь это?"})

    assert response.status_code == 200
    assert [item["content"] for item in calls[1]["history"]] == ["Ты помнишь это?"]
    assert calls[1]["memories"][0].fact == "В октябре ребёнок ходил в лес с папой и видел белку."

    year, month, _day = map(int, first["day"].split("-"))
    calendar = api_client.get(f"/api/chats/calendar?year={year}&month={month}").json()
    entry = next(item for item in calendar["days"] if item["day"] == first["day"])
    assert entry["chat_count"] == 2
    chats_for_day = api_client.get(f"/api/chats/day/{first['day']}").json()
    assert {item["id"] for item in chats_for_day} == {first["id"], second["id"]}

    all_messages = db_session.scalars(select(Message).order_by(Message.id)).all()
    assert {item.conversation_id for item in all_messages} == {first["id"], second["id"]}
    assert db_session.scalar(select(Conversation).where(Conversation.id == first["id"])) is not None
