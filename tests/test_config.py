import pytest

from rfp_agent.config import Config, load_config


def test_loads_repo_config():
    cfg = load_config("config.toml")
    assert cfg.model.provider == "ollama"
    assert cfg.loop.max_iterations == 8 and cfg.validation.max_retries == 4 and cfg.revision.max_rounds == 1
    assert cfg.model.num_ctx >= 8192
    assert cfg.judge.name != cfg.model.name


def test_unknown_key_is_an_error(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("[loop]\nmax_iteratons = 3\n")  # typo
    with pytest.raises(ValueError, match="max_iteratons"):
        load_config(f)


def test_judge_must_differ_from_generator(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('[model]\nname = "same"\n[judge]\nname = "same"\n')
    with pytest.raises(ValueError, match="judge"):
        load_config(f)


def test_override_returns_modified_copy():
    cfg = Config()
    no_tools = cfg.override("loop", tools_enabled=False)
    assert cfg.loop.tools_enabled and not no_tools.loop.tools_enabled
    assert no_tools.to_dict()["loop"]["max_iterations"] == cfg.loop.max_iterations
