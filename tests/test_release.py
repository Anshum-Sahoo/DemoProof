"""End-to-end CLI and hook tests for the shipped package."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT/"plugins/demoproof"
sys.path.insert(0,str(PLUGIN/"hooks"))
import guard


class ReleaseCases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="DP fixture ")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.page=self.root/"index.html"
        self.page.write_text("before")
        self.env=os.environ.copy()
        self.env["CLAUDE_PLUGIN_ROOT"]=str(PLUGIN)
        self.hooks=json.loads((PLUGIN/"hooks/hooks.json").read_text())["hooks"]

    def cli(self,*args,code=0,stderr=False):
        p=subprocess.run([sys.executable,"-B",str(ROOT/"demoproof.py"),*map(str,args)],
                         text=True,capture_output=True,cwd=self.root,timeout=30)
        self.assertEqual(p.returncode,code,p.stderr+p.stdout)
        return p.stderr if stderr else p.stdout

    def event(self,name,sid="one",message=""):
        request=dict(hook_event_name=name,cwd=str(self.root),session_id=sid,last_assistant_message=message)
        command=self.hooks[name][0]["hooks"][0]["command"]
        command=command.replace("${CLAUDE_PLUGIN_ROOT}",str(PLUGIN))
        p=subprocess.run(command,shell=True,input=json.dumps(request),env=self.env,text=True,
                         capture_output=True,cwd=self.root,timeout=20)
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads(p.stdout)

    def start(self,sid="one"):
        msg=self.event("UserPromptSubmit",sid)["hookSpecificOutput"]["additionalContext"]
        key=msg.split("--turn ")[1].split()[0]
        self.addCleanup(guard.cache(self.root,["prompt",sid]).unlink,missing_ok=True)
        self.addCleanup(guard.receipt_path(self.root,key).unlink,missing_ok=True)
        return key

    def test_parallel_prompts(self):
        key=self.start()
        other=self.start("two")
        self.assertNotEqual(key,other)
        self.page.write_text("after")
        self.cli("run","--turn",key,"--",sys.executable,"-c","pass")
        self.assertEqual(self.event("Stop"),{})
        self.assertEqual(self.event("Stop","two")["decision"],"block")

    def test_timeout_invalidates_pass(self):
        token=self.start()
        self.page.write_text("after")
        self.cli("run","--turn",token,"--",sys.executable,"-c","pass")
        self.cli("run","--turn",token,"--timeout","1","--",sys.executable,"-c","import time; time.sleep(5)",code=2)
        self.assertEqual(self.event("Stop")["decision"],"block")

    def test_failure_report(self):
        token=self.start()
        self.page.write_text("after")
        self.cli("run","--turn",token,"--",sys.executable,"-c","raise SystemExit(1)",code=1)
        self.assertEqual(self.event("Stop",message="Checks: FAIL test has a reproducible mismatch"),{})

    def test_no_save_with_corrupt_baseline(self):
        d=self.root/".demoproof"
        d.mkdir()
        for name,args in [("baseline",["run","--baseline","--",sys.executable,"-c","pass"]),
                          ("decisions",["remember","test"]), ("student",["student","on"])]:
            path=d/(name+".json")
            path.write_text("invalid")
            self.cli(*args,code=2)
            self.assertEqual(path.read_text(),"invalid")

    def test_recovery(self):
        args=["--",sys.executable,"-c","import pathlib,sys; sys.exit(int(pathlib.Path('index.html').read_text()=='before'))"]
        self.cli("run","--baseline",*args,code=1)
        self.page.write_text("after")
        self.assertEqual(json.loads(self.cli("run","--compare",*args))["change"],"RECOVERED")

    def test_csv_report_and_reuse(self):
        source=self.root/"data.csv"
        source.write_text("id,n\n001,0.10\n")
        export=self.root/"result.csv"
        export.write_text("id,n\n002,0.10\n")
        args=["check","--source",source,"--export",export,"--key","id","--amount","n","--html","a.html",
              "--title","<script>demo</script>"]
        data=json.loads(self.cli(*args,code=1))[0]
        self.assertEqual(data["issue_count"],2)
        html=(self.root/"a.html").read_text(encoding="utf8")
        self.assertNotIn("<script>",html)
        self.assertIn("&lt;script&gt;",html)
        self.cli(*args,code=2)
        self.assertEqual((self.root/"a.html").read_text(encoding="utf8"),html)
        self.cli("check","--source",source,"--export",source,"--key","id","--amount","n",code=2)

    def test_invalid_csv(self):
        source=self.root/"source.csv"
        source.write_text("id,n\n001,2.01\n")
        export=self.root/"export.csv"
        for text in ("","id,n\n001,NaN\n","id,n\n001,0.010\n","id,n,n\n001,2,2\n","id,n\n001,\0\n"):
            export.write_text(text)
            verdict=json.loads(self.cli("check","--source",source,"--export",export,"--key","id","--amount","n",code=1))
            self.assertEqual(verdict[0]["status"],"FAIL")

    def test_blank_turn_and_nonproject(self):
        self.page.unlink()
        self.assertEqual(self.event("UserPromptSubmit"),{})
        self.assertEqual(self.event("Stop"),{})

    def test_inspect_non_loopback(self):
        self.assertIn("BLOCKED",self.cli("inspect","https://example.org/",code=2,stderr=True))

    def test_no_stored_command_text(self):
        token=self.start()
        self.cli("run","--turn",token,"--",sys.executable,"-c","print('temporary-value-123')")
        self.assertNotIn("temporary-value-123",guard.receipt_path(self.root,token).read_text())

    def test_manifest_versions(self):
        versions=[json.loads((PLUGIN/d/"plugin.json").read_text())["version"] for d in (".claude-plugin",".codex-plugin")]
        versions.append(json.loads((ROOT/".claude-plugin/marketplace.json").read_text())["plugins"][0]["version"])
        self.assertEqual(len(set(versions)),1)


if __name__=="__main__":
    unittest.main()
