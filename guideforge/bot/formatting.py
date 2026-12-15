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
/models, /models set TASK NAME, /models choices, /style (buttons), /style default NAME
Photo/album/video caption: /stylefrom NAME; screenshots describe the look only
/preview JOB [SCENE], /bg, /bg set FILE, /voice NAME, /music [FILE|MOOD], /font heading|body FILE, /assets
With a draft open, these choices apply to that video. Photos attach as scenes.
Photo captions: /restyle or /reference. Video caption: /frames [COUNT]
/media, /media remove N, /media mode N MODE, /media scene N SCENE
Upload assets with /bgadd, /musicadd MOOD, /sfxadd NAME or /fontadd captions.
/schedule, /schedule on|off, /schedule time HH:MM, /schedule now
/sources, /source add URL [STYLE], /source remove N, /source style N NAME
/search add QUERY [STYLE], /search remove N, /search style N NAME, /discover
/mychannel add URL, /mychannel remove N, /mychannel list, /mychannel sync
/dashboard, /version, /update
Nothing is published without your approval. Export is the default.'''
