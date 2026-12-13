# Job 7: base case per feed at its thesis optimum, 10,000 t/y FAME (1250 kg/h at 8000 h/y).
# Built from p4_base_stage2c.inp. Common changes: glycerol-flash vapour recycled (GLYCND then MIXCAT),
# phi as a function of methanol ratio, Albuquerque (2019) Table 4.12 NRTL2 DG/MG pairs, design spec on R1 methanol.
import re, math, sys, json
B = len(sys.argv) > 1 and sys.argv[1] == 'b'   # batch b: rescaled feeds and methanol drying column on the recycled vapour
SCALE = json.load(open('job7_scale.json')) if B else {}
DRY = json.load(open('job7_dryer.json')) if B else {}
PFX = 'j7b_' if B else 'j7_'
src = open('p4_base_stage2c.inp').read()
k50=[0.050,0.110,0.215,1.228,0.242,0.007]; Ea=[13145,9932,19860,14639,6421,9588]; order=[0,2,4,1,3,5]
PHI6 = 0.03575558; B8 = 10.544        # phi(R) = PHI6 for R<=6, PHI6*B8**((R-6)/2) above (job 7 fit to thesis Table 8)
MTG, MFFA, MME, MK2, MH2SO4, MFAME = 885.43, 282.46, 32.04, 138.21, 98.08, 296.49
def phiR(R): return PHI6 if R <= 6 else PHI6 * B8 ** ((R - 6) / 2.0)
def ctot(R): return (1 + R) / (0.957 + R * MME / 791.4)
NRTL2 = """    ; Albuquerque (2019) Table 4.12, NRTL2 (source column: original UNIFAC); 1 MEOH 2 TG 3 DG 4 MG 5 FAME 6 GLY
    BPVAL MEOH DG    -8.21   3364.24 0.30 0 0 0 200 600
    BPVAL DG MEOH    12.18  -4000.54 0.30 0 0 0 200 600
    BPVAL MEOH MG    -3.77    369.60 0.30 0 0 0 200 600
    BPVAL MG MEOH     9.81  -1451.04 0.30 0 0 0 200 600
    BPVAL TG DG      -0.61    179.83 0.30 0 0 0 200 600
    BPVAL DG TG       0.51     -2.36 0.30 0 0 0 200 600
    BPVAL TG MG      -1.55    730.00 0.30 0 0 0 200 600
    BPVAL MG TG       1.24    380.55 0.30 0 0 0 200 600
    BPVAL DG MG      -0.75    230.10 0.30 0 0 0 200 600
    BPVAL MG DG       0.85     30.82 0.30 0 0 0 200 600
    BPVAL DG FAME     3.47  -1308.95 0.30 0 0 0 200 600
    BPVAL FAME DG    -3.33   1397.38 0.30 0 0 0 200 600
    BPVAL DG GLY     -0.04   1461.45 0.30 0 0 0 200 600
    BPVAL GLY DG      5.40   2600.53 0.30 0 0 0 200 600
    BPVAL MG FAME    -0.39    149.94 0.30 0 0 0 200 600
    BPVAL FAME MG     0.03    666.10 0.30 0 0 0 200 600
    BPVAL MG GLY     -0.34    538.51 0.30 0 0 0 200 600
    BPVAL GLY MG      2.81    621.58 0.30 0 0 0 200 600
"""
def rep(s, a, b, cnt=1):
    assert s.count(a) == cnt, (a[:60], s.count(a)); return s.replace(a, b)

