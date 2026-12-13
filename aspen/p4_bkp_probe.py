"""Run one .bkp/.inp case and write status plus every stream's mass flows to <name>.probe.txt."""
import glob, os, pathlib, shutil, sys, time
import win32com.client as win32
p = pathlib.Path(sys.argv[1]).resolve()
out = p.with_suffix(".probe.txt")
L = []
a = win32.Dispatch("Apwn.Document")
try:
    a.InitFromFile2(str(p)); L.append("loaded")
except Exception as e:
    L.append("LOAD FAILED: " + str(e)[:200]); out.write_text("\n".join(L)); sys.exit()
try:
    a.Engine.Run2(); L.append("run finished")
except Exception as e:
    L.append("run raised: " + str(e)[:200])
for f in glob.glob(str(p.parent / "_*.his")):
    shutil.copy(f, p.with_name(p.stem + "_run.his"))
try:
    T = a.Tree
except Exception as e:
    L.append("tree error "+str(e))
def v(path):
    n = T.FindNode(path)
    return None if n is None else n.Value
L.append("PER_ERROR=" + str(v(r"\Data\Results Summary\Run-Status\Output\PER_ERROR")))
streams = T.FindNode(r"\Data\Streams")
for s in ([] if streams is None else streams.Elements):
    if s is None: continue
    name = s.Name
    L.append(f"--- stream {name}  T={v(rf'\Data\Streams\{name}\Output\TEMP_OUT\MIXED')}  "
             f"total kg/h={v(rf'\Data\Streams\{name}\Output\MASSFLMX\MIXED')}")
    try:
        vn = T.FindNode(rf"\Data\Streams\{name}\Output\VOLFLMX\MIXED")
        L.append("    VOLFLMX m3/h = " + str(None if vn is None else vn.Value))
    except Exception as e:
        L.append("    VOLFLMX err " + str(e)[:80])
    for ss in ("MIXED","CISOLID"):
      node = T.FindNode(rf"\Data\Streams\{name}\Output\MASSFLOW\{ss}")
      if node is not None:
        for c in node.Elements:
            if c is None: continue
            try:
                val = c.Value
            except Exception:
                val = None
            if val:
                L.append(f"    {ss[:3]} {c.Name:10s} {float(val):12.4f}")
def vu(path):
    n = T.FindNode(path)
    if n is None: return None
    try: u = n.UnitString
    except Exception: u = ""
    return (n.Value, u)
for name in ("MASS_FLOW_IN","MASS_FLOW_OUT"):
    pass
blocks = T.FindNode(r"\Data\Blocks")
for b in ([] if blocks is None else blocks.Elements):
    if b is None: continue
    bn = b.Name; parts = []
    for key in ("QCALC","QNET","COND_DUTY","REB_DUTY","B_TEMP","B_PRES","TOT_BAL","RES_TIME","VOL"):
        try:
            r = vu(rf"\Data\Blocks\{bn}\Output\{key}")
        except Exception:
            r = None
        if r is not None and r[0] is not None and not hasattr(r[0], "__len__"):
            parts.append(f"{key}={r[0]} [{r[1]}]")
    L.append(f"--- block {bn}  " + "  ".join(parts))
for s2 in ([] if streams is None else streams.Elements):
    if s2 is None: continue
    try:
        r = vu(rf"\Data\Streams\{s2.Name}\Output\PRES_OUT\MIXED")
        L.append(f"--- pres {s2.Name} {None if r is None else r[0]} [{'' if r is None else r[1]}]")
    except Exception:
        pass
out.write_text("\n".join(L), encoding="utf-8")
try: a.Close()
except Exception: pass
