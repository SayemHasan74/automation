"""Local speech generation, piece cache, recovery and script word alignment."""
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any
import numpy as np
from guideforge.config import get_config
from guideforge.paths import repo_root
from guideforge.providers.base import TTSResult,Word
from guideforge.providers.tts.backends import LocalBackend
from guideforge.pcm import read_wave,write_wave,duration_ms,trim_wave,silence
from guideforge.align import align_words,normalize_token
from guideforge.platform_utils import atomic_text
from guideforge.errors import TTSError


def migrate_voice(value: str) -> str:
    """Map saved voice selections to the installed Piper narrator."""
    return 'p237'


def sentences(text: str) -> list[tuple[str,bool]]:
    """Split at sentence ends, protecting abbreviations, decimal points and quotes."""
    protected=re.sub(r'\b(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc|e\.g|i\.e)\.',lambda m:m[0].replace('.', '\u2024'),text,flags=re.I)
    result=[]
    for paragraph in re.split(r'\n\s*\n',protected):
        parts=re.split(r'(?<=[.!?])\s+(?=[A-Z"“])|(?<=[.!?]["”])\s+',paragraph.strip())
        for i,part in enumerate(parts):
            if part:result.append((part.replace('\u2024','.'),i==len(parts)-1))
    return result


def groups(text: str, mode: str, maximum: int) -> list[tuple[str,bool]]:
    if mode=='single_call':return [(text,False)]
    result=[];pending=''
    for sentence,paragraph_end in sentences(text):
        if pending and len(pending)+len(sentence)+1>maximum:result.append((pending,False));pending=''
        pending=(pending+' '+sentence).strip()
        if paragraph_end:result.append((pending,True));pending=''
    if pending:result.append((pending,False))
    return result


def split_for_recovery(text: str) -> tuple[str,str] | None:
    """Split a long failed utterance near a natural boundary without changing words."""
    words=text.split()
    if len(words)<8:return None
    candidates=range(3,len(words)-2)
    boundary=min(candidates,key=lambda i:(0 if words[i-1].endswith((',', ';', ':', '.', '!', '?')) else 1,abs(i-len(words)/2)))
    return ' '.join(words[:boundary]),' '.join(words[boundary:])


