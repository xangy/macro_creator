import pytest


@pytest.fixture(autouse=True)
def isolated_working_directory(tmp_path, monkeypatch):
    """Keep macro/template writes away from user assets."""
    monkeypatch.chdir(tmp_path)
