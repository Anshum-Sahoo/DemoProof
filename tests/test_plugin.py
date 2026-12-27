import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
PLUGIN=ROOT/"plugins/demoproof"
SCRIPTS=PLUGIN/"skills/demo-proof/scripts"
sys.path[:0]=[str(PLUGIN/"hooks"),str(SCRIPTS)]
import guard
import proof
import capture


class HookCases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="demo proof ")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.file=self.root/"index.html"
        self.file.write_text("<p>start</p>")
        self.sid="abc/123"
        for key in (["prompt",self.sid],):
            self.addCleanup(guard.cache(self.root,key).unlink,missing_ok=True)

    def event(self,event,**kw):
        return guard.hook(dict(hook_event_name=event,cwd=str(self.root),session_id=self.sid,**kw))

    def edit(self):
        self.event("UserPromptSubmit")
        self.file.write_text('<a href="#">Hello</a>')

    def run_cmd(self,cmd,base=False,compare=False):
        turn=guard.read(guard.cache(self.root,["prompt",self.sid])).get("turn")
        if turn:
            self.addCleanup(guard.receipt_path(self.root,turn).unlink,missing_ok=True)
        out=io.StringIO()
        with redirect_stdout(out):
            code=guard.run_check(self.root,SimpleNamespace(command=[sys.executable,"-B","-c",cmd],
                                                     baseline=base,compare=compare,timeout=10,turn=turn))
        return code,json.loads(out.getvalue())

    def test_no_edits(self):
        self.event("UserPromptSubmit")
        self.assertEqual(self.event("Stop"),{})

    def test_nudge_once(self):
        self.edit()
        outcome=self.event("Stop")
        self.assertEqual(outcome["decision"],"block")
        self.assertIn("placeholder",outcome["reason"])
        self.assertEqual(self.event("Stop"),{})

    def test_continuation(self):
        self.edit()
        self.assertEqual(self.event("Stop",stop_hook_active=True),{})

    def test_manual(self):
        self.edit()
        self.assertEqual(self.event("Stop",last_assistant_message="Checks: MANUAL verified the page in Edge"),{})

    def test_blocked(self):
        self.edit()
        self.assertEqual(self.event("Stop",last_assistant_message="Checks: BLOCKED no local browser"),{})

    def test_unsupported_claim(self):
        self.edit()
        self.assertEqual(self.event("Stop",last_assistant_message="Checks: PASS all okay")["decision"],"block")

    def test_delete(self):
        self.event("UserPromptSubmit")
        self.file.unlink()
        self.assertEqual(self.event("Stop")["decision"],"block")

    def test_ignores_vendor(self):
        self.event("UserPromptSubmit")
        d=self.root/"node_modules"
        d.mkdir()
        (d/"vendor.js").write_text("mockData")
        self.assertEqual(self.event("Stop"),{})

    def test_edits_after_passing(self):
        self.edit()
        self.run_cmd("pass")
        self.file.write_text("different")
        self.assertEqual(self.event("Stop")["decision"],"block")

    def test_clean(self):
        self.edit()
        self.file.write_text("<p>working</p>")
        self.run_cmd("assert 'working' in open('index.html').read()")
        self.assertEqual(self.event("Stop"),{})

    def test_failed(self):
        self.edit()
        self.run_cmd("raise SystemExit(1)")
        self.assertIn("failed",self.event("Stop")["reason"])

    def test_older_receipt(self):
        self.run_cmd("pass")
        self.edit()
        self.assertEqual(self.event("Stop")["decision"],"block")

    def test_baseline(self):
        c="import pathlib,sys; sys.exit(int('start' not in pathlib.Path('index.html').read_text()))"
        self.assertEqual(self.run_cmd(c,base=True)[0],0)
        self.edit()
        code,info=self.run_cmd(c,compare=True)
        self.assertEqual((code,info["change"]),(1,"REGRESSION"))
        with self.assertRaises(ValueError):
            self.run_cmd("pass",compare=True)

    def test_unstable(self):
        self.edit()
        self.assertEqual(self.run_cmd("open('x.py','w').close()")[0],2)
        self.assertEqual(self.event("Stop")["decision"],"block")

    def test_filter(self):
        self.edit()
        data=guard.cache(self.root,["prompt",self.sid]).read_text()
        self.assertNotIn("index.html",data)
        self.assertNotIn("<p>",data)

    def test_student_and_decisions(self):
        for args in (["remember","Synthetic note"],["student","on"]):
            subprocess.run([sys.executable,"-I",str(PLUGIN/"hooks/guard.py"),*args],
                           cwd=self.root,check=True,capture_output=True)
        text=self.event("SessionStart")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Student mode",text)
        self.assertIn("decisions.json",text)
        self.assertNotIn("Synthetic note",text)

    def test_command_hook(self):
        events=json.loads((PLUGIN/"hooks/hooks.json").read_text())["hooks"]
        cmd=events["SessionStart"][0]["hooks"][0]["command"]
        self.assertEqual(cmd,'python -I -B "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py"')
        for flag in ("CLAUDE_PLUGIN_ROOT","PLUGIN_ROOT"):
            env={k:v for k,v in os.environ.items() if k not in ("CLAUDE_PLUGIN_ROOT","PLUGIN_ROOT")}
            env[flag]=str(PLUGIN)
            resolved=cmd.replace("${CLAUDE_PLUGIN_ROOT}",env[flag])
            p=subprocess.run(resolved,shell=True,env=env,cwd=self.root,text=True,capture_output=True,
                             input=json.dumps(dict(hook_event_name="SessionStart",cwd=str(self.root),session_id="a")),timeout=10)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertIn("DemoProof enabled",json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_manifests(self):
        for file in (".agents/plugins/marketplace.json",".claude-plugin/marketplace.json"):
            item=json.loads((ROOT/file).read_text())["plugins"][0]
            path=item["source"]
            self.assertEqual((ROOT/(path if isinstance(path,str) else path["path"])).resolve(),PLUGIN)
        for name in (".codex-plugin",".claude-plugin"):
            self.assertEqual(json.loads((PLUGIN/name/"plugin.json").read_text())["name"],"demoproof")

    def test_review(self):
        self.file.write_text('<a href="#">x</a>\n<button onClick={() => {}}>Test</button>\nconst mockData=[]')
        flags=guard.snapshot(self.root,True)["flags"]
        self.assertEqual([f["rule"] for f in flags],["empty-link","empty-action","sample-data"])

    def test_csv(self):
        cases=proof.examples()
        self.assertEqual(len(cases),10)
        for c in cases:
            self.assertEqual(c["target"],c["status"])

    def test_quoted_csv(self):
        self.assertEqual(proof.parse('id,net\n"00,2",-8.34',"id","net"),[("00,2",-834)])
        with self.assertRaises(proof.Invalid):
            proof.reference("id,net\n4,1\n4,3","id","net",[])

    def test_csv_mask(self):
        picked=proof.compare([("005",100)],"id,net\n<script>,1","id","net")
        self.assertNotIn("<script>",str(picked))
        self.assertEqual(picked["status"],"FAIL")

    def test_local(self):
        self.assertTrue(capture.local("http://127.0.0.1:8000"))
        self.assertFalse(capture.local("https://localhost.example.com"))

if __name__=="__main__":
    unittest.main()
