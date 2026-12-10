from typing import Any
import json
import pytest
from guideforge.config import load_config, config_snapshot
from guideforge.errors import ConfigError


def test_precedence(workspace: Any, monkeypatch: Any) -> Any:
    root,_ = workspace
    (root/'config/local.json').write_text(json.dumps({'llm':{'provider':'local'},'video':{'fps':24}}),encoding='utf-8')
    monkeypatch.setenv('GUIDEFORGE__LLM__PROVIDER','env')
    monkeypatch.setenv('GUIDEFORGE__VIDEO__FPS','60')
    assert load_config(root).llm.provider == 'env'
    assert load_config(root).video.fps == 60
    cfg = load_config(root,{'llm':{'provider':'cli'}})
    assert cfg.llm.provider == 'cli'
    assert config_snapshot(cfg)['video']['vertical']['width']==1080


def test_unknown_key(workspace: Any,monkeypatch: Any) -> Any:
    root,_ = workspace
    monkeypatch.setenv('GUIDEFORGE__LLM__TYPO','oops')
    with pytest.raises(ConfigError,match='llm.typo'):
        load_config(root)


def test_models_are_free_text(workspace: Any) -> Any:
    root,_ = workspace
    model='any future/model name 123'
    assert load_config(root,{'llm':{'models':{'script':model}}}).llm.models.script==model
