"""Pronunciation-aware word alignment with deterministic gap interpolation."""
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from guideforge.providers.base import Word


def normalize_token(text: str) -> str:
    return ''.join(c for c in text.lower() if c.isalnum())


def expand_pronunciation(text: str, mapping: dict[str,str]) -> tuple[str,list[tuple[str,int]]]:
    spans=list(re.finditer(r'\S+',text));out=[];expected=[];cursor=0
    keys=sorted((key for key in mapping if key),key=len,reverse=True)
    patterns=[(key,re.compile(r'(?<!\w)'+r'\s+'.join(re.escape(w) for w in key.split())+r'(?!\w)',0 if key.isupper() else re.I)) for key in keys]
    replacements=[];position=0
    while position<len(text):
        matches=[(match.start(),-len(match.group()),key,match) for key,pattern in patterns if (match:=pattern.search(text,position)) is not None]
        if not matches: break
        _,_,key,match=min(matches,key=lambda item:(item[0],item[1]))
        replacements.append((match.start(),match.end(),mapping[key],key));position=match.end()
    segments=[]
    for start,end,replacement,key in replacements:
        if start>cursor: segments.append((text[cursor:start],cursor,None))
        segments.append((replacement,start,(end,key)))
        cursor=end
    if cursor<len(text): segments.append((text[cursor:],cursor,None))
    if not replacements: segments=[(text,0,None)]
    spoken=''.join(segment[0] for segment in segments)
    # Track each replacement token's original word; retain punctuation by tokenizing the completed output.
    char_owners=[]
    for segment,start,info in segments:
        indices=[i for i,span in enumerate(spans) if span.start()<(info[0] if info else start+len(segment)) and span.end()>start]
        if info:
            tokens=list(re.finditer(r'\S+',segment));owners=[];offset=0
            source_words=info[1].split()
            for i,source in enumerate(source_words):
                remaining=len(tokens)-offset
                allocation=len(mapping.get(source,source).split()) if i<len(source_words)-1 else remaining
                allocation=max(0,min(allocation,remaining-max(0,len(source_words)-i-1)))
                owners.extend([indices[min(i,len(indices)-1)] if indices else 0]*allocation);offset+=allocation
            owners.extend([indices[-1] if indices else 0]*(len(tokens)-len(owners)))
            per_char=[indices[0] if indices else 0]*len(segment)
            for token,owner in zip(tokens,owners):
                for j in range(token.start(),token.end()):per_char[j]=owner
            char_owners.extend(per_char)
        else:
            for j in range(len(segment)):
                actual=start+j
                char_owners.append(next((i for i,span in enumerate(spans) if span.start()<=actual<span.end()),indices[0] if indices else 0))
    for token in re.finditer(r'\S+',spoken):
        expected.append((token.group(),char_owners[token.start()] if char_owners else 0))
    return spoken,expected


def match_coverage(expected: list[tuple[str,int]], timed: list[Word]) -> float:
    if not expected: return 1.0
    matcher=SequenceMatcher(None,[normalize_token(w) for w,_ in expected],[normalize_token(w.word) for w in timed],autojunk=False)
    return sum(block.size for block in matcher.get_matching_blocks())/len(expected)


def align_words(expected: list[tuple[str,int]], timed: list[Word], duration_ms: int | None = None) -> list[Word]:
    if not expected: return []
    duration=duration_ms if duration_ms is not None else max((word.end_ms for word in timed),default=len(expected)*350)
    if duration<len(expected): raise ValueError('Audio duration is too short to allocate one millisecond per token')
    matcher=SequenceMatcher(None,[normalize_token(w) for w,_ in expected],[normalize_token(w.word) for w in timed],autojunk=False)
    slots: list[tuple[int,int] | None]=[None]*len(expected)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            word=timed[block.b+offset];slots[block.a+offset]=(word.start_ms,word.end_ms)
    i=0
    while i<len(slots):
        if slots[i] is not None: i+=1;continue
        end=i
        while end<len(slots) and slots[end] is None:end+=1
        left=slots[i-1][1] if i else 0
        right=slots[end][0] if end<len(slots) else duration
        width=max(0,right-left)/(end-i)
        for index in range(i,end): slots[index]=(round(left+(index-i)*width),round(left+(index-i+1)*width))
        i=end
    result=[];previous=0
    for i,(token,_) in enumerate(expected):
        start,end=slots[i]
        start=max(previous,min(start,duration-(len(expected)-i)))
        end=max(start+1,min(end,duration-(len(expected)-i-1)))
        result.append(Word(token,start,end));previous=end
    return result


def to_script_words(expected: list[tuple[str,int]], aligned_tokens: list[Word], script_words: list[str]) -> list[dict[str,Any]]:
    result=[]
    total=max((word.end_ms for word in aligned_tokens),default=len(script_words)*350)
    for index,text in enumerate(script_words):
        tokens=[timed for (_,owner),timed in zip(expected,aligned_tokens) if owner==index]
        start=tokens[0].start_ms if tokens else round(index*total/max(1,len(script_words)))
        end=tokens[-1].end_ms if tokens else round((index+1)*total/max(1,len(script_words)))
        result.append({'word':text,'start_ms':start,'end_ms':end})
    previous=0
    for i,word in enumerate(result):
        word['start_ms']=max(previous,min(word['start_ms'],total-(len(result)-i)))
        word['end_ms']=max(word['start_ms']+1,min(word['end_ms'],total-(len(result)-i-1)))
        previous=word['end_ms']
    return result


def whisper_words(audio_path: Path, language: str | None = None, *, transcriber: Any = None) -> list[Word]:
    if transcriber is None:
        from guideforge.config import get_config
        from guideforge.providers.registry import get_provider
        config=get_config()
        kwargs={'config':config} if config.providers.transcribe=='faster_whisper' else {}
        transcriber=get_provider('transcribe',config.providers.transcribe,**kwargs)
    return transcriber.transcribe(audio_path,language).words
