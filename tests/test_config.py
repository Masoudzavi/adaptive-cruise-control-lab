import pathlib

import pytest

from acc_lab.config import ConfigError, load_config, require, validate_sources


@pytest.mark.parametrize("name", ["vehicle.yaml", "controllers.yaml", "scenarios.yaml"])
def test_all_shipped_configs_have_sources(name):
    load_config(name)  # validates


def test_value_without_source_is_rejected():
    with pytest.raises(ConfigError, match="no 'source'"):
        validate_sources({"a": {"b": {"value": 1.0}}})


def test_value_with_null_source_is_rejected():
    with pytest.raises(ConfigError):
        validate_sources({"a": {"value": 1.0, "source": None}})


def test_unknown_parameter_cannot_be_used():
    cfg = load_config("scenarios.yaml")
    with pytest.raises(ConfigError, match="unknown"):
        require(cfg["collision_geometry"]["vehicle_length"], "vehicle_length")


def test_private_sources_never_referenced():
    root = pathlib.Path(__file__).resolve().parents[1]
    for p in list((root / "src").rglob("*.py")) + list((root / "configs").glob("*.yaml")):
        assert "private_sources" not in p.read_text(encoding="utf8"), p
