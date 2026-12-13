"""Paper 4, job 16: Monte Carlo and Sobol uncertainty analysis of the recommended designs.

Designs (Aspen results of job 15): o15c_knee (CWVO), o15b_knee (BFVO), o15j_knee and o15k_knee (JCO),
plus the job 7 base designs j7b_CWVO, j7b_BFVO, j7b_JCO for a paired comparison (common random numbers).
Each sample re-runs the unchanged job 8-11 functions (p4_cost.run_case through p4_cashflow.run_cashflow,
and p4_lcia.run_lcia through p4_lci.run_lci) on copies of the parameter files with the sampled values.

Economic and environmental parameters are sampled separately: the LCA reads the job 8 and job 9 summaries
only for flows (boiler fuel, residue firing), which no sampled price changes.

Usage (from the PC folder root, needs numpy and SALib):
  python results/job16/p4_uncertainty.py [--N 1024] [--nmc 5000] [--root .] [--out results/job16]
"""
import argparse, copy, csv, json, math, os, shutil, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------------------------
# uncertain parameters. dist: ('U', a, b) uniform; ('T', a, mode, b) triangular; ('LU', a, b) log-uniform
# feeds: the feeds a parameter applies to (others ignore it, so it is left out of their problem)
# ---------------------------------------------------------------------------------------------
ALL = ('CWVO', 'BFVO', 'JCO')
TEA = [
    ('oil_waste_USD_t', ('U', 892.0, 1338.0), ('CWVO',), 'UCO FOB Straits 1,115 USD/t (job 8) +/-20 % (job 9 sensitivity range)'),
    ('oil_fresh_USD_t', ('U', 944.0, 1416.0), ('BFVO',), 'soybean oil FOB Paranagua 1,180 USD/t (job 8) +/-20 %'),
    ('oil_jatropha_USD_t', ('T', 473.0, 600.0, 1000.0), ('JCO',), 'Osei et al. (2016) Ghana crude Jatropha oil 473 / 600 / 1000 USD/t'),
    ('FAME0_USD_t', ('U', 1290.0, 1795.0), ALL, 'FAME 0 FOB ARA: 1,288 (Argus, 25 Mar 2025) to 1,543 (5 Nov 2026) and the same step above'),
    ('UCOME_premium_USD_t', ('U', 0.0, 215.0), ('CWVO',), 'UCOME over FAME 0 FOB ARA: 0 (sold as FAME 0) to 215 (Argus, 25 Mar 2025)'),
    ('freight_USD_t', ('U', 30.0, 80.0), ALL, 'Tema-ARA freight and handling, 50 USD/t assumption (job 9), my range'),
    ('methanol_USD_t', ('U', 510.0, 850.0), ALL, 'Methanex APCP 680 USD/t (Dec 2026) +/-25 %'),
    ('K2CO3_USD_t', ('U', 956.0, 1594.0), ALL, 'K2CO3 1,275 USD/t (job 8) +/-25 %'),
    ('H2SO4_USD_t', ('U', 122.5, 227.5), ALL, 'H2SO4 175 USD/t (job 8) +/-30 %'),
    ('glycerol_USD_t', ('T', 300.0, 550.0, 800.0), ALL, 'crude glycerol 550 USD/t (job 9) +/-250'),
    ('K2SO4_USD_t', ('U', 472.5, 787.5), ALL, 'K2SO4 630 USD/t (job 9) +/-25 %'),
    ('capital_factor', ('T', 0.70, 1.00, 1.50), ALL, 'AACE Class 4 estimate accuracy -30 % / +50 % on all equipment (location_factor)'),
    ('maintenance_x_FCI', ('U', 0.02, 0.10), ALL, 'Turton et al. (2018) Table 8.2 range'),
    ('taxes_insurance_x_FCI', ('U', 0.014, 0.05), ALL, 'Turton et al. (2018) Table 8.2 range'),
    ('distribution_x_COM', ('U', 0.02, 0.20), ALL, 'Turton et al. (2018) Table 8.2 range'),
    ('RnD_x_COM', ('U', 0.0, 0.05), ALL, 'Turton 0.05 COM as the upper end; 0 for a licensed small plant (my range)'),
    ('operator_GHS_month', ('U', 2156.0, 4453.0), ALL, 'Paylab Ghana 2026, machine operator, 80 % range'),
    ('energy_price_factor', ('U', 0.75, 1.25), ALL, 'LPG (NPA floor) and electricity (PURC) prices +/-25 %'),
]
LCA = [
    ('methanol_supply_kg_kg', ('U', 0.408, 0.561), ALL, 'methanol supply GHG: JRC proposed Annex V 20.5 g/MJ (0.408) to current 28.2 g/MJ (0.561)'),
    ('soy_oil_kg_kg', ('U', 0.67, 0.94), ('BFVO',), 'soybean oil factor: JRC proposed (eec 14.2 g/MJ) 0.67 to RED II-derived 0.94'),
    ('jatropha_oil_kg_kg', ('T', 0.30, 0.51, 0.90), ('JCO',), 'Jatropha oil factor, job 10 range around Ndong et al. (2009)'),
    ('K2CO3_kg_kg', ('T', 0.34, 0.593, 1.23), ALL, 'K2CO3 GHG, Oppon et al. (2024) value and range'),
    ('H2SO4_kg_kg', ('U', 0.062, 0.2175), ALL, 'H2SO4 GHG: JRC proposed 0.062 to current 0.2175'),
    ('grid_gen_g_kWh', ('U', 400.0, 540.0), ALL, 'Ghana grid generation 469 g/kWh (Ember 2024) +/-15 %'),
    ('ship_intensity_factor', ('U', 0.7, 1.3), ALL, 'tanker and bulk-carrier energy use per t km (JRC) +/-30 %'),
    ('methanol_sea_km', ('U', 5000.0, 12000.0), ALL, 'methanol source to Tema (Trinidad to Middle East), my range around 8,000'),
    ('K2CO3_sea_km', ('U', 10000.0, 20000.0), ALL, 'K2CO3 source to Tema, my range around 18,500'),
    ('UCO_truck_km', ('U', 50.0, 300.0), ('CWVO',), 'waste-oil collection distance, my range around 100 km'),
    ('residue_NOx_g_MJ', ('U', 0.1, 0.5), ALL, 'residue boiler NOx, job 11 range'),
    ('bg_emission_factor', ('LU', 0.33, 3.0), ALL, 'background NOx/SO2 of chemicals, job 11 range factor'),
    ('methanol_CED_MJ_kg', ('U', 30.0, 38.0), ALL, 'methanol fossil CED, job 11 range'),
    ('K2CO3_CED_MJ_kg', ('U', 5.0, 17.0), ALL, 'K2CO3 fossil CED, job 11 range'),
    ('jatropha_CED_MJ_kg', ('U', 1.0, 4.0), ('JCO',), 'Jatropha oil fossil CED, job 11 range'),
    ('FracGASM', ('U', 0.05, 0.21), ('BFVO', 'JCO'), 'IPCC 2019 NH3 volatilisation from organic N (5 % to 21 %)'),
    ('FracLEACH', ('U', 0.0, 0.24), ('BFVO', 'JCO'), 'IPCC 2019 N leaching, dry (0) to wet (0.24) climate'),
    ('P_loss_kg_ha', ('U', 0.2, 2.0), ('BFVO', 'JCO'), 'P loss to water, job 11 range'),
    ('WWT_MCF', ('U', 0.0, 0.2), ALL, 'wastewater methane correction factor, aerobic (0) to IPCC sensitivity 0.2'),
]
TEA_OUT = ['MSP_USD_t', 'MSP_alt_USD_t', 'NPV_MUSD', 'IRR', 'COMd_net_USD_t', 'FCI_MUSD']
LCA_OUT = ['RED_total_g_MJ', 'RED_saving', 'gate_energy_g_MJ', 'CED_MJ_MJ', 'AP_mmolH_MJ', 'EPm_mgN_MJ']

