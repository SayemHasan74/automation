from __future__ import annotations
import json
import logging
import os
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any
from concurrent.futures import ThreadPoolExecutor

import pytest
from PIL import Image
from guideforge.core.context import JobContext
from guideforge.core.quota import Quota
from guideforge.db.connection import connect, migrate
from guideforge.errors import LLMAuthError, LLMError, LLMInputError, LLMOutputError, TransientError
from guideforge.providers.llm.codex_cli import CodexCLI, process_state
from guideforge.schemas import load_schema

pytestmark = pytest.mark.codex_stub


@pytest.fixture
def brain(workspace: Any, monkeypatch: Any) -> Any:
    root,cfg=workspace
    cfg.llm.provider="codex_cli"
    fakes=Path(__file__).parent/"fakes"
    monkeypatch.setenv("PATH",str(fakes)+os.pathsep+os.environ.get("PATH",""))
    monkeypatch.setenv("GUIDEFORGE_STUB_PYTHON",sys.executable)
    record=root/"records.jsonl"
    monkeypatch.setenv("STUB_CODEX_RECORD",str(record))
    for key in list(os.environ):
        if key.startswith("STUB_CODEX_") and key!="STUB_CODEX_RECORD":
            monkeypatch.delenv(key)
    process_state.cache_clear()
    provider=CodexCLI(config=cfg,root=root)
    yield root,cfg,provider,record
    process_state.cache_clear()


def records(path: Path, command: str = "exec") -> list[dict[str,Any]]:
    return [r for line in path.read_text(encoding="utf-8").splitlines() if (r:=json.loads(line))["command"]==command] if path.exists() else []


def count(root: Path) -> int:
    with closing(connect(root/"data/guideforge.db")) as db:
        return db.execute("SELECT COALESCE(SUM(count),0) FROM usage WHERE kind='llm_call'").fetchone()[0]


def test_stdin_model_schema_and_isolation(brain: Any) -> None:
    root,cfg,provider,path=brain
    prompt="Unicode GTA tip 🚗 with quotes \" and newline\n" + "x"*10000
    result=provider.complete("smoke",prompt,schema=load_schema("smoke"),model="")
    assert result.json=={"ok":True,"word":"guideforge"}
    first=records(path)[0]
    assert first["stdin"]==prompt and prompt not in first["argv"]
    assert first["argv"][-1]=="-" and "-m" not in first["argv"]
    assert first["schema"]==load_schema("smoke")
    assert Path(first["cwd"]).parent==root/"data/cache/llm_work"
    assert not Path(first["cwd"]).exists()
    assert result.model_used=="codex-default" and result.usage=={}
    arbitrary="user-entered future model/name"
    provider.complete("smoke","another",model=arbitrary)
    second=records(path)[1]
    assert second["argv"][second["argv"].index("-m")+1]==arbitrary
    assert len(records(path,"login"))==1
    assert count(root)==2


def test_job_precedence_reaches_model_flag(brain: Any) -> None:
    root,cfg,_,path=brain
    job_dir=root/"data/jobs/test-job"
    job_dir.mkdir(parents=True)
    with closing(connect(root/"data/guideforge.db")) as db:
        migrate(db)
        provider=CodexCLI(config=cfg,root=root,job_dir=job_dir,quota=Quota(db,cfg))
        ctx=JobContext("test-job",job_dir,cfg,{}, {"llm":provider},db,logging.getLogger("test"),{"script":"job-choice"},"all-choice",{"script":"task-choice"})
        ctx.complete("script","test flag")
        call=records(path)[0]
        assert call["argv"][call["argv"].index("-m")+1]=="task-choice"
        assert count(root)==1
    assert len(list((job_dir/"llm_calls").glob("*.json")))==1


def test_exactly_one_repair_then_error(brain: Any, monkeypatch: Any) -> None:
    root,_,provider,path=brain
    monkeypatch.setenv("STUB_CODEX_RESPONSE","not JSON")
    with pytest.raises(LLMOutputError,match="Raw output") as error:
        provider.complete("smoke","original",schema=load_schema("smoke"))
    calls=records(path)
    assert len(calls)==2 and count(root)==2
    assert calls[1]["stdin"].startswith("original")
    assert "Your previous reply failed validation:" in calls[1]["stdin"]
    saved=sorted((root/"data/logs/llm_calls").glob("*.response.txt"))
    assert len(saved)==2 and str(saved[-1]) in str(error.value)


def test_repair_can_succeed(brain: Any, monkeypatch: Any) -> None:
    root,_,provider,path=brain
    monkeypatch.setenv("STUB_CODEX_RESPONSES",json.dumps(['{}','{"ok":true,"word":"fixed"}']))
    assert provider.complete("smoke","repair",schema=load_schema("smoke")).json["word"]=="fixed"
    assert len(records(path))==count(root)==2


