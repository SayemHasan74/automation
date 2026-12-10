"""A local subprocess fixture, never a real Codex or network client."""
from __future__ import annotations
import json
import multiprocessing
import os
import sys
import time
from pathlib import Path
from typing import Any


def child_marker(path: str) -> None:
    time.sleep(float(os.environ.get("STUB_CODEX_CHILD_DELAY", "3")))
    Path(path).write_text("child survived",encoding="utf-8")


def main() -> int:
    args = sys.argv[1:]
    record_path = Path(os.environ["STUB_CODEX_RECORD"])
    records = [json.loads(line) for line in record_path.read_text(encoding="utf-8").splitlines()] if record_path.exists() else []
    is_exec = "exec" in args
    ordinal = sum(r["command"]=="exec" for r in records)
    stdin = sys.stdin.read()
    record: dict[str,Any] = {"argv":args,"stdin":stdin,"cwd":str(Path.cwd()),"command":"exec" if is_exec else "login" if "login" in args else "help","api_key":os.environ.get("CODEX_API_KEY"),"pid":os.getpid()}
    if "--output-schema" in args:
        path = Path(args[args.index("--output-schema")+1])
        record["schema"] = json.loads(path.read_text(encoding="utf-8"))
    images=[]
    if "-i" in args:
        from PIL import Image
        for i,arg in enumerate(args):
            if arg=="-i":
                path=Path(args[i+1])
                with Image.open(path) as image:
                    images.append({"path":str(path),"width":image.width,"height":image.height,"format":image.format})
    record["images"]=images
    child=None
    if is_exec and os.environ.get("STUB_CODEX_CHILD_MARKER"):
        child=multiprocessing.Process(target=child_marker,args=(os.environ["STUB_CODEX_CHILD_MARKER"],))
        child.start()
        record["child_pid"]=child.pid
    record_path.parent.mkdir(parents=True,exist_ok=True)
    with record_path.open("a",encoding="utf-8") as stream:
        stream.write(json.dumps(record)+"\n")
    if not is_exec:
        if "login" in args:
            print("Not logged in" if os.environ.get("STUB_CODEX_LOGGED_OUT") else "Logged in using ChatGPT")
            return 1 if os.environ.get("STUB_CODEX_LOGGED_OUT") else 0
        print("--search" if not os.environ.get("STUB_CODEX_NO_SEARCH") else "No search available")
        return 0
    sleeps=json.loads(os.environ.get("STUB_CODEX_SLEEPS","[]"))
    duration=sleeps[min(ordinal,len(sleeps)-1)] if sleeps else float(os.environ.get("STUB_CODEX_SLEEP","0"))
    time.sleep(duration)
    replies=json.loads(os.environ.get("STUB_CODEX_RESPONSES","[]"))
    response=replies[min(ordinal,len(replies)-1)] if replies else os.environ.get("STUB_CODEX_RESPONSE",'{"ok":true,"word":"guideforge"}')
    if "-o" in args:
        Path(args[args.index("-o")+1]).write_text(response,encoding="utf-8")
    image_mode=os.environ.get("STUB_CODEX_IMAGE", "")
    if image_mode and image_mode!="missing":
        from PIL import Image
        import math
        width,height=(128,192) if image_mode=="tiny" else (512,768)
        image=Image.new("RGB",(width,height),"black")
        if image_mode!="flat":
            image.putdata([(x%256,y%256,(x+y)%256) for y in range(height) for x in range(width)])
        destination=Path.cwd()/"out.png"
        if image_mode=="generated":
            destination=Path(os.environ["CODEX_HOME"])/"generated_images"/f"image_{ordinal}.png"
            destination.parent.mkdir(parents=True,exist_ok=True)
        image.save(destination)
    sys.stderr.write(os.environ.get("STUB_CODEX_STDERR",""))
    if child:
        child.join()
    return int(os.environ.get("STUB_CODEX_EXIT","0"))


if __name__=="__main__":
    raise SystemExit(main())
