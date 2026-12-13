# Job 13: Latin hypercube sampling of the job 7 flowsheet for the surrogate (jobs 14-16).
# Re-uses build() and jat_fn() from gen_job7.py (batch b settings) and then edits each input file:
#  - T1 and GLYDRY distillate set by an internal RADFRAC design spec on methanol recovery (no fixed MASS-D),
#  - reactor temperature (R0 and R1), T1 pressure and K2CO3 recycle fraction as sampled variables.
# Usage (run in aspen/flowsheet):  python3 gen_job13.py pilot | veg N SEED | jco N SEED
import sys, json, math, random, re, os
src7 = open('gen_job7.py').read()
top = src7.split("FEEDS = {")[0]
top = top.replace("B = len(sys.argv) > 1 and sys.argv[1] == 'b'", "B = True")
top = top.replace('"MASS-FLOW MEOH %.2f" % D', '"MASS-FLOW MEOH  %.2f" % D')   # avoid a substring clash with the fresh-methanol line
top = top.replace("    open('../job7/' + name + '.inp', 'w').write(s)", "    s = POST(s, name); open(OUTDIR + name + '.inp', 'w').write(s)")
G = {'__name__': 'gen7lib'}
CUR = {}
OUTDIR = '../job13/'
def POST(s, name):
    c = CUR
    # reactor temperature
    s = s.replace("BLOCK R0 RSTOIC\n    PARAM TEMP=60 PRES=1.5", "BLOCK R0 RSTOIC\n    PARAM TEMP=%.2f PRES=1.5" % c['T'])
    s = s.replace("    T-SPEC 0 60\n", "    T-SPEC 0 %.2f\n" % c['T'])
    # K2CO3 recycle fraction f: make-up = consumed + (1-f)(charge - consumed)
    ch, us, f = c['charge'], c['used'], c['rec']
    s = re.sub(r"(STREAM CATIN\n(?:.*\n){1})    MASS-FLOW K2CO3 \S+", lambda m: m.group(1) + "    MASS-FLOW K2CO3 %.3f" % (us + (1 - f) * (ch - us)), s)
    s = re.sub(r"(STREAM CATREC\n(?:.*\n){1})    MASS-FLOW K2CO3 \S+", lambda m: m.group(1) + "    MASS-FLOW K2CO3 %.3f" % (f * (ch - us)), s)
    assert s.count("    FRAC CATREC 0.8\n") == 1; s = s.replace("    FRAC CATREC 0.8\n", "    FRAC CATREC %.4f\n" % f)
    # T1: pressure and methanol-recovery spec
    i = s.index("\nBLOCK T1 RADFRAC") + 1; j = s.index("\nBLOCK COOL1 HEATER") + 1; assert j > i
    t1 = s[i:j]
    t1 = re.sub(r"P-SPEC 1 \S+", "P-SPEC 1 %.4f" % c['PT1'], t1)
    t1 = t1.rstrip() + "\n    SPEC 1 MASS-RECOV %.4f COMPS=MEOH STREAMS=MEOHREC\n    VARY 1 MASS-D 5. 600.\n\n" % c['recT1']
    s = s[:i] + t1 + s[j:]
    i = s.index("\nBLOCK GLYDRY RADFRAC") + 1; j = s.index("\n; Glycerol-flash vapour") + 1; assert j > i
    gd = re.sub(r"COL-SPECS MASS-D=\S+", "COL-SPECS D:F=0.85", s[i:j]).rstrip()
    gd += "\n    SPEC 1 MASS-RECOV %.4f COMPS=MEOH STREAMS=GLYREC\n    VARY 1 D:F 0.2 0.99\n\n" % c['recGD']
    s = s[:i] + gd + s[j:]
    # methanol make-up by a calculator block (feed-forward on the tear streams) instead of the secant design spec
    m = re.search(r'DESIGN-SPEC MEOHDS\n(?:.*\n)*?    LIMITS "0.2" "25"\n', s); assert m
    tgt = float(re.search(r'SPEC "FM" TO "(\S+)"', m.group(0)).group(1))
    ej = "\n; BLOCK R0 IN=EJCO" if False else ""
    has_ej = "BLOCK R0 IN=EJCO CATMIX" in s
    calc = "; Fresh methanol make-up set so that R1 sees the target methanol flow (kmol/h): target less recycled methanol%s\n" % (" and methanol in EJCO" if has_ej else "")
    calc += "CALCULATOR MEOHCAL\n"
    calc += "    DEFINE FREC MOLE-FLOW STREAM=MEOHREC SUBSTREAM=MIXED COMPONENT=MEOH\n"
    calc += "    DEFINE FGLY MOLE-FLOW STREAM=GLYREC SUBSTREAM=MIXED COMPONENT=MEOH\n"
    if has_ej: calc += "    DEFINE FEJ MOLE-FLOW STREAM=EJCO SUBSTREAM=MIXED COMPONENT=MEOH\n"
    calc += "    DEFINE FIN MOLE-FLOW STREAM=MEOHIN SUBSTREAM=MIXED COMPONENT=MEOH\n"
    calc += "F      FIN = %.5f - FREC - FGLY%s\n" % (tgt, " - FEJ" if has_ej else "")
    calc += "F      IF (FIN .LT. 0.05) FIN = 0.05\n"     # MAX() is refused by the V11 input translator
    calc += "    EXECUTE BEFORE BLOCK MIXCAT\n"
    s = s[:m.start()] + calc + s[m.end():]
    s = s.replace("; Fresh methanol make-up set so that R1 sees oil:methanol", "; (design spec replaced) R1 oil:methanol")
    s = s.replace(s.splitlines()[0], "TITLE '%s'" % name)
    return s
