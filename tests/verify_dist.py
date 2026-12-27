"""Verify checksums, packaging and the executable demo after extraction."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile


def verify(folder):
    sums, = folder.glob("DemoProof-*-SHA256.txt")
    lines=sums.read_text(encoding="utf8").splitlines()
    assert len(lines)==2
    for line in lines:
        sha,name=line.split("  ")
        assert Path(name).name==name and name.endswith(".zip")
        package=folder/name
        assert hashlib.sha256(package.read_bytes()).hexdigest()==sha
        public="-OpenAI-" in name
        with tempfile.TemporaryDirectory(prefix="dp-dist-") as d:
            with ZipFile(package) as z:
                names=z.namelist()
                assert z.testzip() is None and len({k.casefold() for k in names})==len(names)
                assert all(not k.startswith("/") and ":" not in k and "\\" not in k and ".." not in k.split("/") for k in names)
                assert all(not set(k.split("/")) & {".git",".env",".demoproof","__pycache__"} for k in names)
                z.extractall(d)
            base=Path(d)
            if public:
                assert not any("hooks/" in k or k.startswith(".claude") for k in names)
                script=base/"skills/demo-proof/scripts/proof.py"
                plugin=base
            else:
                base=base/"DemoProof"
                assert (base/".agents/plugins/marketplace.json").is_file()
                assert (base/".claude-plugin/marketplace.json").is_file()
                plugin=base/"plugins/demoproof"
                script=base/"demoproof.py"
                config=json.loads((plugin/"hooks/hooks.json").read_text())
                assert set(config["hooks"])=={"SessionStart","UserPromptSubmit","Stop"}
                for event in config["hooks"].values():
                    command=event[0]["hooks"][0]["command"]
                    assert command=='python -I -B "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py"'
            mf=json.loads((plugin/".codex-plugin/plugin.json").read_text())
            assert ("hooks" in mf) != public
            assert name.endswith(mf["version"]+".zip")
            assert (plugin/mf["interface"]["logo"]).is_file()
            output=base/"example.html"
            data=json.loads(subprocess.check_output([sys.executable,"-B",str(script),"demo","--html",str(output)],cwd=base,timeout=45))
            assert len(data)==10 and all(c["target"]==c["status"] for c in data)
            assert "10 of 10" in output.read_text(encoding="utf8")
            print(name,len(names),"files, SHA-256 and all ten cases verified")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O.")
    verify(Path(sys.argv[1]).resolve())
