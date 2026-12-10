"""Stage 02: timed speech records and a readable transcript."""
import json
from dataclasses import asdict
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage, StageResult
from guideforge.platform_utils import atomic_text
from guideforge.providers.base import Transcript


def format_transcript(transcript: Transcript) -> str:
    return "".join(f"[{segment.start_ms//60000:02}:{segment.start_ms//1000%60:02}] {segment.text}\n" for segment in transcript.segments)


def register(registry: StageRegistry) -> None:
    @registry.register
    class TranscribeStage(Stage):
        name="transcribe"
        order=2
        version="1"
        reads=["ingest"]
        uses_style=False
        uses_llm=False
        uses_gpu=True
        config_keys=("providers.transcribe","transcribe")

        def run(self, ctx: JobContext) -> StageResult:
            ingest=ctx.previous("ingest")
            transcript=Transcript([],[])
            if ingest.data["has_audio"]:
                transcript=ctx.providers["transcribe"].transcribe(ctx.stage_dir("ingest")/ingest.files["audio"],ctx.config.transcribe.language or None)
            folder=ctx.stage_dir(self.name)
            atomic_text(folder/"transcript.json",json.dumps(asdict(transcript),indent=2,ensure_ascii=False))
            atomic_text(folder/"transcript.txt",format_transcript(transcript))
            duration=sum(max(0,s.end_ms-s.start_ms) for s in transcript.segments)/1000
            return StageResult(data={"language":transcript.language or "","has_speech":len(transcript.words)>=5,"word_count":len(transcript.words),"duration_s_spoken":duration},files={"transcript":"transcript.json","text":"transcript.txt"})
