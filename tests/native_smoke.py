"""Offline browser checks for the bundled sample. Never opens the user's profile."""
from html import unescape
from contextlib import contextmanager
from uuid import uuid4
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import time
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/"plugins/demoproof/skills/demo-proof"
sys.path.insert(0, str(SKILL/"scripts"))
import proof


def browser():
    options = [os.getenv("DEMOPROOF_BROWSER"), shutil.which("chromium"), shutil.which("google-chrome"),
               shutil.which("msedge"), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    return next((p for p in options if p and Path(p).is_file()), None)


@contextmanager
def browser_workspace():
    # A Windows sandboxed renderer needs inherited permissions on this test-only folder.
    parent=Path(os.getenv("DEMOPROOF_TEST_TMP") or tempfile.gettempdir()).resolve(strict=True)
    path=parent/("dp-"+uuid4().hex[:12])
    page=path.with_suffix(".html")
    if path.exists() or page.exists():
        raise FileExistsError(path)
    try:
        yield path,page
    finally:
        release_file(page)
        if path.exists() and path.resolve()==path and path.parent==parent:
            shutil.rmtree(path,ignore_errors=True)


def release_file(path):
    # A browser helper may keep its inherited stdout handle open briefly on Windows.
    for _ in range(15):
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.2)
    print("Temporary fixture still in use:", path.name, file=sys.stderr)


def exercise(exe):
    # The page's own handler creates a Blob. Read it at the anchor boundary without saving to Downloads.
    fixture = (ROOT/"examples/edge.html").read_text(encoding="utf8")
    probe = (SKILL/"scripts/layout.js").read_text(encoding="utf8")
    js = """
    (() => {
      const pages = [], csv = {};
      for (const width of [390,768,1440]) {
        const frame = document.createElement('iframe');
        frame.style.border='0'; frame.width=width; frame.height=700; document.body.appendChild(frame);
        const doc=frame.contentDocument;
        doc.open(); doc.write(FIXTURE); doc.close();
        const script=doc.createElement('script');script.textContent=PROBE;doc.body.appendChild(script);
        pages.push(frame.contentWindow.out);
      }
      el('status').value='Completed';
      el('status').dispatchEvent(new Event('change'));
      const total=el('summary').innerText;
      let payload;
      const BrowserBlob=window.Blob;
      window.Blob=class extends BrowserBlob {
        constructor(parts,opts){super(parts,opts);payload=parts.join('');}
      };
      HTMLAnchorElement.prototype.click=function(){
        const name=el('scenario').value;
        if(this.download!=='rides-export.csv')throw Error('wrong name');
        if (!this.href.startsWith('blob:')) throw Error('missing export');
        csv[name]=payload;
        payload=null;
      };
      for(const opt of el('scenario').options){
        el('scenario').value=opt.value;
        el('scenario').dispatchEvent(new Event('change'));
        el('export').click();
      }
      const out=document.createElement('pre');
      out.id='checks';out.textContent=JSON.stringify({pages,total,csv});
      document.body.replaceChildren(out);
    })();
    """.replace("FIXTURE",json.dumps(fixture)).replace("PROBE",json.dumps("window.out="+probe))
    sample=(SKILL/"assets/rides.html").read_text(encoding="utf8")
    with browser_workspace() as (d,page):
        with page.open("x",encoding="utf8") as f:
            f.write(sample.replace("</body>","<script>"+js+"</script></body>"))
        command=[exe,"--headless","--no-first-run","--no-default-browser-check",
                          "--disable-extensions","--disable-sync","--disable-background-networking",
                          "--user-data-dir="+str(d),"--dump-dom",page.as_uri()]
        output=page.with_suffix(".out")
        try:
            with output.open("xb") as dom:
                proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=dom,stderr=subprocess.PIPE,
                                     creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                proc.stdin.close()
                try:
                    deadline=time.monotonic()+30
                    while time.monotonic()<deadline:
                        text=output.read_bytes().decode("utf8",errors="replace")
                        match=re.search(r'<pre id="checks">(.*?)</pre>',text,re.S)
                        if match:
                            try:
                                proc.wait(timeout=3)
                            except subprocess.TimeoutExpired:
                                pass
                            return json.loads(unescape(match.group(1)))
                        if proc.poll() is not None:
                            break
                        time.sleep(0.2)
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                    proc.wait(timeout=10)
                    proc.stderr.close()
        finally:
            release_file(output)
        raise RuntimeError("Browser did not emit the complete fixture result.")


def main():
    exe = browser()
    if not exe:
        sys.exit("No supported browser found. Set DEMOPROOF_BROWSER to a Chromium or Edge executable.")
    data=exercise(exe)
    assert data["total"]=="2 rides \u00b7 \u20b9500",data["total"]
    assert set(data["csv"])=={"swap","all","first","dup","amount","good"}
    expected=proof.reference(proof.read_text(SKILL/"assets/rides.csv"),"ride_id","fare",[("status","Completed")])
    for key,content in sorted(data["csv"].items()):
        verdict=proof.compare(expected,content,"ride_id","fare")
        assert verdict["status"]==("PASS" if key=="good" else "FAIL"),key
        print(key,verdict["status"])
    assert [page["width"] for page in data["pages"]]==[390,768,1440]
    for page in data["pages"]:
        issues={x["kind"] for x in page["review"]}
        assert {"check-accessible-name","placeholder-link"}<=issues
        assert ("horizontal-scroll" in issues)==(page["width"]==390)
        assert ("outside-viewport" in issues)==(page["width"]==390)
        print(page["width"],sorted(issues))
    print("PASS - all six browser-generated CSV payloads and three viewport checks")


if __name__=="__main__":
    main()
