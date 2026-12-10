"""Plain owner-facing text and Telegram-size splitting."""


def split_text(text: str,limit: int = 3900) -> list[str]:
    # UTF-16 units are conservative for Telegram, including emoji outside the BMP.
    chunks=[];chunk='';size=0
    for char in text:
        width=2 if ord(char)>0xFFFF else 1
        if size+width>limit:chunks.append(chunk);chunk='';size=0
        chunk+=char;size+=width
    if chunk or not chunks:chunks.append(chunk)
    return chunks


def review_text(job: str,duration: float,qc: str,warnings: list[str],hook: str,title: str) -> str:
    return f'Ready for your review: {job}\nDuration: {duration:.1f}s; QC: {qc}\nHook: {hook}\nYouTube title: {title}\n'+'\n'.join('Warning: '+w for w in warnings[:6])

HELP='''GuideForge commands:
Send a link to save an idea. /make LINK [notes] makes a video.
/ideas, /dismiss N, /status, /queue, /stop, /pause, /resume, /limits
/new, /notes TEXT, /script TEXT, /style NAME, /jobmodel NAME, /draft, /go, /dropdraft
/redo JOB feedback, /cancelredo, /remember RULE, /versions JOB, /use JOB STAGE VERSION
/models, /models set TASK NAME, /models choices, /style default NAME, /stylefrom LINK
/preview JOB [SCENE], /bg, /bg set FILE, /font heading|body FILE, /assets
Upload assets with /bgadd, /musicadd MOOD, /sfxadd NAME or /fontadd captions.
/schedule, /schedule on|off, /schedule time HH:MM, /schedule now
/sources, /source add URL, /source remove N, /search add QUERY, /search remove N, /discover
/version, /update
Nothing is published without your approval. Export is the default.'''
