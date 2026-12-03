import pytest

from booklix import tastes


@pytest.fixture(autouse=True)
def config_in_tmp(tmp_path_factory, monkeypatch):
    """Nenhum teste toca em ~/.config/booklix (perfis, gostos, filtros); fora do tmp_path do teste."""
    monkeypatch.setattr(tastes, "FOLDER", tmp_path_factory.mktemp("config"))