def build(name, title, tg, ffa, R, tmin, a, conv, nrtl2=True, ds=True, fresh_guess=None, jatropha=None, dry=None):
    s = src
    s = s.replace(s.splitlines()[0], "TITLE '%s'" % title)
    # recycle of glycerol-flash vapour: condense (vacuum pump discharge to 1.5 bar) and return to the methanol mixer
    s = rep(s, "BLOCK MIXCAT IN=MEOHIN CATIN CATREC MEOHREC OUT=CATMIX", "BLOCK MIXCAT IN=MEOHIN CATIN CATREC MEOHREC GLYREC OUT=CATMIX")
    s = rep(s, "    BLOCK ORGDEC IN=GLYLIQ OUT=ORGPH GLYPUR", "    BLOCK ORGDEC IN=GLYLIQ OUT=ORGPH GLYPUR\n    BLOCK GLYCND IN=GLYVAP OUT=GLYREC")
    if dry:
        s = rep(s, "    BLOCK GLYCND IN=GLYVAP OUT=GLYREC", "    BLOCK GLYCND IN=GLYVAP OUT=GLYCON\n    BLOCK GLYDRY IN=GLYCON OUT=GLYREC GLYWW")
        s = rep(s, "BLOCK ORGDEC DECANTER", """; Methanol drying column on the condensed flash vapour: methanol overhead to the mixer, water (with traces of
; glycerol, FFA and FAME) to wastewater. Without it the water formed by FFA neutralisation builds up in the methanol loop.
BLOCK GLYDRY RADFRAC
    PARAM NSTAGE=8
    COL-CONFIG CONDENSER=TOTAL REBOILER=KETTLE
    FEEDS GLYCON 4
    PRODUCTS GLYREC 1 L / GLYWW 8 L
    P-SPEC 1 1.0
    COL-SPECS MASS-D=%.3f MOLE-RR=2.0

BLOCK ORGDEC DECANTER""" % dry)
    s = rep(s, "BLOCK ORGDEC DECANTER", "; Glycerol-flash vapour: vacuum pump to 1.5 bar and total condensation, returned to the methanol mixer\nBLOCK GLYCND HEATER\n    PARAM TEMP=35 PRES=1.5\n\nBLOCK ORGDEC DECANTER")
    if nrtl2:
        s = rep(s, "    BPVAL GLY H2O    -0.70    324.23 0.20 0 0 0 200 600\n", "    BPVAL GLY H2O    -0.70    324.23 0.20 0 0 0 200 600\n" + NRTL2)
    nTG = tg / MTG; nM = R * nTG; Ct = ctot(R); ph = phiR(R)
    # feeds
    s = rep(s, "MASS-FLOW TG 1244.2 / FFA 5.78", "MASS-FLOW TG %.3f / FFA %.4f" % (tg, ffa))
    oil = tg + ffa
    if jatropha: oil = jatropha['ejco_mass']; ffa_r = jatropha['ejco_ffa']
    else: ffa_r = ffa
    charge = 0.04 * oil; used = ffa_r / MFFA / 2 * MK2
    s = rep(s, "MASS-FLOW K2CO3 11.13", "MASS-FLOW K2CO3 %.3f" % (0.2 * charge + 0.8 * used))
    s = rep(s, "MASS-FLOW K2CO3 38.9", "MASS-FLOW K2CO3 %.3f" % (0.8 * (charge - used)))
    s = rep(s, "MASS-FLOW H2SO4 1.06", "MASS-FLOW H2SO4 %.4f" % (ffa_r / MFFA / 2 * MH2SO4 * 1.05))
    s = rep(s, "MASS-FLOW H2O 125.0", "MASS-FLOW H2O %.2f" % (0.1 * oil))
    unreac = (nM - 3 * nTG * conv) * MME; D = 0.905 * unreac
    s = rep(s, "COL-SPECS MASS-D=125.0 MOLE-RR=1.0", "COL-SPECS MASS-D=%.2f MOLE-RR=1.0" % D)
    s = rep(s, "MASS-FLOW MEOH 124.8 / H2O 0.2", "MASS-FLOW MEOH %.2f" % D)
    fresh = fresh_guess if fresh_guess else nM * MME - D - 0.05 * unreac - (jatropha['ejco_meoh'] if jatropha else 0)
    s = rep(s, "MASS-FLOW MEOH 146.6", "MASS-FLOW MEOH %.3f" % fresh)
    # reactor: V = n_tot / C_tot * t (ideal mixing basis); L/D about 5
    V = (nTG + nM) / Ct * tmin / 60.0
    Dm = round((4 * V / (math.pi * 5)) ** (1 / 3.0) / 0.05) * 0.05; L = V / (math.pi * Dm * Dm / 4)
    s = rep(s, "LENGTH=4.185 DIAM=0.6", "LENGTH=%.4f DIAM=%.2f" % (L, Dm))
    for i in range(6):
        j = order[i]; k = k50[j] / 60 * a * (ph if j == 5 else 1) * Ct ** 2
        s = re.sub(r"RATE-CON %d PRE-EXP=\S+ ACT-ENERGY=\S+ T-REF=323.15" % (i + 1),
                   "RATE-CON %d PRE-EXP=%.6g ACT-ENERGY=%.6g T-REF=323.15" % (i + 1, k, Ea[j] * 4184.0), s)
    s = s.replace("C_tot = 5.8354 kmol/m3", "C_tot = %.4f kmol/m3 (oil:methanol 1:%g)" % (Ct, R))
    s = s.replace("(a = 13.93, fitted in Paper 4 to\n; thesis yields)", "(a = %g, fitted in Paper 4 to\n; thesis yields)" % a)
    s = s.replace("factor phi = 0.03576.", "factor phi = %.5f (phi(R), job 7)." % ph)
    if ds:
        s = rep(s, "STREAM-REPOR MOLEFLOW MASSFLOW MASSFRAC", """; Fresh methanol make-up set so that R1 sees oil:methanol 1:%g (kmol/h)
DESIGN-SPEC MEOHDS
    DEFINE FM MOLE-FLOW STREAM=R0LIQ SUBSTREAM=MIXED COMPONENT=MEOH
    SPEC "FM" TO "%.5f"
    TOL-SPEC "%s"
    VARY MOLE-FLOW STREAM=MEOHIN SUBSTREAM=MIXED COMPONENT=MEOH
    LIMITS "0.2" "25"

STREAM-REPOR MOLEFLOW MASSFLOW MASSFRAC""" % (R, nM, "0.005" if R > 6 else "0.002"))
    if jatropha: s = jatropha['fn'](s)
    open('../job7/' + name + '.inp', 'w').write(s)
    _ = dry
    return dict(name=name, tg=tg, ffa=ffa, R=R, t=tmin, a=a, phi=ph, Ctot=Ct, V=V, D=Dm, L=L, Dcol=D, charge=charge, fresh0=fresh)

