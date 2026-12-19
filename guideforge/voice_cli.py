"""Local speaker previews, model preflight and profile voice selection."""
from typing import Any
from rich.console import Console
from guideforge.config import Config
from guideforge.paths import ensure_data,sanitize_name,repo_root
from guideforge.styles import set_voice
from guideforge.providers.tts.local import LocalTTS,migrate_voice


def voices_command(args: Any, config: Config, console: Console) -> int:
    if args.action=='prepare':
        from guideforge.providers.tts.preflight import prepare
        console.print(prepare(config));return 0
    if args.action=='set':
        console.print(str(set_voice(migrate_voice(args.voice),args.style)));return 0
    if args.action=='preview':
        path=ensure_data(config)/'previews'/f'voice_{sanitize_name(args.voice)}.wav'
        result=LocalTTS(config=config).synthesize(args.text,path,voice=args.voice)
        console.print(f'{path} ({result.duration_ms/1000:.3f} seconds)');return 0
    if args.action=='list':
        console.print('p237 — VCTK English (UK)');return 0
    console.print('Choose voices list, prepare, preview, or set');return 2
