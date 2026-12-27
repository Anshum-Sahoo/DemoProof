"""Build the repository archive and an on-demand, skills-only directory upload."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

ROOT=Path(__file__).resolve().parent
PREFIX="plugins/demoproof/"


def source_files():
    names=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode("utf8").split("\0")
    if not names[0]:
        raise ValueError("Stage the reviewed release files first.")
    result={}
    for name in sorted(filter(None,names)):
        path=ROOT/name
        if path.resolve()!=path or not path.is_file():
            raise ValueError("Missing or linked source file "+name)
        if (path.suffix.lower() not in {".md",".py",".js",".html",".csv",".json",".yml",".yaml",".png"}
                and path.name not in {"LICENSE",".gitignore",".gitattributes"}):
            raise ValueError("Unexpected file "+name)
        if any(k in path.relative_to(ROOT).parts for k in (".demoproof","node_modules",".env","__pycache__")):
            raise ValueError("Local state included in release")
        raw=path.read_bytes()
        if path.suffix!=".png":
            text=raw.decode("utf8").replace("\r\n","\n")
            if re.search(r'(?i)(?:[A-Z]:[\\/]Users[\\/]|/Users[/][^/\s]+/|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|ghp_[a-z0-9]{30,}|sk-[a-z0-9_-]{30,})',text):
                raise ValueError("Check sensitive content in "+name)
            if path.suffix==".py":
                ast.parse(text,filename=name)
            if path.suffix==".json":
                json.loads(text)
            raw=text.encode("utf8")
        result[name]=raw
    return result


def directory(files):
    """Include only the skill and resources required for explicit, user-directed tasks."""
    src={k[len(PREFIX):]:v for k,v in files.items() if k.startswith(PREFIX)}
    manifest=json.loads(src[".codex-plugin/plugin.json"])
    manifest.pop("hooks")
    manifest["description"]="Verify project features and filtered CSVs, explain code and practise a project demo."
    ui=manifest["interface"]
    ui.update(shortDescription="Check projects and CSVs",
              longDescription=("For developers and students who want to test a project before sharing it. "
              "Check filtered exports by ID and amount, trace features through code, reproduce defects and practise a viva. "
              "This edition runs on request. CSV checks require Python 3.10 or newer. "
              "Local browser checks require Playwright and Chromium. No background hooks or hosted service."),
              capabilities=["Verify features","Reconcile CSV exports","Explain code","Practise interviews"],
              logo="./assets/icon.png",composerIcon="./assets/icon.png")
    result={"LICENSE":src["LICENSE"],"assets/icon.png":src[".claude-plugin/icon.png"],
            ".codex-plugin/plugin.json":(json.dumps(manifest,indent=2)+"\n").encode()}
    base="skills/demo-proof/"
    for name in ("references/checks.md","references/data.md","scripts/proof.py","scripts/capture.py",
                 "scripts/layout.js","scripts/inspect_ui.py","assets/rides.csv","assets/rides.html"):
        result[base+name]=src[base+name]
    body=src[base+"SKILL.md"].decode()
    body=re.sub(r"^description: .*?$",'description: "Verify project features or reconcile CSV exports, inspect a trusted local UI, explain code, fix a reproduced issue or practise a project viva and demo. Use DemoProof on request for audit, data, inspect, explain, fix, viva and demo."',body,flags=re.M)
    body=re.sub(r"^Read references/plugin\.md.*?$","Only run checks requested by the user. Do not install dependencies or connect to services without permission. Keep all evidence local and report any missing tools.",body,flags=re.M)
    body+="\n## inspect\n\nUse scripts/inspect_ui.py with the user’s trusted loopback URL when Playwright and Chromium are available. Review possible layout issues at 390, 768 and 1440 pixels. Confirm these findings manually. If no browser is available, report the check as blocked.\n"
    result[base+"SKILL.md"]=body.encode()
    if "hooks" in manifest or "references/plugin.md" in body or "GUARD" in body:
        raise ValueError("Directory edition contains local-only instructions")
    return result


def check_listing(files):
    manifest=json.loads(files[".codex-plugin/plugin.json"])
    assert re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*",manifest["name"])
    assert re.fullmatch(r"\d+\.\d+\.\d+",manifest["version"])
    assert 0<len(manifest["author"]["name"])<=120 and 0<len(manifest["description"])<=4000
    ui=manifest["interface"]
    for attr,size in [("displayName",30),("shortDescription",30),("developerName",80),("longDescription",4000)]:
        assert 0<len(ui[attr])<=size,attr
    assert ui["category"] and len(ui["capabilities"])<=20 and all(0<len(v)<=120 for v in ui["capabilities"])
    assert len(set(ui["defaultPrompt"]))==len(ui["defaultPrompt"])<=3 and all(len(p)<=128 for p in ui["defaultPrompt"])
    for k in ("composerIcon","logo"):
        icon=files[ui[k].removeprefix("./")]
        assert icon.startswith(b"\x89PNG") and struct.unpack(">II",icon[16:24])==(512,512)
    assert not any(p.startswith(("hooks/",".claude-plugin/")) for p in files)


def archive(dest,files):
    with ZipFile(dest,"x",compression=ZIP_DEFLATED) as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,(2026,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(dest) as z:
        assert z.testzip() is None and sorted(z.namelist())==sorted(files)
        for name,data in files.items():
            assert z.read(name)==data
    return hashlib.sha256(dest.read_bytes()).hexdigest()+"  "+dest.name


def main():
    if not __debug__:
        raise SystemExit("Run without -O so release checks are enabled.")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    out=parser.parse_args().output
    files=source_files()
    public=directory(files)
    check_listing(public)
    version=json.loads(public[".codex-plugin/plugin.json"])["version"]
    assert version==json.loads(files[PREFIX+".claude-plugin/plugin.json"])["version"]
    assert version==json.loads(files[".claude-plugin/marketplace.json"])["plugins"][0]["version"]
    assert files["LICENSE"]==files[PREFIX+"LICENSE"]
    builds={"DemoProof-"+version+".zip":{"DemoProof/"+k:v for k,v in files.items()},
            "DemoProof-OpenAI-"+version+".zip":public}
    out.mkdir(parents=True,exist_ok=True)
    sums=out/("DemoProof-"+version+"-SHA256.txt")
    if sums.exists() or any((out/k).exists() for k in builds):
        raise SystemExit("Choose a fresh output directory.")
    rows=[archive(out/k,v) for k,v in builds.items()]
    sums.write_text("\n".join(rows)+"\n",encoding="utf8",newline="\n")
    print("\n".join(rows))


if __name__=="__main__":
    main()