class LocalTTS:
    def __init__(self, *, config: Any = None, root: Path | None = None, logger: Any = None) -> None:
        self.config=config or get_config();self.root=root or repo_root();self.backend=LocalBackend(self.config,self.root)
        self.logger=logger or logging.getLogger('guideforge.app');self.warnings: list[str]=[];self.transcriber: Any=None;self.prepared: dict[str,tuple[bytes,list[Word]]]={}

    def report(self,text: str) -> None:
        self.warnings.append(text);self.logger.warning(text)
        from guideforge.activity import current,emit
        try:emit(current().job_id,'tts_piece',message=text,stage='voice')
        except (AttributeError,TypeError):pass

    def check(self,path: Path,text: str) -> tuple[list[Word],bool]:
        if self.transcriber is None:
            from faster_whisper import WhisperModel
            from guideforge.providers.transcribe.faster_whisper import selection
            name,device,compute=selection(self.config)
            self.transcriber=WhisperModel(name,device=device,compute_type=compute,download_root=str(self.root/self.config.app.data_dir/'cache/whisper'),local_files_only=True)
        segments,_=self.transcriber.transcribe(str(path),language='en',word_timestamps=True)
        words=[Word(w.word.strip(),round(w.start*1000),round(w.end*1000)) for segment in segments for w in (segment.words or [])]
        if not words:self.report('No transcription words returned for generated speech')
        from difflib import SequenceMatcher
        expected=text.split()
        def comparable(tokens: list[str]) -> list[str]:
            from num2words import num2words
            result=[]
            for token in tokens:
                numeric=re.fullmatch(r'[$£]?([0-9,]+(?:\.\d+)?)([%]?)',token.strip('.,!?'))
                if numeric:
                    value=numeric[1].replace(',','')
                    token=num2words(float(value) if '.' in value else int(value))+(' percent' if numeric[2] else '')
                result.extend(normalize_token(w) for w in token.replace('-',' ').split() if normalize_token(w))
            # Recognizers commonly spell initialisms as separate letters and
            # expand conversational contractions.
            normalized=[]
            i=0
            while i<len(result):
                end=i
                while end<len(result) and len(result[end])==1:end+=1
                if end-i>=2:
                    normalized.append(''.join(result[i:end]));i=end
                else:
                    normalized.append(result[i]);i+=1
            import unicodedata
            normalized=[''.join(c for c in unicodedata.normalize('NFKD',word) if not unicodedata.combining(c)) for word in normalized]
            for i in range(1,len(normalized)):
                if normalized[i-1]=='gta' and normalized[i] in {'v','vi'}:
                    normalized[i]={'v':'five','vi':'six'}[normalized[i]]
            expansions={'gonna':['going','to'],'im':['i','am'],'ive':['i','have'],'youre':['you','are'],'its':['it','is']}
            return [part for token in normalized for part in expansions.get(token,[token])]
        a=comparable(expected);b=comparable([w.word for w in words])
        from difflib import get_close_matches
        # Speech recognition can spell proper names differently. Match close
        # spellings while retaining the original word timings for alignment.
        vocabulary=set(a)
        b=[token if token in vocabulary else (get_close_matches(token,vocabulary,n=1,cutoff=.84) or [token])[0] for token in b]
        matched=sum(x.size for x in SequenceMatcher(None,a,b,autojunk=False).get_matching_blocks())
        frames,sr=read_wave(path);samples=np.frombuffer(frames,dtype='<i2').astype(float)/32768
        audible=bool(len(samples) and np.max(np.abs(samples))>.001)
        tail=not a or bool(b) and a[-1]==b[-1]
        coverage=matched/max(1,len(a))
        similarity=SequenceMatcher(None,''.join(a),''.join(b),autojunk=False).ratio()
        good=audible and bool(b) and (coverage>=.90 or similarity>=.92) and tail
        if not good:
            self.report(f'Speech check: matched {matched}/{len(a)} words, final word matched={tail}, audible={audible}; expected={a!r}; heard={b!r}')
        aligned=align_words([(w,i) for i,w in enumerate(expected)],words,duration_ms=duration_ms(frames,sr))
        if matched<len(a):self.report('Some generated word timings were interpolated from neighboring words')
        return aligned,good

    def piece(self,text: str,voice: str,instruct: str, *, single: bool = False) -> tuple[bytes,list[Word]]:
        cfg=self.config.tts;folder=self.root/self.config.app.data_dir/'cache/tts-local';folder.mkdir(parents=True,exist_ok=True)
        key=hashlib.sha256(json.dumps([text,voice,instruct,self.backend.name,cfg.model_path,cfg.sample_rate,cfg.speed],ensure_ascii=False).encode('utf-8')).hexdigest()
        path=folder/(key+'.wav');meta=folder/(key+'.json')
        if path.is_file() and meta.is_file():
            try:
                saved=json.loads(meta.read_text(encoding='utf-8'))
                values=saved if isinstance(saved,list) else saved['words']
                if isinstance(saved,dict) and saved.get('fallback'):self.report('Speech piece: cached recovery')
                return read_wave(path)[0],[Word(**w) for w in values]
            except (OSError,ValueError,TypeError,KeyError):
                meta.unlink(missing_ok=True)
        from guideforge.media import tool
        from guideforge.subprocess_utils import run_command
        import soundfile as sf
        for attempt in range(3):
            fallback=attempt==2
            try:
                audio,sr=self.backend.generate(text,voice,instruct)
                # The word check verifies the ending. Add a playback tail so
                # natural speech endpoints do not fail a silence-only test.
                if len(audio):
                    audio=np.concatenate([audio,np.zeros(round(sr*.25))])
                raw=folder/(key+'.source.wav');sf.write(raw,audio,sr)
                run_command([tool('ffmpeg'),'-y','-i',str(raw),'-ac','1','-ar',str(cfg.sample_rate),'-af',f'atempo={cfg.speed}','-c:a','pcm_s16le',str(path)],timeout=120)
                raw.unlink(missing_ok=True)
                words,good=self.check(path,text)
                if not good and not fallback:raise TTSError('Generated piece missed words or ended abruptly')
                if not good:raise TTSError('Speech failed the word/end check after retries')
                frames,sample_rate=read_wave(path);frames,removed=trim_wave(frames,sample_rate)
                length=duration_ms(frames,sample_rate)
                words=[Word(w.word,max(0,w.start_ms-removed),min(length,max(1,w.end_ms-removed))) for w in words]
                write_wave(path,frames,sample_rate)
                atomic_text(meta,json.dumps({'words':[w.__dict__ for w in words],'fallback':fallback},ensure_ascii=False))
                self.report('Speech piece: '+('final retry' if fallback else 'retry' if attempt else 'normal'))
                return frames,words
            except Exception as exc:
                self.report('Speech piece recovery: '+str(exc))
                path.unlink(missing_ok=True)
                if attempt==1 and not single:
                    parts=[s for s,_ in sentences(text)]
                    if len(parts)<2:
                        split=split_for_recovery(text)
                        parts=list(split) if split else []
                    if parts:
                        self.report('Speech recovery: retrying smaller sections with the selected voice')
                        return self.join([(s,False) for s in parts],voice,instruct,pause_ms=80)
                if fallback:raise TTSError('Local speech recovery exhausted: '+str(exc)) from exc
        raise TTSError('Local speech generation failed')

    def join(self,pieces: list[tuple[str,bool]],voice: str,instruct: str, *, single: bool = False, pause_ms: int | None = None) -> tuple[bytes,list[Word]]:
        sr=self.config.tts.sample_rate;output=bytearray();words=[];previous_paragraph=False
        for text,paragraph in pieces:
            audio,timed=self.piece(text,voice,instruct,single=single)
            if output:
                # Crossfade the silence boundaries so speech itself is never overlapped.
                pause=pause_ms if pause_ms is not None else (500 if previous_paragraph else 250)
                output.extend(silence(pause,sr))
                audio=silence(20,sr)+audio
                overlap=round(.02*sr)
                left=np.frombuffer(bytes(output[-overlap*2:]),dtype='<i2').astype(float)
                right=np.frombuffer(audio[:overlap*2],dtype='<i2').astype(float)
                ramp=np.linspace(0,1,overlap)
                blended=np.clip(left*(1-ramp)+right*ramp,-32768,32767).astype('<i2').tobytes()
                output[-overlap*2:]=blended
                audio=audio[overlap*2:]
            offset=duration_ms(output,sr);output.extend(audio)
            words.extend(Word(w.word,w.start_ms+offset,w.end_ms+offset) for w in timed);previous_paragraph=paragraph
        return bytes(output),words

    def prepare_script(self, texts: list[str], folder: Path, settings: dict[str,str]) -> None:
        """Generate the whole narration, then expose unchanged beat-compatible slices."""
        result=self.synthesize('\n\n'.join(texts),folder/'continuous.wav',**settings)
        frames,sr=read_wave(result.audio_path);cursor=0;start=0
        for index,text in enumerate(texts):
            count=len(text.split());timed=result.words[cursor:cursor+count];cursor+=count
            if not timed:raise TTSError('Generated narration has no timings for a script section')
            end=round((timed[-1].end_ms+result.words[cursor].start_ms)/2) if cursor<len(result.words) else duration_ms(frames,sr)
            clip=frames[round(start*sr/1000)*2:round(end*sr/1000)*2]
            self.prepared[text]=(clip,[Word(w.word,max(0,w.start_ms-start),max(1,w.end_ms-start)) for w in timed])
            start=end

    def synthesize(self,text: str,out_path: Path, *, voice: str = 'p237',instruct: str | None = None,**legacy: Any) -> TTSResult:
        voice=migrate_voice(voice);cfg=self.config.tts
        if text in self.prepared:
            frames,words=self.prepared[text];write_wave(out_path,frames,cfg.sample_rate)
            return TTSResult(out_path,words,duration_ms(frames,cfg.sample_rate))
        frames,words=self.join(groups(text,cfg.mode,cfg.group_chars),voice,instruct or cfg.instruct)
        write_wave(out_path,frames,cfg.sample_rate)
        return TTSResult(out_path,words,duration_ms(frames,cfg.sample_rate))


def synthesize(text: str,voice: str,out_path: Path,options: dict[str,Any]) -> TTSResult:
    return LocalTTS(config=options.get('config'),root=options.get('root')).synthesize(text,out_path,voice=voice,instruct=options.get('instruct'))
