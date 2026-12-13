"""Job 13 version of export_job7.py: SUB = pilot | veg | jco. Writes results/job13/<SUB>/. Export job 7 probe files to CSV for costing (job 8) and LCA (jobs 10-12).
Per case: <case>_streams.csv (stream, substream, component, kg/h, plus T, P, total), <case>_blocks.csv (duties in kW),
and one summary table job7_summary.csv. Usage: python3 export_job7.py PREFIX (e.g. j7b_)."""
import re, sys, json, csv, os
SUB = sys.argv[1]; J = '../job13/%s/' % SUB; OUT = '../../results/job13/%s/' % SUB; PFX = SUB + '_'
os.makedirs(OUT, exist_ok=True)
des = json.load(open(J + SUB + '_design.json'))
FEEDS = ['OILIN','MEOHIN','CATIN','ACIDIN','WATERIN','ESMEOHF','ESACID1','ESACID2','ESACID3']
PRODS = ['FAMEPROD','RESID','GLYPUR','ORGPH','SALT','CO2VENT','WASHWAT','CATPRG','GLYWW','ESWASTE']
KW = 4.184e-3   # cal/s to kW
MW = dict(TG=885.43, FAME=296.49, FFA=282.46, MEOH=32.04, GLY=92.09)
def parse(f):
    S, B, P, st = {}, {}, {}, None
    txt = open(f).read()
    per = re.search(r"PER_ERROR=(\S+)", txt); per = per.group(1) if per else 'n/a'
    for l in txt.splitlines():
        m = re.match(r"--- stream (\S+)\s+T=(\S+)\s+total kg/h=(\S+)", l)
        if m: st = m.group(1); S[st] = dict(T=m.group(2), tot=m.group(3), c={}); continue
        m = re.match(r"\s+(MIX|CIS)\s+(\S+)\s+([-\d.eE+]+)", l)
        if m and st: S[st]['c'][(m.group(1), m.group(2))] = float(m.group(3)); continue
        m = re.match(r"--- block (\S+)\s*(.*)", l)
        if m:
            st = None; B[m.group(1)] = {k: (float(v), u) for k, v, u in re.findall(r"(\w+)=(\S+) \[([^\]]*)\]", m.group(2))}; continue
        m = re.match(r"--- pres (\S+) (\S+)", l)
        if m: st = None; P[m.group(1)] = m.group(2)
    return per, S, B, P
