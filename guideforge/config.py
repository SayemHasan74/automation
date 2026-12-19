"""Strict configuration with predictable, recursive precedence."""
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from guideforge.errors import ConfigError
from guideforge.paths import repo_root

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
class App(Strict):
    tool_search_paths: list[str] = Field(default_factory=list)
    timezone: str
    language: str
    data_dir: str
class Dimensions(Strict):
    width: int = Field(gt=0)
    height: int = Field(gt=0)
class Video(Strict):
    formats: list[str]
    vertical: Dimensions
    landscape: Dimensions
    fps: int = Field(gt=0)
    target_seconds: int = Field(gt=0)
    max_seconds: int = Field(gt=0)
class Models(Strict):
    style_pick: str = ""
    media_match: str = ""
    topic_dedupe: str = ""
    default: str = ""
    understand: str = ""
    factcheck: str = ""
    script: str = ""
    scene_plan: str = ""
    packaging: str = ""
    style_extract: str = ""
    feedback: str = ""
class LLM(Strict):
    provider: str
    ask_before_start: bool
    model_choices: list[str]
    models: Models
    timeout_sec: int = Field(gt=0)
    retries: int = Field(ge=0)
    auth: Literal["chatgpt_login", "api_key"] = "chatgpt_login"
    cache: bool = False
    sandbox: str = "read-only"
    extra_args: list[str] = Field(default_factory=list)
    max_images: int = Field(default=8, ge=0)
    image_max_side: int = Field(default=1024, gt=0)
class Limits(Strict):
    max_uploads_per_day: int = Field(default=5,ge=0)
    max_videos_per_day: int = Field(ge=0)
    max_llm_calls_per_day: int = Field(ge=0)
    max_images_per_day: int = Field(default=40, ge=0)
class Providers(Strict):
    depth: str = "depth_anything"
    transcribe: str
    tts: str
    image: str
    download: str
    discovery: str
    publish: str
class TTS(Strict):
    model_path: str = "data/voice-models/piper-vctk/en_GB-vctk-medium.onnx"
    instruct: str = "calm, steady, clear documentary narrator"
    mode: Literal["sentence_group", "single_call"] = "sentence_group"
    group_chars: int = Field(default=250, ge=100, le=500)
    speed: float = Field(default=1.15, ge=0.5, le=2.0)
    voice: str
    beat_gap_ms: int = Field(default=250, ge=0)
    lead_in_ms: int = Field(default=300, ge=0)
    tail_ms: int = Field(default=700, ge=0)
    align_fallback: bool = True
    sample_rate: int = Field(default=48000, gt=0)
    @model_validator(mode="before")
    @classmethod
    def migrate_saved_voice(cls, value: Any) -> Any:
        if not isinstance(value, dict):return value
        value=dict(value)
        # Discard retired speech settings when opening older saved jobs.
        for key in ("backend","model","cache_dir","kokoro_path","kokoro_voice","rate","pitch","volume"):
            value.pop(key,None)
        if not str(value.get("model_path","")).endswith(".onnx") or "northern_english_male" in str(value.get("model_path","")):
            value.pop("model_path",None)
        value["voice"]="p237"
        return value
class Style(Strict):
    auto_pick: bool = False
    default_profile: str = ""
    active: str
class Platforms(Strict):
    enabled: list[str]
    mode: str
class Schedule(Strict):
    videos_per_run: int = Field(default=1,ge=0)
    catchup_hours: float = Field(default=3,ge=0)
    weekdays: list[int] = Field(default_factory=lambda:list(range(7)))
    enabled: bool
    time: str
class Review(Strict):
    required: bool
class Download(Strict):
    max_duration_sec: int = Field(default=600, gt=0)
    max_filesize_mb: int = Field(default=500, gt=0)
    cookies_from_browser: str = ""
    cookies_file: str = ""
    format: str = "bv*[height<=1080]+ba/b[height<=1080]/b"
    retries: int = Field(default=3, ge=0)
    socket_timeout_sec: int = Field(default=30, gt=0)
class Transcribe(Strict):
    model: str = "auto"
    gpu_model: str = "medium"
    cpu_model: str = "small"
    device: Literal["auto", "cuda", "cpu"] = "auto"
    compute_type: str = "auto"
    language: str = ""
    vad_filter: bool = True
    beam_size: int = Field(default=5, gt=0)
class Understand(Strict):
    sample_every_sec: float = Field(default=2.0, gt=0)
    scene_threshold: float = Field(default=0.30, ge=0, le=1)
    max_frames: int = Field(default=36, ge=2)
    sheet_cols: int = Field(default=3, gt=0)
    sheet_rows: int = Field(default=2, gt=0)
    max_key_frames: int = Field(default=12, ge=0)
    require_gta: bool = True
