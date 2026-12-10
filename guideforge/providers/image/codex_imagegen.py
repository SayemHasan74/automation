"""Saved-login Codex image tool with bounded inputs, quotas and audit files."""
import json
import os
import shutil
import time
from contextlib import closing
from pathlib import Path
from typing import Any
from PIL import Image,ImageOps
from guideforge.config import Config,get_config
from guideforge.core.quota import Quota
from guideforge.db.connection import connect,migrate
from guideforge.errors import ImageError,QuotaExceeded,TransientError
from guideforge.paths import ensure_data,repo_root
from guideforge.platform_utils import atomic_text
from guideforge.providers.llm.codex_runner import CodexRunner,process_state
from guideforge.providers.registry import register
from guideforge.visual_utils import is_flat

def reference_instruction(variant: str) -> str:
    if not variant:
        return ""
    strength,_,number=variant.partition(":")
    text=("The attached image is only a loose reference for what the scene contains. Draw a completely new image: different camera angle, different composition, new colors and a stylized look. Do not copy it." if strength=="low" else "The attached image is a reference for the subject and layout. Redraw it in the new style, changing the colors, lighting and details.")
    if int(number or "0")>=1:
        text+=" Change the composition and the camera angle much more."
    return text

@register("image","codex_imagegen")
class CodexImagegen(CodexRunner):
    def __init__(self,*,config: Config | None = None,root: Path | None = None,job_dir: Path | None = None,quota: Quota | None = None,**kwargs: Any) -> None:
        self.config=(config or get_config()).model_copy(deep=True);self.config.llm.auth="chatgpt_login";self.root=root or repo_root()
        self.data_dir=ensure_data(self.config,self.root)
        self.job_dir=job_dir;self.quota=quota
        self.log_dir=(job_dir or self.data_dir/"logs")/"image_calls"

    def _environment(self) -> dict[str,str]:
        env=super()._environment()
        env.pop("OPENAI_API_KEY",None)
        return env

    def _increment_image(self) -> None:
        if self.quota:
            self.quota.check_and_increment("image_call")
        else:
            with closing(connect(self.data_dir/"guideforge.db")) as db:
                migrate(db);Quota(db,self.config).check_and_increment("image_call")

    def generate(self,prompt: str,out_path: Path,*,width: int,height: int,seed: int | None = None,reference: Path | None = None,negative: str = "",strength: float | None = None,steps: int | None = None,variant: str = "") -> Path:
        with process_state().lock:
            self.log_dir.mkdir(parents=True,exist_ok=True)
            records=list(self.log_dir.glob("[0-9]*.json"))
            # Audit records count attempts across resumes as well as transient retries.
            spent=sum(bool(json.loads(p.read_text(encoding="utf-8")).get("called")) for p in records)
            if self.job_dir and spent>=self.config.images.max_per_video:
                raise QuotaExceeded(f"Image limit for this video exceeded ({spent}/{self.config.images.max_per_video})")
            ordinal=max((int(p.stem) for p in records if p.stem.isdigit()),default=0)+1
            log=self.log_dir/f"{ordinal:03}.json";prompt_file=log.with_suffix(".prompt.txt")
            work=self.work_directory();started=time.monotonic();wall=time.time();code=None;stderr="";found=None;called=False
            text=(self.root/"prompts/image_gen.md").read_text(encoding="utf-8")
            for key,value in {"prompt":prompt,"negative":negative,"reference_instruction":reference_instruction(variant or "medium:0") if reference else ""}.items():
                text=text.replace("{{"+key+"}}",value)
            try:
                if "{{" in text:
                    raise ImageError("Image prompt has unresolved variables")
                executable=self.executable();env=self._environment();self._preflight(executable,work,env)
                args=[executable,"exec","--skip-git-repo-check","--sandbox","workspace-write"]
                if reference:
                    target=work/"reference.png"
                    with Image.open(reference) as opened:
                        image=ImageOps.exif_transpose(opened).convert("RGB");image.thumbnail((1024,1024),Image.Resampling.LANCZOS);image.save(target)
                    args.extend(["-i",str(target)])
                args.extend(self.config.llm.extra_args);args.append("-")
                if any(arg in {"-m","--model"} or arg.startswith("--model=") for arg in self.config.llm.extra_args):
                    raise ImageError("Remove model flags from llm.extra_args for Codex image generation")
                self._increment_image();called=True
                atomic_text(prompt_file,self._redact(text))
                atomic_text(log,json.dumps({"called":True,"exit_code":None,"duration_s":None,"found":None,"prompt_file":prompt_file.relative_to(self.data_dir).as_posix()}))
                result=self.run_process(args,text,self.config.images.timeout_sec,work,env)
                code=result.returncode;stderr=result.stderr
                if code:
                    raise ImageError(f"Codex image generation exited with status {code}")
                found=work/"out.png"
                if not found.is_file():
                    generated=Path(env.get("CODEX_HOME",str(Path.home()/".codex")))/"generated_images"
                    candidates=[p for p in generated.rglob("*") if p.is_file() and p.suffix.lower() in {".png",".jpg",".jpeg",".webp"} and p.stat().st_mtime>=wall] if generated.exists() else []
                    found=max(candidates,key=lambda p:p.stat().st_mtime) if candidates else None
                if found is None:
                    raise ImageError("Codex did not produce an image")
                with Image.open(found) as opened:
                    image=opened.convert("RGB");image.load()
                    if min(image.size)<512:
                        raise ImageError("Codex image is undersized: short side must be at least 512 px")
                    if is_flat(image):
                        raise ImageError("Codex produced a flat image")
                    out_path.parent.mkdir(parents=True,exist_ok=True);image.save(out_path,format="PNG")
                return out_path
            except (TransientError,QuotaExceeded):
                raise
            except Exception as exc:
                tail=self._redact("\n".join(stderr.splitlines()[-40:]))
                raise ImageError(f"{self._redact(str(exc))}\n{tail}") from exc
            finally:
                atomic_text(prompt_file,self._redact(text))
                record={"prompt_file":prompt_file.relative_to(self.data_dir).as_posix(),"duration_s":time.monotonic()-started,"exit_code":code,"found":str(found) if found else None,"called":called,"variant":variant,"seed":seed,"stderr_tail":"\n".join(stderr.splitlines()[-40:])}
                atomic_text(log,self._redact(json.dumps(record,indent=2)))
                shutil.rmtree(work)