DESIGNS = [('o15c_knee', 'job13/opt15', 'job13_opt15_summary.csv', 'CWVO'),
           ('o15b_knee', 'job13/opt15', 'job13_opt15_summary.csv', 'BFVO'),
           ('o15j_knee', 'job13/opt15', 'job13_opt15_summary.csv', 'JCO'),
           ('o15k_knee', 'job13/ver15b', 'job13_ver15b_summary.csv', 'JCO')]
BASES = [('j7b', 'job7', 'j7b_summary.csv', f) for f in ALL]       # j7b_<FEED>_streams.csv


def params_for(spec, feed):
    return [p for p in spec if feed in p[2]]


def transform(u, dist):
    k = dist[0]
    if k == 'U':
        return dist[1] + u * (dist[2] - dist[1])
    if k == 'LU':
        return math.exp(math.log(dist[1]) + u * (math.log(dist[2]) - math.log(dist[1])))
    a, c, b = dist[1], dist[2], dist[3]          # triangular, inverse CDF
    fc = (c - a) / (b - a)
    return a + math.sqrt(u * (b - a) * (c - a)) if u < fc else b - math.sqrt((1 - u) * (b - a) * (b - c))


def base_value(dist):
    return dist[2] if dist[0] == 'T' else None


# ---------------------------------------------------------------------------------------------
class Chain:
    def __init__(self, root, stage):
        self.root, self.stage = root, stage
        R = os.path.join(root, 'results')
        for j in ('job8', 'job9', 'job10', 'job11'):
            p = os.path.join(R, j)
            if p not in sys.path:
                sys.path.insert(0, p)
        import p4_cost, p4_cashflow, p4_lci, p4_lcia
        self.pc, self.pcf, self.pl, self.pa = p4_cost, p4_cashflow, p4_lci, p4_lcia
        self.Pc = p4_cost.load_params(os.path.join(R, 'job14', 'p4_cost_params_job14.json'))
        self.Pf = p4_cashflow.load(os.path.join(R, 'job9', 'p4_cashflow_params.json'))
        self.Pl = p4_lci.load_params(os.path.join(R, 'job10', 'p4_lci_params.json'))
        self.Pa = p4_lcia.load_params(os.path.join(R, 'job11', 'p4_lcia_params.json'))
        self.S7 = os.path.join(stage, 'results', 'job7')
        for j in ('job7', 'job8', 'job9'):
            os.makedirs(os.path.join(stage, 'results', j), exist_ok=True)
        self.cases = {}

    def add(self, label, sub, summ, feed, stem=None):
        """stage one Aspen case as <label>_<feed> (streams, blocks, own summary file)"""
        R = os.path.join(self.root, 'results')
        stem = stem or label
        n = '%s_%s' % (label, feed)
        for kind in ('streams', 'blocks'):
            shutil.copyfile(os.path.join(R, sub, '%s_%s.csv' % (stem, kind)), os.path.join(self.S7, '%s_%s.csv' % (n, kind)))
        rows = list(csv.DictReader(open(os.path.join(R, sub, summ))))
        r = dict([x for x in rows if x['case'] == stem][0])
        r['case'] = n
        sf = os.path.join(self.S7, '%s_summary.csv' % n)
        with open(sf, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(r.keys()))
            w.writeheader(); w.writerow(r)
        self.cases[n] = {'label': label, 'feed': feed, 'sf': sf}
        return n

    def write_base_summaries(self):
        """job 8 / job 9 summaries at base parameters (the LCI reads flows from them)"""
        j8, j9 = [], []
        for n, c in self.cases.items():
            r = self.pcf.run_cashflow(n, self.S7, self.Pc, self.Pf, summary_file=c['sf'])
            j8.append(r['cost']['summary']); j9.append(r['summary'])
        for rows, j, tag in ((j8, 'job8', 'job8_summary.csv'), (j9, 'job9', 'job9_summary.csv')):
            keys = []
            for r in rows:
                for k in r:
                    if k not in keys:
                        keys.append(k)
            with open(os.path.join(self.stage, 'results', j, tag), 'w', newline='') as f:
                w = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
                w.writeheader()
                for r in rows:
                    w.writerow(r)

    # ---------------- TEA ----------------
    def tea_params(self, x, feed):
        Pc, Pf = copy.deepcopy(self.Pc), copy.deepcopy(self.Pf)
        pr, ff, pp = Pc['prices'], Pc['fixed_cost_factors'], Pf['products']
        g = x.get
        if g('oil_waste_USD_t') is not None: pr['waste_oil_USD_t'] = x['oil_waste_USD_t']
        if g('oil_fresh_USD_t') is not None: pr['fresh_oil_USD_t'] = x['oil_fresh_USD_t']
        if g('oil_jatropha_USD_t') is not None: pr['jatropha_oil_USD_t'] = x['oil_jatropha_USD_t']
        if g('FAME0_USD_t') is not None: pp['FAME_price_USD_t'] = x['FAME0_USD_t'] + x.get('UCOME_premium_USD_t', 0.0)
        if g('freight_USD_t') is not None: pp['FAME_freight_to_market_USD_t'] = x['freight_USD_t']
        for k, kk in (('methanol_USD_t', 'methanol_USD_t'), ('K2CO3_USD_t', 'K2CO3_USD_t'), ('H2SO4_USD_t', 'H2SO4_USD_t'),
                      ('operator_GHS_month', 'operator_GHS_month')):
            if g(k) is not None: pr[kk] = x[k]
        if g('glycerol_USD_t') is not None: pp['glycerol_price_USD_t'] = x['glycerol_USD_t']
        if g('K2SO4_USD_t') is not None: pp['K2SO4_price_USD_t'] = x['K2SO4_USD_t']
        if g('capital_factor') is not None: Pc['basis']['location_factor'] = x['capital_factor']
        for k in ('maintenance_x_FCI', 'taxes_insurance_x_FCI', 'distribution_x_COM', 'RnD_x_COM'):
            if g(k) is not None: ff[k] = x[k]
        if g('energy_price_factor') is not None:
            pr['LPG_GHS_kg'] *= x['energy_price_factor']; pr['electricity_GHS_kWh'] *= x['energy_price_factor']
        return Pc, Pf

    def tea(self, n, x):
        c = self.cases[n]
        Pc, Pf = self.tea_params(x, c['feed'])
        r = self.pcf.run_cashflow(n, self.S7, Pc, Pf, summary_file=c['sf'])
        s = r['summary']
        return {'MSP_USD_t': s['MSP_USD_t'], 'MSP_alt_USD_t': s['MSP_alt_USD_t'], 'NPV_MUSD': s['NPV_USD'] / 1e6,
                'IRR': s['IRR'] if s['IRR'] is not None else float('nan'), 'COMd_net_USD_t': s['net_cost_after_credits_USD_t'],
                'FCI_MUSD': s['FCI_USD'] / 1e6}

    # ---------------- LCA ----------------
    def lca(self, n, x):
        c = self.cases[n]
        feed = c['feed']
        Pl, Pa = copy.deepcopy(self.Pl), copy.deepcopy(self.Pa)
        g = x.get
        kw, lkw = {}, {}
        if g('methanol_supply_kg_kg') is not None: lkw['methanol_supply'] = x['methanol_supply_kg_kg']
        if g('soy_oil_kg_kg') is not None: lkw['feed_factor'] = x['soy_oil_kg_kg']
        if g('jatropha_oil_kg_kg') is not None: lkw['feed_factor'] = x['jatropha_oil_kg_kg']
        if g('K2CO3_kg_kg') is not None: lkw['K2CO3_factor'] = x['K2CO3_kg_kg']
        if g('grid_gen_g_kWh') is not None: lkw['grid'] = x['grid_gen_g_kWh'] / (1 - Pl['energy']['TD_loss_fraction'])
        if g('WWT_MCF') is not None: lkw['mcf'] = x['WWT_MCF']
        if g('H2SO4_kg_kg') is not None: Pl['chemicals_kgCO2e_per_kg']['H2SO4'] = x['H2SO4_kg_kg']
        tr = Pl['transport']
        if g('ship_intensity_factor') is not None:
            for k in ('tanker_FAME_MJ_tkm', 'tanker_vegoil_MJ_tkm', 'bulk_MJ_tkm'):
                tr[k] *= x['ship_intensity_factor']
        if g('methanol_sea_km') is not None: tr['km']['methanol_sea'] = x['methanol_sea_km']
        if g('K2CO3_sea_km') is not None: tr['km']['K2CO3_sea'] = x['K2CO3_sea_km']
        if g('UCO_truck_km') is not None: tr['km']['UCO_collection_truck'] = x['UCO_truck_km']
        if g('residue_NOx_g_MJ') is not None: kw['residue_nox'] = x['residue_NOx_g_MJ']
        if g('bg_emission_factor') is not None: kw['bg_factor'] = x['bg_emission_factor']
        if g('methanol_CED_MJ_kg') is not None: kw['methanol_CED'] = x['methanol_CED_MJ_kg']
        if g('K2CO3_CED_MJ_kg') is not None: kw['K2CO3_CED'] = x['K2CO3_CED_MJ_kg']
        if g('jatropha_CED_MJ_kg') is not None: Pa['CED_fossil']['jatropha_oil_MJ_kg'] = x['jatropha_CED_MJ_kg']
        if g('FracGASM') is not None: kw['frac_gasm'] = x['FracGASM']
        if g('FracLEACH') is not None: kw['frac_leach'] = x['FracLEACH']
        if g('P_loss_kg_ha') is not None: kw['p_loss'] = x['P_loss_kg_ha']
        a = self.pa.run_lcia(feed, Pa, Pl, root=self.stage, prefix=c['label'], lci_kw=lkw, **kw)
        l = a['_r']
        return {'RED_total_g_MJ': l['RED_total_g_MJ'], 'RED_saving': l['RED_saving'], 'gate_energy_g_MJ': l['gate_energy_g_MJ'],
                'CED_MJ_MJ': a['CED_WtG_energy_per_MJ'], 'AP_mmolH_MJ': a['AP_WtG_energy_per_MJ'] * 1e3,
                'EPm_mgN_MJ': a['EPm_WtG_energy_per_MJ'] * 1e6}