def test_free_text_and_nonzero_no_retry(brain: Any, monkeypatch: Any) -> None:
    root,_,provider,path=brain
    monkeypatch.setenv("STUB_CODEX_RESPONSE","plain answer")
    result=provider.complete("debug","hello")
    assert result.text=="plain answer" and result.json is None
    monkeypatch.setenv("STUB_CODEX_EXIT","7")
    monkeypatch.setenv("OPENAI_API_KEY","secret-to-hide")
    monkeypatch.setenv("STUB_CODEX_STDERR","\n".join(["old line"]*10+["secret-to-hide"]*40))
    with pytest.raises(LLMError) as error:
        provider.complete("debug","failure")
    assert "secret-to-hide" not in str(error.value) and "old line" not in str(error.value)
    assert "status 7" in str(error.value)
    assert len(records(path))==2


def test_images_downscaled_and_limited(brain: Any) -> None:
    root,cfg,provider,path=brain
    image=root/"large.png"
    Image.new("RGB",(2400,1200),"red").save(image)
    provider.complete("image-test","look",images=[image])
    actual=records(path)[0]["images"][0]
    assert (actual["width"],actual["height"],actual["format"])==(1024,512,"JPEG")
    assert image.exists() and not Path(actual["path"]).exists()
    with pytest.raises(LLMInputError,match="At most 8"):
        provider.complete("image-test","too many",images=[image]*9)
    assert count(root)==1


def test_key_environment_and_redacted_logs(brain: Any, monkeypatch: Any) -> None:
    root,cfg,provider,path=brain
    monkeypatch.setenv("CODEX_API_KEY","inherited-key")
    provider.complete("debug","without key")
    assert records(path)[0]["api_key"] is None
    cfg.llm.auth="api_key"
    (root/".env").write_text("OPENAI_API_KEY=local-secret-key\n",encoding="utf-8")
    provider.complete("debug","local-secret-key")
    assert records(path)[1]["api_key"]=="local-secret-key"
    for log in (root/"data/logs/llm_calls").iterdir():
        assert "local-secret-key" not in log.read_text(encoding="utf-8")


def test_cache_hit_skips_call_and_quota(brain: Any) -> None:
    root,cfg,provider,path=brain
    cfg.llm.cache=True
    first=provider.complete("smoke","same",schema=load_schema("smoke"))
    second=provider.complete("smoke","same",schema=load_schema("smoke"))
    assert first==second and count(root)==1 and len(records(path))==1
    logs=[json.loads(p.read_text(encoding="utf-8")) for p in sorted((root/"data/logs/llm_calls").glob("*.json"))]
    assert [l["cached"] for l in logs]==[False,True]


def test_missing_executable_and_auth(brain: Any, monkeypatch: Any) -> None:
    root,_,provider,path=brain
    import guideforge.providers.llm.codex_cli as module
    with monkeypatch.context() as patch:
        patch.setattr(module.shutil,"which",lambda _:None)
        with pytest.raises(LLMAuthError,match="Codex CLI not found"):
            provider.complete("debug","missing")
    monkeypatch.setenv("STUB_CODEX_LOGGED_OUT","1")
    with pytest.raises(LLMAuthError,match="Run: codex login"):
        provider.complete("debug","login")
    assert not records(path)


def test_timeout_retries_once_and_kills_child(brain: Any, monkeypatch: Any) -> None:
    root,_,provider,path=brain
    marker=root/"child-survived.txt"
    monkeypatch.setenv("STUB_CODEX_SLEEP","30")
    monkeypatch.setenv("STUB_CODEX_CHILD_MARKER",str(marker))
    import guideforge.providers.llm.codex_cli as module
    real_sleep=time.sleep
    waits=[]
    monkeypatch.setattr(module.time,"sleep",lambda seconds:waits.append(seconds))
    with pytest.raises(TransientError,match="process tree terminated"):
        provider.complete("debug","timeout",timeout=1)
    assert waits==[5] and len(records(path))==2 and count(root)==2
    assert all("child_pid" in call for call in records(path))
    real_sleep(3.2)
    assert not marker.exists()
    assert not list((root/"data/cache/llm_work").iterdir())


def test_search_and_extra_args(brain: Any) -> None:
    _,cfg,provider,path=brain
    cfg.llm.extra_args=["--color","never"]
    provider.complete("debug","search",search=True)
    args=records(path)[0]["argv"]
    assert args[0:2]==["--search","exec"]
    assert args[-3:]==["--color","never","-"]


def test_serial_execution(brain: Any, monkeypatch: Any) -> None:
    root,_,provider,path=brain
    monkeypatch.setenv("STUB_CODEX_SLEEP","0.2")
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(provider.complete,"debug",str(i)) for i in range(2)]
        assert all(f.result().text for f in futures)
    assert len(records(path))==2 and count(root)==2
