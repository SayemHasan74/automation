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
from guideforge.errors import ImageError,QuotaExceeded,TransientError,ImageReferenceError,ImageSafetyError
from guideforge.paths import ensure_data,repo_root
from guideforge.platform_utils import atomic_text
from guideforge.providers.llm.codex_runner import CodexRunner,process_state
from guideforge.providers.registry import register
from guideforge.visual_utils import is_flat

def reference_instruction(variant: str) -> str:
    if not variant:
        return ""
    strength,_,number=variant.partition(":")
    if strength=='redraw':
        return 'Use the FIRST image as factual scene reference and additional images only as rendering STYLE examples. Create a visibly NEW cinematic photorealistic GTA-style illustration: redraw materials and lighting, change the visible character clothing, and optionally shift the viewpoint slightly. Preserve the actual car model and livery, container color/location, buildings, road geometry and meaningful in-game markings. Do not copy the example car or example location. Do not merely upscale, sharpen, color-filter or trace the source. Output only the gameplay illustration; the renderer adds headers, captions, cards and the tropical background. If reference-based editing is unsupported, fail rather than invent unrelated content.'
    if strength=='preserve':
        return 'The FIRST attached image is the actual gameplay location, not a loose reference. Preserve its car model, container color/position, roads, buildings, landmarks, routes, geometry and map details. Keep GTA gameplay appearance. Change only character clothing and, optionally, a very slight camera angle that preserves every guide-critical detail. Preserve existing in-game lettering, vehicle graphics, livery and sponsor markings; do not erase them. Never invent a new vehicle or location. Generate only the source gameplay viewport: ignore requests in the scene description to add sunset palms, phone borders, blank space, captions or channel backgrounds, because the renderer adds those separately. Keep the source aspect ratio. If faithful editing is unavailable, report failure; do not generate an unrelated image.'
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

    def _generate_once(self,prompt: str,out_path: Path,*,width: int,height: int,seed: int | None = None,reference: Path | None = None,negative: str = "",strength: float | None = None,steps: int | None = None,variant: str = "",style_references: list[Path] | None = None,billable: bool = True) -> Path:
        with process_state().lock:
            self.log_dir.mkdir(parents=True,exist_ok=True)
            records=list(self.log_dir.glob("[0-9]*.json"))
            # Audit records count attempts across resumes as well as transient retries.
            spent=sum(bool((lambda r:r.get("billable",r.get("called")))(json.loads(p.read_text(encoding="utf-8")))) for p in records)
            if billable and self.job_dir and spent>=self.config.images.max_per_video:
                raise QuotaExceeded(f"Image limit for this video exceeded ({spent}/{self.config.images.max_per_video})")
            ordinal=max((int(p.stem) for p in records if p.stem.isdigit()),default=0)+1
            log=self.log_dir/f"{ordinal:03}.json";prompt_file=log.with_suffix(".prompt.txt")
            work=self.work_directory();started=time.monotonic();wall=time.time();code=None;stderr="";found=None;called=False
            text=(self.root/"prompts/image_gen.md").read_text(encoding="utf-8")
            for key,value in {"prompt":prompt,"negative":negative,"reference_instruction":reference_instruction(variant or "medium:0") if reference else ""}.items():
                text=text.replace("{{"+key+"}}",value)
            if variant.startswith(('preserve:','redraw:')) and reference:
                with Image.open(reference) as original:ratio=width/height if variant.startswith('redraw:') else original.width/original.height
                orientation='Landscape' if ratio>=1 else 'Portrait'
                text=text.replace('Portrait orientation, aspect ratio 9:16 or the closest supported size.',f'{orientation} orientation. Target aspect ratio {ratio:.5f}:1. Recompose the full subject into this shape without stretching it or cutting off the car or important landmarks.')
            try:
                if "{{" in text:
                    raise ImageError("Image prompt has unresolved variables")
                executable=self.executable();env=self._environment();self._preflight(executable,work,env)
                args=[executable,"exec","--skip-git-repo-check","--sandbox","workspace-write"]
                if self.config.llm.models.default:
                    args.extend(["--model",self.config.llm.models.default])
                if reference:
                    target=work/"reference.png"
                    with Image.open(reference) as opened:
                        image=ImageOps.exif_transpose(opened).convert("RGB");image.thumbnail((1024,1024),Image.Resampling.LANCZOS);image.save(target)
                    args.extend(["-i",str(target)])
                for index,path in enumerate(sorted(style_references or [])[:2],1):
                    target=work/f'style_{index:02}.png'
                    with Image.open(path) as opened:
                        styled=ImageOps.exif_transpose(opened).convert('RGB');styled.thumbnail((1024,1024),Image.Resampling.LANCZOS);styled.save(target)
                    args.extend(['-i',str(target)])
                if style_references:text+='\nAdditional attached images are STYLE references only. Match their colour, lighting, texture and composition feel, never their characters, logos or specific content.'
                args.extend(self.config.llm.extra_args);args.append("-")
                if any(arg in {"-m","--model"} or arg.startswith("--model=") for arg in self.config.llm.extra_args):
                    raise ImageError("Remove model flags from llm.extra_args for Codex image generation")
                if billable:self._increment_image()
                called=True
                atomic_text(prompt_file,self._redact(text))
                atomic_text(log,json.dumps({"called":True,"exit_code":None,"duration_s":None,"found":None,"prompt_file":prompt_file.relative_to(self.data_dir).as_posix()}))
                result=self.run_process(args,text,self.config.images.timeout_sec,work,env)
                code=result.returncode;stderr=result.stderr
                message=(result.stderr+'\n'+result.stdout).casefold()
                if any(value in message for value in ('moderation_blocked','safety_violations=','rejected by the safety system')):raise ImageSafetyError('Image request rejected by the safety system. No reference-removal retry was attempted.')
                if any(value in message for value in ('reference image not supported','unsupported reference','invalid reference image','references are not supported')):raise ImageReferenceError('Reference-image format/capability rejected: '+self._redact((result.stderr+'\n'+result.stdout)[-1200:]))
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
            except (TransientError,QuotaExceeded,ImageReferenceError,ImageSafetyError):
                raise
            except Exception as exc:
                tail=self._redact("\n".join(stderr.splitlines()[-40:]))
                raise ImageError(f"{self._redact(str(exc))}\n{tail}") from exc
            finally:
                atomic_text(prompt_file,self._redact(text))
                record={"prompt_file":prompt_file.relative_to(self.data_dir).as_posix(),"duration_s":time.monotonic()-started,"exit_code":code,"found":str(found) if found else None,"called":called,"billable":billable and called,"variant":variant,"seed":seed,"stderr_tail":"\n".join(stderr.splitlines()[-40:])}
                atomic_text(log,self._redact(json.dumps(record,indent=2)))
                shutil.rmtree(work)


    def generate(self,prompt: str,out_path: Path,*,width: int,height: int,seed: int | None = None,reference: Path | None = None,negative: str = '',strength: float | None = None,steps: int | None = None,variant: str = '',style_references: list[Path] | None = None) -> Path:
        for record in self.log_dir.glob('*.json') if self.log_dir.exists() else []:
            text=record.read_text(encoding='utf-8').casefold()
            if 'moderation_blocked' in text or 'safety_violations=' in text:
                raise ImageSafetyError('This job contains a previous explicit image safety rejection. Automatic reference removal is disabled; inspect the redacted rejection and contact the provider if it was an error.')
        from guideforge.image_references import generate_with_fallback
        path,metadata=generate_with_fallback(self._generate_once,prompt=prompt,out_path=out_path,width=width,height=height,seed=seed,reference=reference,negative=negative,strength=strength,steps=steps,variant=variant,style_references=style_references or [])
        self.last_metadata=metadata
        return path
