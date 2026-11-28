
import database


def test_get_db_closes_session_after_use(monkeypatch):
    class FakeSession:
        closed = False

        def close(self):
            self.closed = True

    fake_session = FakeSession()

    monkeypatch.setattr(
        database,
        "SessionLocal",
        lambda: fake_session
    )

    generator = database.get_db()

    yielded_session = next(generator)

    assert yielded_session is fake_session
    assert fake_session.closed is False

    generator.close()

    assert fake_session.closed is True


def test_get_db_closes_session_after_exception(monkeypatch):
    class FakeSession:
        closed = False

        def close(self):
            self.closed = True

    fake_session = FakeSession()

    monkeypatch.setattr(
        database,
        "SessionLocal",
        lambda: fake_session
    )

    generator = database.get_db()

    next(generator)

    try:
        generator.throw(RuntimeError("Test exception"))
    except RuntimeError:
        pass

    assert fake_session.closed is True


def test_init_db_creates_tables_and_prints_message(
    monkeypatch,
    capsys
):
    calls = []

    def fake_create_all(bind):
        calls.append(bind)

    monkeypatch.setattr(
        database.Base.metadata,
        "create_all",
        fake_create_all
    )

    database.init_db()

    assert calls == [database.engine]

    captured = capsys.readouterr()

    assert "Database tables created successfully!" in captured.out
