"""Only a local process fixture; never imports or invokes real Node."""
import json
import os
import sys
import time
from pathlib import Path


def main() -> int:
    if os.environ.get('STUB_NODE_STREAM'):
        import threading
        def out() -> None:
            for i in range(100):print('concurrent stdout '+str(i),flush=True)
            sys.stdout.buffer.write(b'bad utf8: \xff\n');sys.stdout.buffer.flush()
        def err() -> None:
            for i in range(100):print('concurrent stderr '+str(i),file=sys.stderr,flush=True)
        a=threading.Thread(target=out);b=threading.Thread(target=err);a.start();b.start();a.join();b.join();return 0
    args=sys.argv[1:];record=Path(os.environ['STUB_NODE_RECORD'])
    records=json.loads(record.read_text(encoding='utf-8')) if record.exists() else []
    records.append(args);record.write_text(json.dumps(records),encoding='utf-8')
    if os.environ.get('STUB_NODE_SLEEP'):time.sleep(float(os.environ['STUB_NODE_SLEEP']))
    if os.environ.get('STUB_NODE_GL_FAIL') and len(records)==1:
        print('WebGL GPU context creation failed',file=sys.stderr,flush=True);return 1
    if len(records)<=int(os.environ.get('STUB_NODE_TEXT_FAILURES','0')):
        print('opentype glyph geometry text failed',file=sys.stderr,flush=True);return 1
    if os.environ.get('STUB_NODE_ERROR'):
        print('Asset is missing: scenes/one/image.png',file=sys.stderr,flush=True);return 2
    for count in range(0,11):print(f'Rendered {count}/10',flush=True)
    if 'Video' in args:Path(args[args.index('Video')+1]).write_bytes(b'fake renderer test output')
    return 0

if __name__=='__main__':raise SystemExit(main())
