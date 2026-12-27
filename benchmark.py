"""Reproducible synthetic benchmark. No network, agent, or user files."""
from pathlib import Path
import json
import sys
import tempfile
from time import perf_counter

PLUGIN=Path(__file__).resolve().parent/"plugins"/"demoproof"
sys.path[:0]=[str(PLUGIN/"skills/demo-proof/scripts"),str(PLUGIN/"hooks")]
import proof
import guard


def main():
    fixtures=proof.examples()
    checks=[f for f in fixtures if "actual" in f]
    faults=[c for c in checks if c["target"]=="FAIL"]
    controls=[c for c in checks if c["target"]=="PASS"]
    basic=lambda case:case["expected"]!=case["actual"]
    strict=lambda case:case["status"]=="FAIL"
    counts={}
    for name,detector in (("count_and_total",basic),("id_and_amount",strict)):
        counts[name]={"faults_caught":sum(detector(c) for c in faults),
                      "false_alarms":sum(detector(c) for c in controls)}
    counts["fixture_verdicts"]=sum(c["target"]==c["status"] for c in fixtures)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for i in range(200):
            (root/f"file{i}.js").write_text(f"const value = {i};\n"*50,encoding="utf8")
        start=perf_counter()
        snap=guard.snapshot(root)
        counts["prompt_snapshot_ms"]=round((perf_counter()-start)*1000,1)
        start=perf_counter()
        guard.snapshot(root,True,{guard.digest(k.encode()):v for k,v in snap["files"].items()})
        counts["unchanged_stop_ms"]=round((perf_counter()-start)*1000,1)
        start=perf_counter()
        data=guard.snapshot(root,True)
        counts["scan_200_files_ms"]=round((perf_counter()-start)*1000,1)
        counts["scanned_files"]=len(data["files"])
        counts["partial"]=data["limited"]
    print(json.dumps(counts,indent=2))
    return int(counts["fixture_verdicts"]!=10 or counts["id_and_amount"]!={"faults_caught":5,"false_alarms":0}
               or counts["partial"] or counts["scanned_files"]!=200)


if __name__=="__main__":
    sys.exit(main())
