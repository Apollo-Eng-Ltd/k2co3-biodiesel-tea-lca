# Job 15: Aspen check of the designs chosen by NSGA-II on the GPR surrogates.
# Re-uses the job 13 build (gen_job13.py: veg_case / jco_case) unchanged; only the inputs differ.
# Usage (run in aspen/flowsheet):  python3 gen_job15.py DESIGNS.json [SUB]   (SUB default opt15; infill round: inf15)
# The JSON is a list of {"name", "feed": "VEG"|"JCO", "FFA_wt" (veg only), "R", "t", "T", "rec", "PT1"}.
# Writes ../job13/opt15/<name>.inp and ../job13/opt15/opt15_design.json (so export_job13.py opt15 works).
import sys, json, os
L = {'__name__': 'gen13lib'}
exec(open('gen_job13.py').read(), L)
SUB = sys.argv[2] if len(sys.argv) > 2 else 'opt15'
os.makedirs('../job13/' + SUB, exist_ok=True)
L['G']['OUTDIR'] = L['OUTDIR'] + SUB + '/'
out = {}
for v in json.load(open(sys.argv[1])):
    n = v['name']
    if v['feed'] == 'VEG':
        out[n] = L['veg_case'](n, v['FFA_wt'], v['R'], v['t'], v['T'], v['rec'], v['PT1'])
    else:
        out[n] = L['jco_case'](n, v['R'], v['t'], v['T'], v['rec'], v['PT1'])
json.dump(out, open('../job13/%s/%s_design.json' % (SUB, SUB), 'w'), indent=1)
for k, v in out.items():
    print(k, {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items() if kk in ('feed', 'FFA_wt', 'R', 't', 'T', 'rec', 'PT1', 'V', 'Dcol')})
