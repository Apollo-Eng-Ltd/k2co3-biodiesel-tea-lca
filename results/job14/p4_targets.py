"""Paper 4, job 14 stage 1: training targets for the surrogate.

Runs the job 8 (cost), job 9 (cash flow), job 10 (LCI) and job 11 (LCIA) scripts, unchanged,
on the job 13 Aspen cases. Each case is staged under results/job14/stage/results/job7 as
<case>_<FEED>_streams.csv / _blocks.csv (the feed label is read from the name suffix), with a
staging summary row; the job 8 and job 9 summaries the LCI needs are written to
stage/results/job8 and job9. Base outputs of jobs 7-12 are not touched.

Usage (from the PC folder root):
  python results/job14/p4_targets.py pilot        # p1_CWVO and p3_JCO check against jobs 8-11
  python results/job14/p4_targets.py veg          # 150 cases x CWVO and BFVO
  python results/job14/p4_targets.py jco          # 100 cases as JCO
Stdlib only; Python 3.10 and 3.14.
"""
import csv, os, sys, shutil, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
R = os.path.join(ROOT, 'results')
for j in ('job8', 'job9', 'job10', 'job11'):
    sys.path.insert(0, os.path.join(R, j))
import p4_cost as pc
import p4_cashflow as pcf
import p4_lci as pl
import p4_lcia as pa

STAGE = os.path.join(HERE, 'stage')
S7, S8, S9 = (os.path.join(STAGE, 'results', j) for j in ('job7', 'job8', 'job9'))
INPUTS = {'veg': ['s_FFA_wt', 's_R', 's_t_min', 's_T_C', 's_rec', 's_PT1_bar'],
          'jco': ['s_R', 's_t_min', 's_T_C', 's_rec', 's_PT1_bar']}


def rows(path):
    return list(csv.DictReader(open(path)))


def write_csv(path, rs, keys=None):
    keys = keys or list(rs[0].keys())
    for r in rs:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
        w.writeheader()
        for r in rs:
            w.writerow({k: r.get(k, '') for k in keys})


def stage(sub, jobs):
    """jobs: list of (aspen_case, feed[, source_file_stem]). Copies CSVs, writes the staging summary."""
    for d in (S7, S8, S9):
        os.makedirs(d, exist_ok=True)
    src = os.path.join(R, 'job13', sub)
    summ = {r['case']: r for r in rows(os.path.join(src, 'job13_%s_summary.csv' % sub))}
    out, smap = [], {}
    for j in jobs:
        c, feed = j[0], j[1]
        stem = j[2] if len(j) > 2 else c
        n = '%s_%s' % (c, feed)
        for kind in ('streams', 'blocks'):
            shutil.copyfile(os.path.join(src, '%s_%s.csv' % (stem, kind)), os.path.join(S7, '%s_%s.csv' % (n, kind)))
        r = dict(summ[stem]); r['case'] = n; out.append(r); smap[c] = summ[stem]
    sf = os.path.join(S7, 'stage_%s_summary.csv' % sub)
    write_csv(sf, out)
    return sf, smap


def run(sub, jobs, tag):
    Pc = pc.load_params(os.path.join(HERE, 'p4_cost_params_job14.json'))   # job 8 params + MP steam rule
    Pf = pcf.load(os.path.join(R, 'job9', 'p4_cashflow_params.json'))
    Pl = pl.load_params()
    Pa = pa.load_params()
    sf, summ = stage(sub, jobs)
    j8, j9, fails = [], [], []
    for j in jobs:
        c, feed = j[0], j[1]
        n = '%s_%s' % (c, feed)
        try:
            res = pcf.run_cashflow(n, S7, Pc, Pf, summary_file=sf)
            j8.append(res['cost']['summary']); j9.append(res['summary'])
        except Exception as e:
            fails.append((n, 'cost/cashflow', repr(e)))
    write_csv(os.path.join(S8, 'job8_summary.csv'), j8)
    write_csv(os.path.join(S9, 'job9_summary.csv'), j9)
    J8 = {r['case']: r for r in j8}; J9 = {r['case']: r for r in j9}
    table = []
    for j in jobs:
        c, feed = j[0], j[1]
        n = '%s_%s' % (c, feed)
        if n not in J9:
            continue
        try:
            a = pa.run_lcia(feed, Pa, Pl, root=STAGE, prefix=c)
        except Exception as e:
            fails.append((n, 'lci/lcia', repr(e))); continue
        l, s, k, t = a['_r'], summ[c], J8[n], J9[n]
        row = {'case': c, 'feed': feed}
        for x in INPUTS.get(sub, []):
            row[x] = float(s[x])
        row.update({
            'MSP_USD_t': t['MSP_USD_t'], 'MSP_alt_USD_t': t['MSP_alt_USD_t'], 'NPV_MUSD': t['NPV_USD'] / 1e6,
            'FCI_MUSD': k['FCI_grassroots_USD'] / 1e6, 'COM_USD_t': k['COM_USD_per_t_FAME'],
            'COMd_net_USD_t': t['COMd_USD_t'], 'byproduct_credit_USD_t': t['revenue_byproducts_USD_t'],
            'RED_total_g_MJ': l['RED_total_g_MJ'], 'RED_saving': l['RED_saving'],
            'gate_energy_g_MJ': l['gate_energy_g_MJ'], 'WtW_energy_g_MJ': l['WtW_energy_g_MJ'],
            'CED_MJ_MJ': a['CED_WtG_energy_per_MJ'], 'AP_mol_MJ': a['AP_WtG_energy_per_MJ'],
            'EPm_kgN_MJ': a['EPm_WtG_energy_per_MJ'],
            'conv_pct': float(s['conv_R1_pct']), 'FAME_kg_h': float(s['FAME_kg_h']),
            'MeOH_kg_t': float(s['MeOH_kg_per_t_FAME']), 'heating_kW': k['heating_kW'],
            'aspen_heating_kW': float(s['heating_kW']), 'T1BOT_T_C': float(s['T1BOT_T_C']), 'MP_steam_kW': k['MP_steam_kW'], 'MP_steam_units': k['MP_steam_units'], 'K2CO3_makeup_kg_h': float(s['K2CO3_makeup_kg_h']),
            'check_mass_closure_pct': l['check_mass_closure_pct'], 'check_MeOH_C_closure_pct': l['check_methanol_C_closure_pct'],
            'check_boiler_vs_job9_pct': l['check_boiler_MJ_vs_job9_pct']})
        table.append(row)
    write_csv(os.path.join(HERE, 'job14_%s_targets.csv' % tag), table)
    with open(os.path.join(HERE, 'job14_%s_failures.json' % tag), 'w') as f:
        json.dump(fails, f, indent=1)
    print(tag, 'rows', len(table), 'failures', len(fails))
    return table, fails


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'pilot':
        run('pilot', [('pilp1', 'CWVO', 'p1_CWVO'), ('pilp3', 'JCO', 'p3_JCO')], 'pilot')
    elif mode == 'veg':
        cs = [r['case'] for r in rows(os.path.join(R, 'job13', 'veg', 'job13_veg_summary.csv'))]
        run('veg', [(c, f) for f in ('CWVO', 'BFVO') for c in cs], 'veg')
    elif mode == 'jco':
        cs = [r['case'] for r in rows(os.path.join(R, 'job13', 'jco', 'job13_jco_summary.csv'))]
        run('jco', [(c, 'JCO') for c in cs], 'jco')
