"""Load one input, run it, and keep Aspen's history file (error and warning text).

Aspen writes its working files (_xxxx.his and others) beside the input while the case
is open and deletes them on close, so the history is copied out before closing.
"""
import glob, os, pathlib, shutil, sys, time
import win32com.client as win32
p = pathlib.Path(sys.argv[1]).resolve()
log = p.with_suffix(".msg.txt")
notes = []

def grab_history(tag):
    for f in glob.glob(str(p.parent / "_*.his")):
        dest = p.with_name(f"{p.stem}_{tag}.his")
        try:
            shutil.copy(f, dest)
            notes.append(f"copied {os.path.basename(f)} -> {dest.name}")
        except Exception as e:
            notes.append(f"could not copy {f}: {e}")

a = win32.Dispatch("Apwn.Document")
try:
    a.InitFromFile2(str(p))
    notes.append("loaded")
except Exception as e:
    notes.append("LOAD FAILED: " + str(e).splitlines()[0][:100])
    time.sleep(1)
    grab_history("load")
    log.write_text("\n".join(notes), encoding="utf-8")
    sys.exit()
try:
    a.Engine.Run2()
    notes.append("run finished")
except Exception as e:
    notes.append("run raised: " + str(e).splitlines()[0][:100])
grab_history("run")
log.write_text("\n".join(notes), encoding="utf-8")
try:
    a.Close()
except Exception:
    pass