class Cleanup(Strict):
    keep_job_days: int = Field(default=30,ge=0)
    keep_source_days: int = Field(default=7, ge=0)
class Factcheck(Strict):
    enabled: bool = True
    use_search: bool = True
    allow_unverified_high_confidence: bool = True
    min_usable_claims: int = Field(default=3, ge=0)
    min_usable_claims_by_style: dict[str, int] = Field(default_factory=dict)
    max_claims: int = Field(default=12, gt=0)
class Script(Strict):
    words_per_second: float = Field(default=2.6, gt=0)
    tolerance: float = Field(default=0.15, ge=0, lt=1)
    repair_attempts: int = Field(default=3, ge=0, le=5)
    allow_longer_by_style: list[str] = Field(default_factory=lambda: ["car-guide"])
    min_tips: int = Field(default=3, ge=1)
    min_tips_by_style: dict[str, int] = Field(default_factory=dict)
    max_tips: int = Field(default=5, ge=1)
    max_hook_words: int = Field(default=12, gt=0)
    banned_openers: list[str] = Field(default_factory=lambda: ["hey","hi","hello","what's up","whats up","welcome","guys","so today","in this video","today i","today we"])
    max_shared_run: int = Field(default=4, ge=0)
class ScenePlan(Strict):
    min_scenes: int = Field(default=5, gt=0)
    max_scenes: int = Field(default=12, gt=0)
    max_scene_sec: float = Field(default=8, gt=0)
    max_scene_sec_by_style: dict[str,float] = Field(default_factory=lambda: {"car-guide":12})
    min_scene_sec: float = Field(default=1.5, gt=0)
    max_text_items: int = Field(default=3, ge=0)
    max_text_words: int = Field(default=4, gt=0)
    banned_prompt_terms: list[str] = Field(default_factory=lambda: ["logo","watermark","rockstar","screenshot","trademark","brand name","exact copy"])
class Images(Strict):
    model: str = ""
    steps: int = Field(default=25, gt=0)
    guidance: float = 6.5
    gen_vertical: tuple[int, int] = (768,1344)
    gen_landscape: tuple[int, int] = (1344,768)
    device: Literal["auto","cuda","mps","cpu"] = "auto"
    dtype: Literal["auto","float16","float32"] = "auto"
    cpu_offload: Literal["auto","true","false"] = "auto"
    hf_cache: str = "data/cache/hf"
    negative_extra: str = ""
    strength_low: float = Field(default=0.80, ge=0, le=1)
    strength_medium: float = Field(default=0.65, ge=0, le=1)
    strength_step: float = Field(default=0.05, ge=0)
    strength_max: float = Field(default=0.92, ge=0, le=1)
    min_dhash_distance: int = Field(default=12, ge=0, le=64)
    max_restyle_attempts: int = Field(default=3, gt=0)
    allow_key_frame_restyle: bool = True
    source_prompt_prefix: dict[str,str] = Field(default_factory=dict)
    depth: bool = True
    depth_model: str = ""
    layers: bool = True
    fg_min_area: float = Field(default=0.03, ge=0, le=1)
    fg_max_area: float = Field(default=0.70, ge=0, le=1)
    seed_mode: Literal["job_scene","random"] = "job_scene"
    timeout_sec: int = Field(default=300, gt=0)
    max_per_video: int = Field(default=12, ge=0)
class AudioAsset(Strict):
    enabled: bool = True
    volume_db: float
class Render(Strict):
    gl: str = "angle"
    fallback_gl: str = "swangle"
    concurrency: Literal["auto"] | int = "auto"
    crf: int = Field(default=18,ge=0,le=51)
    timeout_sec: int = Field(default=1800,gt=0)
    preview_scale: float = Field(default=0.5,gt=0,le=1)
    depth_segments: tuple[int,int] = (96,170)
    keep_public: bool = False
class Audio(Strict):
    music_avoid_repeat_last: int = Field(default=3,ge=0)
    music_analyze_on_add: bool = True
    target_lufs: float = -14
    true_peak: float = -1.5
    duck_db: float = -14
    music_fade_in_ms: int = Field(default=500, ge=0)
    music_fade_out_ms: int = Field(default=1200, ge=0)
    sample_rate: int = Field(default=48000, gt=0)
    aac_kbps: int = Field(default=192, gt=0)
class QC(Strict):
    loudness_tolerance_lu: float = Field(default=2, ge=0)
    loudness_fail_lu: float = Field(default=4, ge=0)
    max_true_peak_db: float = -1
    silence_warn_sec: float = Field(default=1.2, gt=0)
    black_min_sec: float = Field(default=.3, gt=0)
    freeze_min_sec: float = Field(default=2, gt=0)
    max_first_word_ms: int = Field(default=1000, ge=0)
    min_seconds: float = Field(default=8, ge=0)
    auto_gain_fix: bool = True