G.update(POST=POST, OUTDIR=OUTDIR)
exec(top, G)
build, jat_fn, MTG, MFFA, MK2, MFAME = G['build'], G['jat_fn'], G['MTG'], G['MFFA'], G['MK2'], G['MFAME']
SCALE, DRY = G['SCALE'], G['DRY']
REC_T1, REC_GD = 0.8917, 0.9446      # methanol recoveries of the job 7 base (CWVO): 123.90/(123.90+15.05), 7.2457/7.6705

TG_VEG = 1263.213                    # CWVO base TG feed (kg/h); oil intake is held constant, FAME output follows conversion
def veg_case(name, ffa_wt, R, t, T, rec, PT1):
    tg = TG_VEG; ffa = tg / (1 - ffa_wt / 100) - tg; oil = tg + ffa
    CUR.clear(); CUR.update(T=T, rec=rec, PT1=PT1, recT1=REC_T1, recGD=REC_GD, charge=0.04 * oil, used=ffa / MFFA / 2 * MK2)
    d = build(name, name, tg, ffa, R, t, 13.93, 0.98702, dry=0.96 * DRY['CWVO'])
    d.update(feed='VEG', FFA_wt=ffa_wt, T=T, rec=rec, PT1=PT1); return d
def jco_case(name, R, t, T, rec, PT1):
    scj = SCALE.get('JCO', 1.0) * 1250.0 / 1193.4 * (0.94315 / 0.95315) ** -1 * 0.99
    jinfo = dict(ejco_mass=1259.94 * scj, ejco_ffa=16.31 * scj, ejco_meoh=7.2 * scj, fn=lambda s: jat_fn(s, scj))
    CUR.clear(); CUR.update(T=T, rec=rec, PT1=PT1, recT1=REC_T1, recGD=REC_GD, charge=0.04 * jinfo['ejco_mass'],
                            used=jinfo['ejco_ffa'] / MFFA / 2 * MK2)
    d = build(name, name, 1179.01 * scj, 70.99 * scj, R, t, 0.1650, 0.95315, jatropha=jinfo, dry=0.96 * DRY['JCO'])
    d.pop('fn', None); d.update(feed='JCO', FFA_wt=5.679, T=T, rec=rec, PT1=PT1); return d

def lhs(n, k, seed, tries=300):
    rnd = random.Random(seed); best, bd = None, -1
    for _ in range(tries):
        cols = []
        for _ in range(k):
            p = list(range(n)); rnd.shuffle(p); cols.append([(p[i] + rnd.random()) / n for i in range(n)])
        X = [[cols[j][i] for j in range(k)] for i in range(n)]
        dmin = min(sum((a - b) ** 2 for a, b in zip(X[i], X[j])) for i in range(n) for j in range(i + 1, n))
        if dmin > bd: best, bd = X, dmin
    return best, math.sqrt(bd)

RANGES = {
 'veg': [('FFA_wt', 0.20, 0.60), ('R', 6.0, 8.0), ('t', 20.0, 120.0), ('T', 50.0, 65.0), ('rec', 0.50, 0.95), ('PT1', 0.40, 1.013)],
 'jco': [('R', 6.0, 8.0), ('t', 60.0, 180.0), ('T', 50.0, 65.0), ('rec', 0.50, 0.95), ('PT1', 0.40, 1.013)],
}
if __name__ == '__main__':
    mode = sys.argv[1]; out = {}
    if mode == 'pilot':
        os.makedirs('../job13/pilot', exist_ok=True); G['OUTDIR'] = OUTDIR + 'pilot/'
        out['p1_CWVO'] = veg_case('p1_CWVO', 0.462, 6, 40, 60, 0.8, 0.4)       # should reproduce j7b_CWVO
        out['p2_CWVO'] = veg_case('p2_CWVO', 0.462, 6, 40, 60, 0.8, 1.013)     # T1 at 1 atm
        out['p3_JCO'] = jco_case('p3_JCO', 8, 120, 60, 0.8, 0.4)               # should reproduce j7b_JCO
        out['p4_VEG'] = veg_case('p4_VEG', 0.60, 6, 20, 50, 0.95, 1.013)       # low corner
        out['p5_VEG'] = veg_case('p5_VEG', 0.20, 8, 120, 65, 0.50, 0.40)       # high corner
        out['p6_JCO'] = jco_case('p6_JCO', 6, 60, 50, 0.50, 1.013)             # JCO low corner
        dj = '../job13/pilot/pilot_design.json'
    else:
        n, seed = int(sys.argv[2]), int(sys.argv[3]); rg = RANGES[mode]
        X, dmin = lhs(n, len(rg), seed); sub = mode; os.makedirs('../job13/' + sub, exist_ok=True); G['OUTDIR'] = OUTDIR + sub + '/'
        for i, u in enumerate(X):
            v = {nm: lo + ui * (hi - lo) for (nm, lo, hi), ui in zip(rg, u)}
            name = 'j13%s%03d' % (mode[0], i + 1)
            out[name] = veg_case(name, v['FFA_wt'], v['R'], v['t'], v['T'], v['rec'], v['PT1']) if mode == 'veg' else \
                        jco_case(name, v['R'], v['t'], v['T'], v['rec'], v['PT1'])
        print('LHS maximin distance', round(dmin, 4)); dj = '../job13/%s/%s_design.json' % (sub, sub)
    json.dump(out, open(dj, 'w'), indent=1)
    for k, v in out.items(): print(k, {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items() if kk in ('FFA_wt','R','t','T','rec','PT1','V','Dcol')})
