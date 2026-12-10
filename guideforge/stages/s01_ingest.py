"""Stage 01: preserve an analysis-only source, probe it and extract speech audio."""
import json
import shutil
import wave
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage, StageResult
from guideforge.db.repo import get_job, now
from guideforge.media import probe, check_duration, tool
from guideforge.paths import sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.subprocess_utils import run_command


def register(registry: StageRegistry) -> None:
    @registry.register
    class IngestStage(Stage):
        name="ingest"
        order=1
        version="1"
        reads=[]
        uses_style=False
        uses_llm=False
        config_keys=("providers.download","download")

        def run(self, ctx: JobContext) -> StageResult:
            job=get_job(ctx.db,ctx.job_id)
            kind="file" if job["source_key"].startswith("file:") else "url"
            folder=ctx.stage_dir(self.name)
            cache=ctx.job_dir.parent.parent/"downloads"/sanitize_name(job["source_key"])
            fake=ctx.config.providers.download=="fake"
            if fake:
                cache=cache/"fake"
            downloaded=ctx.providers["download"].fetch(job["source_url"],cache)
            source=folder/"source.mp4"
            shutil.copyfile(downloaded.video_path,source)
            fields={"width":1080,"height":1920,"fps":30.0,"duration_s":45.0,"has_audio":True,"video_codec":"fake"} if fake else probe(source)
            check_duration(fields["duration_s"],ctx.config.download.max_duration_sec)
            files={"video":"source.mp4","meta":"meta.json"}
            if fields["has_audio"]:
                audio=folder/"audio.wav"
                if fake:
                    with wave.open(str(audio),"wb") as output:
                        output.setnchannels(1); output.setsampwidth(2); output.setframerate(16000)
                        output.writeframes(bytes(16000*2))
                else:
                    run_command([tool("ffmpeg"),"-y","-i",str(source),"-vn","-ac","1","-ar","16000","-c:a","pcm_s16le",str(audio)],timeout=ctx.config.download.max_duration_sec+120)
                files["audio"]="audio.wav"
            meta={**downloaded.meta,**fields,"title":downloaded.title,"uploader":downloaded.uploader,"source_key":job["source_key"],"kind":kind,"fake":fake}
            atomic_text(folder/"meta.json",json.dumps(meta,indent=2,ensure_ascii=False))
            with ctx.db:
                ctx.db.execute("INSERT INTO seen_sources(source_key,url,title,first_seen,meta_json) VALUES (?,?,?,?,?) ON CONFLICT(source_key) DO UPDATE SET url=excluded.url,title=excluded.title,meta_json=excluded.meta_json",(job["source_key"],job["source_url"],downloaded.title,now(),json.dumps(meta)))
            return StageResult(data=meta,files=files)
