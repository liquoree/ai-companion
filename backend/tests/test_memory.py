from sqlalchemy import select

from app.models import Memory, Message


def test_clear_memories_removes_only_saved_facts(api_client, db_session):
    db_session.add_all([
        Memory(fact="Ребёнок любит рисовать", category="interest"),
        Memory(fact="Ребёнок ходил к озеру", category="event"),
        Message(role="user", content="Привет, Луми!"),
    ])
    db_session.commit()

    response = api_client.delete("/api/memories")

    assert response.status_code == 200
    assert response.json() == {"deleted": 2}
    assert db_session.scalars(select(Memory)).all() == []
    assert [item.content for item in db_session.scalars(select(Message)).all()] == ["Привет, Луми!"]
