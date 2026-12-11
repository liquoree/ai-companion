from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.config import Settings


def test_backend_env_file_is_found_independently_of_the_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    env_file = Path(Settings.model_config["env_file"])

    assert env_file.is_absolute()
    assert env_file == Path(__file__).resolve().parents[1] / ".env"


def test_backend_requires_ai_key_and_has_no_demo_fallback(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(ai_api_key=""))

    with pytest.raises(RuntimeError, match="AI_API_KEY"):
        main.initialize_database()
