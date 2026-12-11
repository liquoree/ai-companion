from pathlib import Path

from app.core.config import Settings


def test_backend_env_file_is_found_independently_of_the_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    env_file = Path(Settings.model_config["env_file"])

    assert env_file.is_absolute()
    assert env_file == Path(__file__).resolve().parents[1] / ".env"