class Feedback(Strict):
    rate_step: int = 8
    rate_min: int = -50
    rate_max: int = 50
    pitch_step_hz: int = 2
    pitch_min_hz: int = -20
    pitch_max_hz: int = 20
    volume_step_db: float = 3
    music_min_db: float = -60
    music_max_db: float = 0
    max_actions: int = Field(default=6, gt=0)
    max_rules: int = Field(default=40, gt=0)
    rule_max_chars: int = Field(default=200, gt=0)
class StyleFrom(Strict):
    max_frames: int = Field(default=8, gt=0)
    scene_threshold: float = Field(default=.3, ge=0, le=1)
    max_seconds: int = Field(default=120, gt=0)
class Redo(Strict):
    through: str = 'qc'
class Bot(Strict):
    enabled: bool = True
    machine_name: str = ''
    notify_start: bool = True
    max_upload_mb: int = Field(default=20,gt=0)
    send_video_max_mb: int = Field(default=48,gt=0)
    poll_timeout_sec: int = Field(default=30,gt=0)
    update_check_hours: float = Field(default=6,gt=0)
class DiscoveryConfig(Strict):
    enabled: bool = True
    keywords: list[str] = Field(default_factory=lambda:['gta','grand theft auto'])
    exclude: list[str] = Field(default_factory=lambda:['mod menu','cheat engine','hack','giveaway'])
    max_age_days: int = Field(default=7,ge=0)
    min_views: int = Field(default=0,ge=0)
    top_n: int = Field(default=10,gt=0)
    use_llm_pick: bool = True
    per_source_limit: int = Field(default=8,gt=0)
class Packaging(Strict):
    add_disclosure: bool = True
    disclosure_line: str = 'Made with AI voiceover and AI-generated visuals.'
    credit_source: bool = True
class YouTube(Strict):
    category_id: str = '20'
    contains_synthetic_media: bool = True
    notify_subscribers: bool = False
class PublishModes(Strict):
    youtube: Literal['export','api_private','api_draft','api_public'] = 'export'
    facebook: Literal['export','api_private','api_draft','api_public'] = 'export'
    instagram: Literal['export','api_private','api_draft','api_public'] = 'export'
    tiktok: Literal['export','api_private','api_draft','api_public'] = 'export'
class Publish(Strict):
    meta_api_version: str = "v27.0"
    modes: PublishModes = Field(default_factory=PublishModes)
    allow_public: bool = False
    youtube: YouTube = Field(default_factory=YouTube)
class Media(Strict):
    max_images_per_job: int = Field(default=40,gt=0)
    max_image_mb: float = Field(default=10,gt=0)
    frame_candidates_per_second: float = Field(default=2,gt=0)
    frame_default_count: int = Field(default=8,gt=0)
    as_is_requires_own_flag: bool = True
    blur_fill_crop_limit: float = Field(default=.35,ge=0,le=1)
class Dashboard(Strict):
    notifications: bool = False
    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = Field(default=8765,ge=1,le=65535)
    max_upload_mb: float = Field(default=1024,gt=0)
    sse_poll_ms: int = Field(default=300,ge=10)
    sse_heartbeat_sec: float = Field(default=15,gt=0)
    terminal_ring_lines: int = Field(default=2000,ge=1)
    terminal_max_mb: float = Field(default=50,gt=0)
    open_browser_on_start: bool = False
class Activity(Strict):
    messages_file: str = "config/activity_messages.json"
    heartbeat_after_sec: float = Field(default=15,gt=0)
    progress_min_interval_ms: int = Field(default=500,ge=0)
    stage_weights: dict[str,float] = Field(default_factory=lambda:dict(zip("ingest transcribe understand research_factcheck script scene_plan voice visuals render qc packaging review_gate publish".split(),[3,4,4,3,4,3,5,25,30,5,3,0,3])))
class Recovery(Strict):
    enabled: bool = True
    max_attempts_per_stage: int = Field(default=5,ge=0,le=20)
    max_attempts_per_job: int = Field(default=20,ge=0,le=100)

