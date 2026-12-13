"""Run one Aspen input file and report the outcome.

    python p4_run_case.py flowsheet\\p4_base_stage1.inp

Writes <name>_status.txt (errors, run status, stream table) beside the input,
copies Aspen's history file (.his) there if it can find it, and saves <name>.bkp.
"""
import glob
import os
import pathlib
import shutil
import sys
import time
import win32com.client as win32

inp = pathlib.Path(sys.argv[1]).resolve()
out = inp.with_name(inp.stem + "_status.txt")
lines = [f"{inp.name}  run {time.strftime('%Y-%m-%d %H:%M:%S')}"]

def say(s):
    lines.append(str(s))
    out.write_text("\n".join(lines), encoding="utf-8")

def node(a, path):
    try:
        return a.Tree.FindNode(path)
    except Exception:
        return None

def kids(n):
    try:
        el = n.Elements
        return [el.Item(i) for i in range(el.Count) if el.Item(i) is not None]
    except Exception:
        return []

aspen = win32.Dispatch("Apwn.Document")
t0 = time.time()
try:
    aspen.InitFromFile2(str(inp))
except Exception as e:
    say("LOAD FAILED (input translation error, often an unknown name or bad keyword): " + str(e))
    # Aspen writes its translation messages to a history file in a working folder.
    roots = [pathlib.Path(os.environ.get("TEMP", "")), pathlib.Path(os.environ.get("TMP", "")),
             pathlib.Path(os.environ["USERPROFILE"]) / "Documents" / "AspenTech",
             pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Temp", inp.parent]
    found = []
    for r in roots:
        try:
            for ext in ("*.his", "*.err", "*.msg", "*.log"):
                for f in r.rglob(ext):
                    try:
                        if f.stat().st_mtime >= t0 - 5:
                            found.append(f)
                    except Exception:
                        pass
        except Exception:
            pass
    for i, f in enumerate(sorted(set(found))):
        dest = inp.with_name(f"{inp.stem}_load_{i}{f.suffix}")
        try:
            shutil.copy(f, dest)
            say(f"copied {f} -> {dest.name}")
        except Exception as e2:
            say(f"could not copy {f}: {e2}")
    if not found:
        say("no history file found")
    sys.exit()
for attr, v in (("SuppressDialogs", 1), ("Visible", 0)):
    try:
        setattr(aspen, attr, v)
    except Exception:
        pass
try:
    aspen.Engine.Run2()
except Exception as e:
    say("RUN RAISED: " + str(e))

st = node(aspen, r"\Data\Results Summary\Run-Status\Output")
for key in ("PER_ERROR", "UOSSTAT", "UOSSTAT2", "CVSTAT", "RSTAT", "RUNID"):
    n = node(aspen, rf"\Data\Results Summary\Run-Status\Output\{key}")
    say(f"{key} = {None if n is None else n.Value}")

say("\nBlock status:")
for b in kids(node(aspen, r"\Data\Blocks")):
    s = node(aspen, rf"\Data\Blocks\{b.Name}\Output\BLKSTAT")
    say(f"  {b.Name}: {None if s is None else s.Value}")

say("\nStream mass flows (kg/h) and temperature (C):")
comps = [c.Name for c in kids(node(aspen, r"\Data\Components\Specifications\Input\TYPE"))]
for s in kids(node(aspen, r"\Data\Streams")):
    t = node(aspen, rf"\Data\Streams\{s.Name}\Output\TEMP_OUT\MIXED")
    tot = node(aspen, rf"\Data\Streams\{s.Name}\Output\MASSFLMX\MIXED")
    parts = []
    for c in comps:
        v = node(aspen, rf"\Data\Streams\{s.Name}\Output\MASSFLOW\MIXED\{c}")
        if v is not None and v.Value not in (None, 0, 0.0):
            parts.append(f"{c}={v.Value:.3g}")
    tv = None if t is None else t.Value
    tt = None if tot is None else tot.Value
    say(f"  {s.Name:9s} T={tv}  total={tt}  " + " ".join(parts))

for b in ("T1",):
    for key in ("COND_DUTY", "REB_DUTY", "BOTTOM_TEMP", "TOP_TEMP"):
        n = node(aspen, rf"\Data\Blocks\{b}\Output\{key}")
        if n is not None:
            say(f"{b} {key} = {n.Value}")

runid = node(aspen, r"\Data\Results Summary\Run-Status\Output\RUNID")
runid = None if runid is None else runid.Value
if runid:
    roots = [inp.parent, pathlib.Path(os.environ.get("TEMP", "")),
             pathlib.Path(os.environ["USERPROFILE"]) / "Documents" / "AspenTech"]
    for r in roots:
        hits = glob.glob(str(r / "**" / f"{runid}.his"), recursive=True)
        if hits:
            shutil.copy(hits[0], inp.with_name(inp.stem + ".his"))
            say(f"\nhistory copied from {hits[0]}")
            break
    else:
        say("\nhistory file not found")
try:
    aspen.SaveAs(str(inp.with_suffix(".bkp")))
except Exception as e:
    say("save failed: " + str(e))
try:
    aspen.Close()
except Exception:
    pass
say("done")