def jat_fn(s0, sc):
    # acid esterification section from gen_stage2d_jatropha.py, scaled by sc; settler and column lightly tuned
    s = s0
    s = rep(s, "    BLOCK R0 IN=OILIN CATMIX OUT=R0OUT", """    BLOCK ESMIX IN=ESMEOHF ESREC OUT=ESMEOHT
    BLOCK ESSPL IN=ESMEOHT OUT=ESM1 ESM2 ESM3
    BLOCK ESMX1 IN=OILIN ESM1 ESACID1 OUT=ESFD1
    BLOCK ESR1 IN=ESFD1 OUT=ESOUT1
    BLOCK ESS1 IN=ESOUT1 OUT=ESLAY1 ESOIL1
    BLOCK ESMX2 IN=ESOIL1 ESM2 ESACID2 OUT=ESFD2
    BLOCK ESR2 IN=ESFD2 OUT=ESOUT2
    BLOCK ESS2 IN=ESOUT2 OUT=ESLAY2 ESOIL2
    BLOCK ESMX3 IN=ESOIL2 ESM3 ESACID3 OUT=ESFD3
    BLOCK ESR3 IN=ESFD3 OUT=ESOUT3
    BLOCK ESS3 IN=ESOUT3 OUT=ESLAY3 EJCO
    BLOCK ESLAYM IN=ESLAY1 ESLAY2 ESLAY3 OUT=ESLAYT
    BLOCK ESCOL IN=ESLAYT OUT=ESREC ESWASTE
    BLOCK R0 IN=EJCO CATMIX OUT=R0OUT""")
    fa = [5.679, 5.679 * 0.6125, 5.679 * 0.6125 ** 2]
    mm = [2.25 * f / 100 * 1250 * sc for f in fa]; ha = [0.05 * f / 100 * 1250 * sc for f in fa]
    meoh_cons = 71.0 * sc * (1 - 0.6125 ** 3) / MFFA * MME
    # Light tuning: in steady state waste methanol = fresh - consumed (~6.5 sc) - carried into EJCO (~7.2 sc).
    # Stage 2d (fresh 30, D 290) lost 16.6 kg/h; fresh 17 sc with D 303 sc leaves about 3 kg/h in ESWASTE.
    fresh = 17.0 * sc; Dcol = 303.0 * sc
    st = "; Esterification: fresh methanol make-up and per-pass H2SO4 (0.05 g H2SO4 and 2.25 g MeOH per %FFA per g oil, thesis p. 82)\n"
    st += "STREAM ESMEOHF\n    SUBSTREAM MIXED TEMP=25 PRES=1.5\n    MASS-FLOW MEOH %.3f\n\n" % fresh
    st += "STREAM ESREC\n    SUBSTREAM MIXED TEMP=45 PRES=1.5\n    MASS-FLOW MEOH %.3f\n\n" % Dcol
    for i in range(3):
        st += "STREAM ESACID%d\n    SUBSTREAM MIXED TEMP=25 PRES=1.5\n    MASS-FLOW H2SO4 %.4f\n\n" % (i + 1, ha[i])
    s = rep(s, "STREAM ACIDIN", st + "STREAM ACIDIN")
    bl = "BLOCK ESMIX MIXER\n    PARAM PRES=1.5\n\nBLOCK ESSPL FSPLIT\n    MASS-FLOW ESM1 %.3f\n    MASS-FLOW ESM2 %.3f\n" % (mm[0], mm[1])
    for i in (1, 2, 3):
        bl += """
BLOCK ESMX%d MIXER
    PARAM PRES=1.5

; Per-pass FFA conversion 0.3875 reproduces the thesis FFA fall 5.679 to 1.31 %% over three passes, 60 C, 1 h each.
BLOCK ESR%d RSTOIC
    PARAM TEMP=60 PRES=1.5
    STOIC 1 MIXED FFA -1 / MEOH -1 / FAME 1 / H2O 1
    CONV 1 MIXED FFA 0.3875

; Simplified settler: methanol-acid-water layer withdrawn (90 %% of the methanol, all acid and water).
BLOCK ESS%d SEP
    FRAC STREAM=ESLAY%d SUBSTREAM=MIXED COMPS=MEOH H2SO4 H2O FRACS=0.9 1.0 1.0
""" % (i, i, i, i)
    bl += """
BLOCK ESLAYM MIXER
    PARAM PRES=1.5

BLOCK ESCOL RADFRAC
    PARAM NSTAGE=10
    COL-CONFIG CONDENSER=TOTAL REBOILER=KETTLE
    FEEDS ESLAYT 5
    PRODUCTS ESREC 1 L / ESWASTE 10 L
    P-SPEC 1 1.0
    COL-SPECS MASS-D=%.3f MOLE-RR=1.5

""" % Dcol
    s = rep(s, "BLOCK R0 RSTOIC", bl + "BLOCK R0 RSTOIC")
    s = s.replace("; Waste cottonseed oil (CWVO): acid value 0.920 mg KOH/g, FFA 0.462 wt%", "; Raw Jatropha oil (JCO): acid value 11.298 mg KOH/g, FFA 5.679 wt%")
    return s