class Config(Strict):
    @model_validator(mode='before')
    @classmethod
    def migrate_saved_speech(cls, value: Any) -> Any:
        if isinstance(value,dict):
            value=dict(value)
            if isinstance(value.get('providers'),dict):
                providers=dict(value['providers'])
                if providers.get('tts') not in {None,'fake','local'}:providers['tts']='local'
                value['providers']=providers
            if isinstance(value.get('tts'),dict):
                from guideforge.providers.tts.local import migrate_voice
                tts=dict(value['tts']);tts['voice']=migrate_voice(tts.get('voice',''))
                value['tts']=tts
        return value

    recovery: Recovery = Field(default_factory=Recovery)
    dashboard: Dashboard = Field(default_factory=Dashboard)
    activity: Activity = Field(default_factory=Activity)
    media: Media = Field(default_factory=Media)
    bot: Bot = Field(default_factory=Bot)
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    packaging: Packaging = Field(default_factory=Packaging)
    publish: Publish = Field(default_factory=Publish)
    audio: Audio = Field(default_factory=Audio)
    qc: QC = Field(default_factory=QC)
    feedback: Feedback = Field(default_factory=Feedback)
    stylefrom: StyleFrom = Field(default_factory=StyleFrom)
    redo: Redo = Field(default_factory=Redo)
    render: Render = Field(default_factory=Render)
    images: Images = Field(default_factory=Images)
    music: AudioAsset = Field(default_factory=lambda: AudioAsset(volume_db=-22))
    sfx: AudioAsset = Field(default_factory=lambda: AudioAsset(volume_db=-10))
    app: App
    video: Video
    llm: LLM
    limits: Limits
    providers: Providers
    tts: TTS
    style: Style
    platforms: Platforms
    schedule: Schedule
    review: Review
    download: Download = Field(default_factory=Download)
    transcribe: Transcribe = Field(default_factory=Transcribe)
    understand: Understand = Field(default_factory=Understand)
    cleanup: Cleanup = Field(default_factory=Cleanup)
    factcheck: Factcheck = Field(default_factory=Factcheck)
    script: Script = Field(default_factory=Script)
    scene_plan: ScenePlan = Field(default_factory=ScenePlan)

def merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        result[key] = merge(result[key], value) if isinstance(value, dict) and isinstance(result.get(key), dict) else value
    return result

def load_config(root: Path | None = None, overrides: dict[str, Any] | None = None) -> Config:
    root = root or repo_root()
    load_dotenv(root / ".env", encoding="utf-8")
    try:
        result = json.loads((root / "config/default.json").read_text(encoding="utf-8"))
        local = root / "config/local.json"
        if local.exists():
            result = merge(result, json.loads(local.read_text(encoding="utf-8")))
        env: dict[str, Any] = {}
        for key, value in os.environ.items():
            if key.startswith("GUIDEFORGE__"):
                parts = key[len("GUIDEFORGE__"):].lower().split("__")
                cursor = env
                for part in parts[:-1]:
                    cursor = cursor.setdefault(part, {})
                existing: Any = result
                for part in parts:
                    existing = existing.get(part) if isinstance(existing, dict) else None
                try:
                    parsed = value if isinstance(existing, str) else json.loads(value)
                except json.JSONDecodeError:
                    parsed = value
                cursor[parts[-1]] = parsed
        merged=merge(merge(result, env), overrides or {})
        from guideforge.providers.tts.local import migrate_voice
        if merged.get('providers',{}).get('tts') not in {'fake','local'}:
            merged['providers']['tts']='local'
        merged['tts']['voice']=migrate_voice(merged['tts'].get('voice',''))
        return Config.model_validate(merged)
    except (ValidationError, ValueError, OSError, TypeError) as exc:
        raise ConfigError(f"Invalid configuration: {exc}") from exc

@lru_cache(maxsize=1)
def get_config() -> Config:
    return load_config()

def config_snapshot(config: Config | None = None) -> dict[str, Any]:
    return (config or get_config()).model_dump()

def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: "***" if any(s in k.lower() for s in ("token", "secret", "api_key", "password")) else redact(v) for k,v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        for key, secret in os.environ.items():
            if secret and len(secret) >= 4 and any(s in key.lower() for s in ("token", "secret", "api_key", "password")):
                value = value.replace(secret, "***")
    return value

class PlatformSpec(Strict):
    enabled: bool
    notes: str
    title_max: int | None = None
    description_max: int | None = None
    tags_total_chars_max: int | None = None
    hashtags_max: int
    vertical_max_seconds: int | None = None
    max_seconds: int | None = None
    caption_max: int | None = None

def get_platform_specs(root: Path | None = None) -> dict[str, dict[str, Any]]:
    data = json.loads(((root or repo_root()) / "config/platforms.json").read_text(encoding="utf-8"))
    local=(root or repo_root())/'config/local_platforms.json'
    if local.is_file():data=merge(data,json.loads(local.read_text(encoding='utf-8')))
    return {name: PlatformSpec.model_validate(spec).model_dump(exclude_none=True) for name,spec in data.items()}