def evaluate(chain, n, spec, U, fn, outs):
    Y = np.empty((U.shape[0], len(outs)))
    for i, u in enumerate(U):
        x = {p[0]: transform(float(ui), p[1]) for p, ui in zip(spec, u)}
        r = fn(n, x)
        Y[i] = [r[k] for k in outs]
    return Y


def write_rows(path, rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.dirname(os.path.dirname(HERE)))
    ap.add_argument('--out', default=HERE)
    ap.add_argument('--N', type=int, default=1024)
    ap.add_argument('--nmc', type=int, default=5000)
    ap.add_argument('--seed', type=int, default=1601)
    ap.add_argument('--only', default='all', help='all | det | mc | sobol')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chain(a.root, os.path.join(a.out, 'stage'))
    names = [ch.add(*d) for d in DESIGNS] + [ch.add(*b, stem='j7b_%s' % b[3]) for b in BASES]
    ch.write_base_summaries()
    write_rows(os.path.join(a.out, 'job16_parameters.csv'),
               [{'group': g, 'parameter': p[0], 'distribution': p[1][0],
                 'values': ' / '.join('%g' % v for v in p[1][1:]), 'feeds': ' '.join(p[2]), 'source': p[3]}
                for g, S in (('TEA', TEA), ('LCA', LCA)) for p in S])

    # deterministic: base parameters and the JRC proposed Annex V scenario
    det = []
    for n in names:
        feed = ch.cases[n]['feed']
        r = {'case': n, 'scenario': 'base parameters'}
        r.update(ch.tea(n, {})); r.update(ch.lca(n, {}))
        det.append(r)
        x = {'methanol_supply_kg_kg': 0.408, 'H2SO4_kg_kg': 0.062}
        if feed == 'BFVO':
            x['soy_oil_kg_kg'] = 0.67
        r2 = {'case': n, 'scenario': 'JRC proposed Annex V values'}
        r2.update(ch.lca(n, x))
        det.append(r2)
    write_rows(os.path.join(a.out, 'job16_deterministic.csv'), det)
    print('deterministic done')
    if a.only == 'det':
        return

    from scipy.stats import qmc
    from SALib.sample import sobol as ssobol
    from SALib.analyze import sobol as asobol

    # Monte Carlo per feed: one LHS over all parameters of that feed, shared by base and optimised designs
    if a.only in ('all', 'mc'):
        summ = []
        for fi, feed in enumerate(ALL):
            ts, ls = params_for(TEA, feed), params_for(LCA, feed)
            U = qmc.LatinHypercube(d=len(ts) + len(ls), seed=a.seed + fi).random(a.nmc)
            Ut, Ul = U[:, :len(ts)], U[:, len(ts):]
            fc = [n for n in names if ch.cases[n]['feed'] == feed]
            cols = {}
            for p, k in zip(ts + ls, range(U.shape[1])):
                cols[p[0]] = [transform(float(u), p[1]) for u in U[:, k]]
            for n in fc:
                t0 = time.time()
                Yt = evaluate(ch, n, ts, Ut, ch.tea, TEA_OUT)
                Yl = evaluate(ch, n, ls, Ul, ch.lca, LCA_OUT)
                for j, k in enumerate(TEA_OUT): cols['%s__%s' % (n, k)] = Yt[:, j]
                for j, k in enumerate(LCA_OUT): cols['%s__%s' % (n, k)] = Yl[:, j]
                print('MC', n, '%.0f s' % (time.time() - t0))
            np.savez_compressed(os.path.join(a.out, 'job16_mc_%s.npz' % feed), **{k: np.asarray(v) for k, v in cols.items()})
            keys = list(cols.keys())
            with open(os.path.join(a.out, 'job16_mc_%s.csv' % feed), 'w', newline='') as f:
                w = csv.writer(f); w.writerow(keys)
                for i in range(a.nmc):
                    w.writerow(['%.6g' % cols[k][i] for k in keys])
        print('MC done')

    if a.only in ('all', 'sobol'):
        rows = []
        for n in names:
            if not n.startswith('o15'):
                continue
            feed = ch.cases[n]['feed']
            for grp, spec, fn, outs in (('TEA', params_for(TEA, feed), ch.tea, TEA_OUT), ('LCA', params_for(LCA, feed), ch.lca, LCA_OUT)):
                prob = {'num_vars': len(spec), 'names': [p[0] for p in spec], 'bounds': [[0.0, 1.0]] * len(spec)}
                X = ssobol.sample(prob, a.N, calc_second_order=False, seed=a.seed)
                t0 = time.time()
                Y = evaluate(ch, n, spec, X, fn, outs)
                print('Sobol', n, grp, X.shape[0], 'runs %.0f s' % (time.time() - t0))
                np.save(os.path.join(a.out, 'job16_sobol_Y_%s_%s.npy' % (n, grp)), Y)
                for j, k in enumerate(outs):
                    y = Y[:, j]
                    if not np.all(np.isfinite(y)) or np.std(y) == 0:
                        continue
                    S = asobol.analyze(prob, y, calc_second_order=False, seed=a.seed)
                    for i, p in enumerate(spec):
                        rows.append({'case': n, 'group': grp, 'output': k, 'parameter': p[0],
                                     'S1': S['S1'][i], 'S1_conf': S['S1_conf'][i], 'ST': S['ST'][i], 'ST_conf': S['ST_conf'][i]})
        write_rows(os.path.join(a.out, 'job16_sobol_indices.csv'), rows)
        print('Sobol done')


if __name__ == '__main__':
    main()
