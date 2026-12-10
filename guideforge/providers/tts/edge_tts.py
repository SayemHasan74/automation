"""Edge speech stream adapter with bounded calls and portable WAV output."""
import asyncio
import re
import tempfile
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config,redact
from guideforge.errors import TTSError,TransientError
from guideforge.media import tool
from guideforge.pcm import read_wave,write_wave,duration_ms,silence
from guideforge.providers.base import TTSResult,Word
from guideforge.providers.registry import register
from guideforge.subprocess_utils import run_command


def map_tts_error(error: Exception) -> TTSError | TransientError:
    message=str(error);kind=type(error).__name__.lower();lower=message.lower()
    if '403' in lower or 'handshake' in lower or 'handshake' in kind:
        return TTSError("Edge TTS refused the request. Check that this computer's clock is correct (sync it in system settings) and update the package: pip install -U edge-tts")
    if isinstance(error,(TimeoutError,ConnectionError,OSError)) or any(term in lower+kind for term in ('network','websocket','timeout','connection','noaudio','no audio','clienterror','serviceunavailable')):
        return TransientError('Edge TTS network failure: '+str(redact(message)))
    return TTSError('Edge TTS failed: '+str(redact(message)))


def collect_chunks(chunks: list[dict[str,Any]]) -> tuple[bytes,list[Word]]:
    audio=bytearray();words=[]
    for chunk in chunks:
        if chunk['type']=='audio': audio.extend(chunk['data'])
        elif chunk['type']=='WordBoundary':
            start=round(chunk['offset']/10000)
            words.append(Word(chunk['text'],start,start+round(chunk['duration']/10000)))
    return bytes(audio),words


def split_text(text: str, maximum: int = 2000) -> list[str]:
    pieces=[];current=''
    for sentence in re.split(r'(?<=[.!?])\s+',text):
        while len(sentence)>maximum:
            if current:pieces.append(current);current=''
            split=sentence.rfind(' ',0,maximum+1)
            split=split if split>0 else maximum
            pieces.append(sentence[:split]);sentence=sentence[split:].lstrip()
        if current and len(current)+1+len(sentence)>maximum: pieces.append(current);current=''
        current=(current+' '+sentence).strip()
    if current:pieces.append(current)
    return pieces


async def stream_audio(text: str, voice: str, rate: str, pitch: str, volume: str) -> tuple[bytes,list[Word]]:
    import edge_tts
    try:
        communicate=edge_tts.Communicate(text,voice,rate=rate,pitch=pitch,volume=volume,boundary='WordBoundary')
    except TypeError as exc:
        if 'boundary' not in str(exc):raise
        communicate=edge_tts.Communicate(text,voice,rate=rate,pitch=pitch,volume=volume)
    async def collect() -> tuple[bytes,list[Word]]:
        chunks=[chunk async for chunk in communicate.stream()]
        return collect_chunks(chunks)
    return await asyncio.wait_for(collect(),timeout=60)


@register('tts','edge_tts')
class EdgeTTS:
    def __init__(self, *, config: Config | None = None) -> None:
        self.config=config or get_config()

    def synthesize(self, text: str, out_path: Path, *, voice: str, rate: str, pitch: str, volume: str = '+0%') -> TTSResult:
        chunks=split_text(text)
        if not chunks: raise TTSError('Cannot synthesize empty narration')
        out_path.parent.mkdir(parents=True,exist_ok=True)
        output=bytearray();all_words=[];sample_rate=self.config.tts.sample_rate
        with tempfile.TemporaryDirectory(prefix='edge_',dir=out_path.parent) as temporary:
            folder=Path(temporary)
            for index,chunk in enumerate(chunks):
                try:
                    audio,words=asyncio.run(stream_audio(chunk,voice,rate,pitch,volume))
                except Exception as exc:
                    raise map_tts_error(exc) from exc
                if not audio: raise TransientError('Edge TTS returned no audio')
                mp3=folder/f'part_{index}.mp3';wav=folder/f'part_{index}.wav'
                mp3.write_bytes(audio)
                run_command([tool('ffmpeg'),'-y','-i',str(mp3),'-ac','1','-ar',str(sample_rate),'-c:a','pcm_s16le',str(wav)],timeout=60)
                frames,actual_rate=read_wave(wav)
                if actual_rate!=sample_rate:raise TTSError('Unexpected Edge WAV sample rate')
                if index:output.extend(silence(150,sample_rate))
                offset=duration_ms(output,sample_rate)
                all_words.extend(Word(word.word,offset+word.start_ms,offset+word.end_ms) for word in words)
                output.extend(frames)
        write_wave(out_path,bytes(output),sample_rate)
        return TTSResult(out_path,all_words,duration_ms(output,sample_rate))


async def list_edge_voices() -> list[dict[str,Any]]:
    import edge_tts
    return await asyncio.wait_for(edge_tts.list_voices(),timeout=60)