FEEDS = {  # name: (FFA wt%, oil:methanol R, time min, a, ODE conversion guess, label)
 'CWVO': (0.462, 6, 40, 13.93, 0.98702, 'Waste cottonseed oil, AV 0.920'),
 'SWVO': (0.547, 6, 80, 13.93, 0.98702, 'Waste soybean oil, AV 1.088'),
 'BFVO': (0.222, 6, 120, 13.93, 0.98702, 'Blend of fresh oils, AV 0.441'),
 'BWVO': (0.511, 6, 120, 13.93, 0.98702, 'Blend of waste oils, AV 1.017'),
 'EJCO': (1.31, 8, 120, 0.1650, 0.95315, 'Esterified Jatropha oil fed directly, FFA 1.31 wt%'),
}
out = {}
for f, (w, R, t, a, cv, lab) in FEEDS.items():
    sc = SCALE.get(f, 1.0)
    tg = 1250.0 / (3 * cv * 0.998 * MFAME) * MTG * sc     # oil so that FAME product is about 1250 kg/h
    tg_tot = tg / (1 - w / 100); ffa = tg_tot - tg
    out[PFX + f] = build(PFX + f, 'Paper 4 job 7 base case %s (%s), 1:%g, %g min, 60 C, 10 kt/y FAME' % (f, lab, R, t), tg, ffa, R, t, a, cv, dry=(0.96 * DRY[f] if DRY else None))
# CWVO variants for the effect of each change
if not B: out['j7_CWVO_noNRTL2'] = build('j7_CWVO_noNRTL2', 'job 7 CWVO without NRTL2 DG/MG pairs', out['j7_CWVO']['tg'], out['j7_CWVO']['ffa'], 6, 40, 13.93, 0.98702, nrtl2=False)
# Jatropha with esterification: 1:8 on TG at R1, a_EJCO refit with phi(8)
scj = SCALE.get('JCO', 1.0) * 1250.0 / 1193.4 * (0.94315 / 0.95315) ** -1 * 0.99
jinfo = dict(ejco_mass=1259.94 * scj, ejco_ffa=16.31 * scj, ejco_meoh=7.2 * scj, fn=lambda s: jat_fn(s, scj))
out[PFX + 'JCO'] = build(PFX + 'JCO', 'Paper 4 job 7 base case raw Jatropha (AV 11.298) with 3-pass acid esterification, 1:8, 120 min, 60 C, 10 kt/y FAME',
                      1179.01 * scj, 70.99 * scj, 8, 120, 0.1650, 0.95315, jatropha=jinfo, dry=(0.96 * DRY['JCO'] if DRY else None))
for k in out: out[k].pop('fn', None)
json.dump(out, open('../job7/' + PFX + 'design.json', 'w'), indent=1)
for k, v in out.items(): print(k, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items() if kk != 'name'})
