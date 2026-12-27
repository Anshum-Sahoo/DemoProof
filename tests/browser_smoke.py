"""Optional Playwright end-to-end checks. Only serves the examples folder on loopback."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json
import subprocess
import sys
import threading

root = Path(__file__).resolve().parents[1]


def call(*args, code):
    p = subprocess.run([sys.executable,str(root / "demoproof.py"),*args],
                       text=True,capture_output=True,timeout=90)
    if p.returncode != code:
        raise RuntimeError(p.stdout+p.stderr)
    return json.loads(p.stdout)


def main():
    for name,expected in (("swap","FAIL"),("good","PASS")):
        cases=call("check","--sample",name,code=int(expected=="FAIL"))
        assert cases[0]["status"]==expected
    with ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root/"examples"))) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            rows=call("inspect",f"http://127.0.0.1:{server.server_port}/edge.html",code=1)
            assert [r["width"] for r in rows]==[390,768,1440]
            assert [any(f["kind"]=="horizontal-scroll" for f in r["review"]) for r in rows]==[True,False,False]
        finally:
            server.shutdown()
            worker.join()
    print("Browser smoke tests passed.")


if __name__=="__main__":
    main()
