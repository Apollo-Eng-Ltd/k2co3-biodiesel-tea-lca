"""One-at-a-time GWP sensitivity for job 10 (gate, energy allocation, and RED II total), g CO2e/MJ FAME."""
import os, sys, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p4_lci import run_lci, load_params, HERE, FEED_TYPE

P = load_params()
cases = (sys.argv[1] if len(sys.argv) > 1 else 'CWVO,BFVO,JCO').split(',')
coal_full = 300.0 * 19.9 / 1000.          # Methanol Institute (2022): coal route about 300 g/MJ incl. end-of-life C
scen = [('base', {}),
        ('methanol from coal', {'methanol_supply': coal_full - P['chemicals_kgCO2e_per_kg']['methanol_fossil_C_CO2']}),
        ('grid 0.30 kg/kWh', {'grid': 300.0}),
        ('grid 0.70 kg/kWh', {'grid': 700.0}),
        ('K2CO3 low', {'K2CO3_factor': P['chemicals_kgCO2e_per_kg']['K2CO3_range'][0]}),
        ('K2CO3 high', {'K2CO3_factor': P['chemicals_kgCO2e_per_kg']['K2CO3_range'][1]}),
        ('WWT anaerobic lagoon MCF 0.2', {'mcf': P['waste']['WWT_MCF_sens']}),
        ('K2CO3 purge used as fertiliser', {'purge_fertiliser': True}),
        ('oil factor low', 'low'), ('oil factor high', 'high')]
rows = []
for c in cases:
    ft = FEED_TYPE[c]
    for name, kw in scen:
        if kw in ('low', 'high'):
            rng = P['feedstock_kgCO2e_per_kg_oil'].get(ft + '_range')
            if not rng:
                continue
            kw = {'feed_factor': rng[0] if kw == 'low' else rng[1]}
        r = run_lci(c, P, **kw)
        rows.append({'case': c, 'scenario': name, 'gate_energy_g_MJ': round(r['gate_energy_g_MJ'], 2),
                     'RED_total_g_MJ': round(r['RED_total_g_MJ'], 2), 'RED_saving_pct': round(r['RED_saving'] * 100, 1)})
with open(os.path.join(HERE, 'job10_sensitivity.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
for r in rows:
    print('%-5s %-32s gate %6.2f  RED %6.2f  saving %5.1f %%' % (r['case'], r['scenario'], r['gate_energy_g_MJ'], r['RED_total_g_MJ'], r['RED_saving_pct']))
