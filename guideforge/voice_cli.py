"""Edge voice discovery, previews and profile voice selection."""
import asyncio
from pathlib import Path
from typing import Any
from rich.console import Console
from rich.table import Table
from guideforge.config import Config
from guideforge.paths import ensure_data,sanitize_name
from guideforge.providers.tts.edge_tts import EdgeTTS,list_edge_voices
from guideforge.styles import set_voice


def voices_command(args: Any, config: Config, console: Console) -> int:
    if args.action=='set':
        console.print(str(set_voice(args.voice,args.style)))
        return 0
    if args.action=='preview':
        path=ensure_data(config)/'previews'/f'voice_{sanitize_name(args.voice)}.wav'
        result=EdgeTTS(config=config).synthesize(args.text,path,voice=args.voice,rate=args.rate,pitch=args.pitch,volume=config.tts.volume)
        console.print(f'{path} ({result.duration_ms/1000:.3f} seconds)')
        return 0
    if args.action=='list':
        try:voices=asyncio.run(list_edge_voices())
        except Exception as exc:
            console.print(f'Cannot list Edge voices while offline or unavailable: {exc}')
            return 1
        table=Table('ShortName','Locale','Gender')
        for voice in voices:
            if args.lang and not voice['Locale'].lower().startswith(args.lang.lower()):continue
            if args.gender and voice['Gender']!=args.gender:continue
            table.add_row(voice['ShortName'],voice['Locale'],voice['Gender'])
        console.print(table);return 0
    console.print('Choose voices list, voices preview, or voices set')
    return 2