def comp(S, s, c, ss='MIX'): return S.get(s, {'c': {}})['c'].get((ss, c), 0.0)
def tot(S, s): return sum(S[s]['c'].values()) if s in S else 0.0
rows = []
for case, d in des.items():
    f = J + case + '.probe.txt'
    if not os.path.exists(f): continue
    per, S, B, P = parse(f)
    with open(OUT + case + '_streams.csv', 'w', newline='') as h:
        w = csv.writer(h); w.writerow(['stream', 'T_C', 'P_bar', 'total_kg_h', 'substream', 'component', 'kg_h'])
        for s in sorted(S):
            for (ss, c), v in sorted(S[s]['c'].items()):
                w.writerow([s, S[s]['T'], P.get(s, ''), S[s]['tot'], ss, c, '%.5f' % v])
    duty = {}
    with open(OUT + case + '_blocks.csv', 'w', newline='') as h:
        w = csv.writer(h); w.writerow(['block', 'quantity', 'value', 'unit', 'kW'])
        for b in sorted(B):
            for k, (v, u) in B[b].items():
                kw = v * KW if u == 'cal/sec' else ''
                w.writerow([b, k, v, u, ('%.3f' % kw) if kw != '' else ''])
                if u == 'cal/sec' and k in ('QCALC', 'COND_DUTY', 'REB_DUTY'): duty[(b, k)] = kw
    fin = sum(tot(S, s) for s in FEEDS if s in S); fout = sum(tot(S, s) for s in PRODS if s in S)
    tgin = comp(S, 'OILIN', 'TG'); fame = comp(S, 'FAMEPROD', 'FAME')
    fame_rx = comp(S, 'RXLIQ', 'FAME') - comp(S, 'R0LIQ', 'FAME')
    conv = fame_rx / (3 * tgin / MW['TG'] * MW['FAME']) * 100
    gp = comp(S, 'GLYPUR', 'GLY') / tot(S, 'GLYPUR') * 100
    fresh = comp(S, 'MEOHIN', 'MEOH') + comp(S, 'ESMEOHF', 'MEOH')
    ww = sum(tot(S, s) for s in ('WASHWAT', 'GLYWW', 'ESWASTE') if s in S)
    heat = sum(v for (b, k), v in duty.items() if v > 0 and b not in ('CATSEP','WASH','SOAPSEP','FAMEPUR','SALTSEP'))
    cool = sum(v for (b, k), v in duty.items() if v < 0 and b not in ('CATSEP','WASH','SOAPSEP','FAMEPUR','SALTSEP','D1','ORGDEC'))
    his = J + case + '_run.his'; ht = open(his, errors='ignore').read() if os.path.exists(his) else ''
    nwarn = len(re.findall(r'\*\* WARNING', ht)); nerr = len(re.findall(r'\*\* *ERROR|SEVERE ERROR', ht))
    last = {}
    for m in re.finditer(r"LOOP (\S+) ITER .*", ht): last[m.group(1)] = m.group(0)
    conv_ok = int(all('*** CONVERGED' in v for v in last.values())) if last else ''
    r = dict(case=case, PER_ERROR=per, his_errors=nerr, his_warnings=nwarn, last_pass_converged=conv_ok,
             s_FFA_wt=d['FFA_wt'], s_R=d['R'], s_t_min=d['t'], s_T_C=d['T'], s_rec=d['rec'], s_PT1_bar=d['PT1'],
             T1BOT_T_C=S.get('T1BOT', {}).get('T', ''), T1_D_kg_h=round(tot(S, 'MEOHREC'), 3), GLYDRY_D_kg_h=round(tot(S, 'GLYREC'), 3), oil_kg_h=round(tot(S, 'OILIN'), 2), FFA_kg_h=round(comp(S, 'OILIN', 'FFA'), 3),
             ratio='1:%g' % d['R'], t_min=d['t'], a=d['a'], phi=round(d['phi'], 5),
             FAME_kg_h=round(fame, 2), FAME_t_y=round(fame * 8, 0), conv_R1_pct=round(conv, 2),
             glycerol_kg_h=round(comp(S, 'GLYPUR', 'GLY'), 2), glycerol_purity_wt=round(gp, 2),
             MeOH_fresh_kg_h=round(fresh, 2), MeOH_kg_per_t_FAME=round(fresh / fame * 1000, 1),
             MeOH_R1_kg_h=round(comp(S, 'R0LIQ', 'MEOH'), 2), water_R1_feed_kg_h=round(comp(S, 'R0LIQ', 'H2O'), 2),
             K2CO3_makeup_kg_h=round(comp(S, 'CATIN', 'K2CO3', 'CIS'), 3), K2CO3_purge_kg_h=round(comp(S, 'CATPRG', 'K2CO3', 'CIS'), 3),
             H2SO4_kg_h=round(sum(comp(S, s, 'H2SO4') for s in ('ACIDIN','ESACID1','ESACID2','ESACID3')), 3),
             K2SO4_kg_h=round(comp(S, 'SALT', 'K2SO4', 'CIS'), 3), CO2_kg_h=round(tot(S, 'CO2VENT'), 3),
             wash_water_kg_h=round(tot(S, 'WATERIN'), 2), wastewater_kg_h=round(ww, 2),
             ESWASTE_kg_h=round(tot(S, 'ESWASTE'), 2), resid_kg_h=round(tot(S, 'RESID'), 2), org_phase_kg_h=round(tot(S, 'ORGPH'), 2),
             reactor_V_m3=round(d['V'], 3), reactor_D_m=d['D'], reactor_L_m=round(d['L'], 3),
             heating_kW=round(heat, 1), cooling_kW=round(cool, 1),
             mass_in=round(fin, 3), mass_out=round(fout, 3), closure_pct=round((fout - fin) / fin * 100, 4))
    for (b, k), v in sorted(duty.items()):
        if b in ('T1', 'GLYDRY', 'ESCOL', 'GLYFL', 'COOL1', 'R1', 'R0', 'GLYCND', 'NEUTR', 'ESR1', 'ESR2', 'ESR3'):
            r['%s_%s_kW' % (b, k.replace('_DUTY', '').replace('QCALC', 'Q'))] = round(v, 2)
    rows.append(r)
keys = []
for r in rows:
    for k in r:
        if k not in keys: keys.append(k)
with open(OUT + 'job13_' + SUB + '_summary.csv', 'w', newline='') as h:
    w = csv.DictWriter(h, fieldnames=keys); w.writeheader(); [w.writerow(r) for r in rows]
for r in rows: print(r)
