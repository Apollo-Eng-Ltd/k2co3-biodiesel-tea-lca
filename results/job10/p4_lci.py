"""Paper 4, job 10: life cycle inventory and GWP screening for the K2CO3 biodiesel cases.

Reads job 7 stream CSVs, job 8 cost summary (utilities) and job 9 summary (residue firing).
Writes per-case LCI tables, a GWP contribution table and a summary under four ways of
handling the co-products. Stdlib only; runs on Python 3.10 and 3.14.

Usage: python results/job10/p4_lci.py            (all six j7b cases)
From Python: run_lci(case, P, root)  ->  dict
"""
import csv, json, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CASES = ['CWVO', 'SWVO', 'BFVO', 'BWVO', 'EJCO', 'JCO']
FEED_TYPE = {'CWVO': 'waste_oil', 'SWVO': 'waste_oil', 'BWVO': 'waste_oil', 'BFVO': 'fresh_oil',
             'EJCO': 'jatropha_oil', 'JCO': 'jatropha_oil'}
H_PER_Y = 8000.0
MW = {'FAME': 296.49, 'MEOH': 32.04, 'CO2': 44.01}
CO2_PER_FAME = MW['CO2'] / MW['FAME']      # fossil methoxy carbon in methyl oleate


def load_params(path=None):
    return json.load(open(path or os.path.join(HERE, 'p4_lci_params.json')))


def read_streams(path):
    d = collections.defaultdict(lambda: collections.defaultdict(float))
    for r in csv.DictReader(open(path)):
        try:
            d[r['stream']][r['component']] += float(r['kg_h'])
        except (TypeError, ValueError):
            pass
    return d


def row(path, case):
    for r in csv.DictReader(open(path)):
        if r['case'] == case:
            return {k: (float(v) if _isnum(v) else v) for k, v in r.items()}
    raise KeyError(case)


def _isnum(v):
    try:
        float(v); return True
    except (TypeError, ValueError):
        return False


def tot(s):
    return sum(s.values())


def run_lci(case, P, root=ROOT, prefix='j7b', mcf=None, methanol_supply=None, feed_factor=None,
            K2CO3_factor=None, grid=None, purge_fertiliser=False):
    S = read_streams(os.path.join(root, 'results', 'job7', '%s_%s_streams.csv' % (prefix, case)))
    J8 = row(os.path.join(root, 'results', 'job8', 'job8_summary.csv'), '%s_%s' % (prefix, case))
    J9 = row(os.path.join(root, 'results', 'job9', 'job9_summary.csv'), '%s_%s' % (prefix, case))
    b, fs, ch, en, tr, ut, ws = (P['basis'], P['feedstock_kgCO2e_per_kg_oil'], P['chemicals_kgCO2e_per_kg'],
                                 P['energy'], P['transport'], P['utilities'], P['waste'])
    LHV = b['LHV_MJ_kg']
    ftype = FEED_TYPE[case]
    esterif = 'ESWASTE' in S

    # ---------------- foreground flows, kg/h ----------------
    F = collections.OrderedDict()
    oil = tot(S['OILIN'])
    meoh = S['MEOHIN']['MEOH'] + (S['ESMEOHF']['MEOH'] if esterif else 0.0)
    k2co3 = S['CATIN']['K2CO3']
    acid = S['ACIDIN']['H2SO4'] + (sum(S['ESACID%d' % i]['H2SO4'] for i in (1, 2, 3)) if esterif else 0.0)
    wash = S['WATERIN']['H2O']
    fame = S['FAMEPROD']['FAME']
    gly = S['GLYPUR']
    co2v = S['CO2VENT']['CO2']
    ww = collections.defaultdict(float)
    for s in ('WASHWAT', 'GLYWW'):
        for c, v in S[s].items():
            ww[c] += v
    res = collections.defaultdict(float)
    for s in ('RESID', 'ORGPH'):
        for c, v in S[s].items():
            res[c] += v
    purge = S['CATPRG']['K2CO3']
    salt = S['SALT']['K2SO4']
    es = S['ESWASTE'] if esterif else {}

    # utilities (job 8 basis)
    steam = J8['steam_kg_h']
    boiler_MJ = steam * ut['steam_dh_kJ_kg'] / ut['boiler_eff'] / 1000.
    res_used_MJ = J9['bp_residue_fuel_used_MJ_h']
    lpg_MJ = max(boiler_MJ - res_used_MJ, 0.0)
    fburn = J9['bp_residue_burned_fraction']
    Qc = J8['cooling_kW']
    cw_circ_m3 = Qc * 3600. / (4.18 * ut['cw_dT_K']) / 1000.
    cw_kWh = cw_circ_m3 * ut['cw_kWh_per_m3']
    cw_make_kg = Qc * 3600. / ut['cw_evap_kJ_kg'] * ut['cw_cycles'] / (ut['cw_cycles'] - 1)
    elec = J8['electricity_kW'] + cw_kWh

    # ---- inventory table (per hour) ----
    F['oil feed, kg'] = oil
    F['methanol, kg'] = meoh
    F['K2CO3, kg'] = k2co3
    F['H2SO4, kg'] = acid
    F['wash water, kg'] = wash
    F['boiler make-up water, kg'] = ut['boiler_makeup'] * steam
    F['cooling-tower make-up water, kg'] = cw_make_kg
    F['electricity (process), kWh'] = J8['electricity_kW']
    F['electricity (cooling water), kWh'] = cw_kWh
    F['steam, kg'] = steam
    F['boiler fuel, MJ'] = boiler_MJ
    F['  of which residue, MJ'] = res_used_MJ
    F['  of which LPG, MJ'] = lpg_MJ
    F['FAME product, kg'] = fame
    F['glycerol product, kg'] = tot(gly)
    F['K2SO4 product, kg'] = salt
    F['K2CO3 purge (waste), kg'] = purge
    F['organic residue, kg'] = tot(res)
    F['  burned in boiler, kg'] = tot(res) * fburn
    F['  surplus to incineration, kg'] = tot(res) * (1 - fburn)
    F['wastewater, kg'] = tot(ww)
    F['  methanol in wastewater, kg'] = ww['MEOH']
    F['esterification acid waste, kg'] = tot(es)
    F['CO2 vented (carbonate), kg'] = co2v

    # COD of wastewater
    cod = sum(v * ws['COD_kg_per_kg'].get(c, 0.0) for c, v in ww.items())
    F['wastewater COD, kg'] = cod

    # transport, t km/h
    T = collections.OrderedDict()
    km = tr['km']
    t = lambda kg: kg / 1000.
    if ftype == 'waste_oil':
        T['feed truck'] = (t(oil) * km['UCO_collection_truck'], 'truck')
    elif ftype == 'fresh_oil':
        T['feed sea'] = (t(oil) * km['fresh_oil_sea_Paranagua_Tema'], 'tanker_vegoil')
        T['feed truck'] = (t(oil) * km['port_to_plant_truck'], 'truck')
    T['methanol sea'] = (t(meoh) * km['methanol_sea'], 'tanker_FAME')
    T['K2CO3 sea'] = (t(k2co3) * km['K2CO3_sea'], 'bulk')
    T['H2SO4 sea'] = (t(acid) * km['H2SO4_sea'], 'tanker_FAME')
    T['chemicals truck'] = (t(meoh + k2co3 + acid) * km['port_to_plant_truck'], 'truck')
    T['waste truck'] = (t(purge + tot(res) * (1 - fburn) + tot(es)) * km['waste_truck'], 'truck')
    T['FAME truck to port'] = (t(fame) * km['port_to_plant_truck'], 'truck')
    T['FAME sea to Rotterdam'] = (t(fame) * km['FAME_sea_Tema_Rotterdam'], 'tanker_FAME')
    mode_g = {'truck': tr['truck_MJ_tkm'] * en['diesel_g_MJ'], 'tanker_FAME': tr['tanker_FAME_MJ_tkm'] * en['HFO_g_MJ'],
              'tanker_vegoil': tr['tanker_vegoil_MJ_tkm'] * en['HFO_g_MJ'], 'bulk': tr['bulk_MJ_tkm'] * en['HFO_g_MJ']}
    for k, (tkm, m) in T.items():
        F['transport %s, t km' % k] = tkm
    tg = {k: tkm * mode_g[m] / 1000. for k, (tkm, m) in T.items()}   # kg CO2e/h

    # ---------------- GWP contributions, kg CO2e/h ----------------
    gfac = grid if grid is not None else en['grid_generation_g_kWh'] / (1 - en['TD_loss_fraction'])
    ff = feed_factor if feed_factor is not None else fs[ftype]
    msup = methanol_supply if methanol_supply is not None else ch['methanol_supply']
    kf = K2CO3_factor if K2CO3_factor is not None else ch['K2CO3']
    m = mcf if mcf is not None else ws['WWT_MCF']
    fossil_res = (res['FAME'] * CO2_PER_FAME + res['MEOH'] * ch['methanol_fossil_C_CO2'])
    bio_comb = (en['biofuel_combustion_CH4_g_GJ'] * b['GWP_CH4_biogenic'] + en['biofuel_combustion_N2O_g_GJ'] * b['GWP_N2O']) * 1e-6
    ww_fossil = ww['MEOH'] * ch['methanol_fossil_C_CO2'] + ww['FAME'] * CO2_PER_FAME
    G = collections.OrderedDict()
    G['oil supply'] = oil * ff
    G['oil transport'] = tg.get('feed truck', 0.0) + tg.get('feed sea', 0.0)
    G['methanol supply'] = meoh * msup
    G['K2CO3 supply'] = k2co3 * kf
    G['H2SO4 supply'] = acid * ch['H2SO4']
    G['chemicals transport'] = tg['methanol sea'] + tg['K2CO3 sea'] + tg['H2SO4 sea'] + tg['chemicals truck']
    G['electricity'] = elec * gfac / 1000.
    G['LPG (supply + combustion)'] = lpg_MJ * (en['LPG_combustion_g_MJ'] + en['LPG_upstream_g_MJ']) / 1000.
    G['residue firing (fossil C, CH4, N2O)'] = fossil_res * fburn + res_used_MJ * bio_comb
    G['carbonate CO2 vent'] = co2v
    G['wastewater treatment'] = cod * ws['WWT_kWh_per_kg_COD'] * gfac / 1000. + cod * ws['WWT_Bo_kgCH4_kgCOD'] * m * b['GWP_CH4_biogenic'] + ww_fossil
    G['solid and hazardous waste'] = fossil_res * (1 - fburn) + es.get('MEOH', 0.0) * ch['methanol_fossil_C_CO2'] + tg['waste truck']
    if purge_fertiliser:
        G['K2CO3 purge as fertiliser (credit)'] = -purge * (2 * 39.098 / 138.21) / (39.098 / 74.55) * ch['KCl_for_credit']
    gate = sum(G.values())
    dist = tg['FAME truck to port'] + tg['FAME sea to Rotterdam']
    use_fossil = fame * CO2_PER_FAME

    # ---------------- co-product handling ----------------
    E_fame = fame * b['FAME_LHV_MJ_kg']
    E_gly = sum(v * LHV.get(c, 0.0) for c, v in gly.items())
    pr = P['prices_for_economic_allocation_USD_t']
    V_fame, V_gly, V_salt = t(fame) * pr['FAME'], t(tot(gly)) * pr['glycerol'], t(salt) * pr['K2SO4']
    share = {'energy': E_fame / (E_fame + E_gly),
             'economic': V_fame / (V_fame + V_gly + V_salt),
             'none': 1.0}
    credit_SE = E_gly * en['HFO_g_MJ'] / 1000. + salt * (2 * 39.098 / 174.26) / (39.098 / 74.55) * ch['KCl_for_credit']
    g_MJ = lambda kg: kg / E_fame * 1000.
    out = collections.OrderedDict()
    out['case'] = case
    out['FAME_kg_h'] = fame
    out['FAME_MJ_h'] = E_fame
    out['glycerol_MJ_h'] = E_gly
    out['share_energy'] = share['energy']
    out['share_economic'] = share['economic']
    out['gate_unallocated_kgCO2e_per_t'] = gate / t(fame)
    for k in ('energy', 'economic', 'none'):
        out['gate_%s_g_MJ' % k] = g_MJ(gate * share[k])
    out['gate_sysexp_g_MJ'] = g_MJ(gate - credit_SE)
    out['distribution_g_MJ'] = g_MJ(dist)
    out['use_fossil_methoxy_g_MJ'] = g_MJ(use_fossil)
    out['WtW_energy_g_MJ'] = out['gate_energy_g_MJ'] + out['distribution_g_MJ'] + out['use_fossil_methoxy_g_MJ']

    # RED II: methanol at full factor (covers its fossil C); methanol-derived CO2 not counted again; eu = 0
    methanol_derived = fossil_res + ww_fossil + es.get('MEOH', 0.0) * ch['methanol_fossil_C_CO2']
    pre = gate + meoh * ch['methanol_fossil_C_CO2'] - methanol_derived   # supply + all fossil C of methanol (JRC full factor 1.932 kg/kg)
    if purge_fertiliser:
        pre -= G['K2CO3 purge as fertiliser (credit)']
    E_red = g_MJ(pre * share['energy'] + dist)
    out['RED_eec_g_MJ'] = g_MJ(G['oil supply'] * share['energy'])
    out['RED_total_g_MJ'] = E_red
    out['RED_saving'] = (b['fossil_comparator_g_MJ'] - E_red) / b['fossil_comparator_g_MJ']
    out['RED_meets_65pct'] = out['RED_saving'] >= b['RED_saving_threshold_new_plants']

    # ---------------- checks ----------------
    m_in = oil + meoh + k2co3 + acid + wash
    m_out = fame + tot(gly) + co2v + tot(ww) + tot(res) + purge + salt + tot(es)
    out['check_mass_in_kg_h'] = m_in
    out['check_mass_out_kg_h'] = m_out
    out['check_mass_closure_pct'] = (m_out - m_in) / m_in * 100
    meoh_out = sum(S[s]['MEOH'] for s in ('FAMEPROD', 'GLYPUR', 'WASHWAT', 'GLYWW', 'RESID', 'ORGPH', 'ESWASTE', 'CO2VENT'))
    fame_out = sum(S[s]['FAME'] for s in ('FAMEPROD', 'GLYPUR', 'WASHWAT', 'GLYWW', 'RESID', 'ORGPH'))
    out['check_methanol_C_closure_pct'] = (meoh_out + fame_out * MW['MEOH'] / MW['FAME'] - meoh) / meoh * 100
    out['check_boiler_MJ_vs_job9_pct'] = (boiler_MJ - J9['bp_boiler_fuel_MJ_h']) / J9['bp_boiler_fuel_MJ_h'] * 100
    out['grid_g_kWh'] = gfac
    out['_F'] = F
    out['_G'] = G
    out['_T'] = T
    return out


def write_csv(path, rows, fields):
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in fields})


def main(argv=None):
    P = load_params()
    outdir = HERE
    summ, contrib = [], []
    for case in CASES:
        r = run_lci(case, P)
        tf = r['FAME_kg_h'] / 1000.
        rows = [{'item': k, 'per_h': round(v, 5), 'per_t_FAME': round(v / tf, 5), 'per_MJ_FAME': v / r['FAME_MJ_h']}
                for k, v in r['_F'].items()]
        write_csv(os.path.join(outdir, 'j7b_%s_lci.csv' % case), rows, ['item', 'per_h', 'per_t_FAME', 'per_MJ_FAME'])
        c = {'case': case}
        for k, v in r['_G'].items():
            c[k] = round(v / tf, 3)
        c['total gate (unallocated)'] = round(sum(r['_G'].values()) / tf, 3)
        contrib.append(c)
        summ.append({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items() if not k.startswith('_')})
    keys = list(contrib[0].keys())
    for c in contrib:
        for k in c:
            if k not in keys:
                keys.append(k)
    write_csv(os.path.join(outdir, 'job10_gwp_contrib_kgCO2e_per_t.csv'), contrib, keys)
    write_csv(os.path.join(outdir, 'job10_summary.csv'), summ, list(summ[0].keys()))
    for s in summ:
        print(s['case'], 'gate unalloc %.0f kg/t | energy %.1f econ %.1f none %.1f SE %.1f g/MJ | WtW %.1f | RED %.1f (%.0f %%) | mass %.4f%% MeOH-C %.3f%% boiler %.2f%%' % (
            s['gate_unallocated_kgCO2e_per_t'], s['gate_energy_g_MJ'], s['gate_economic_g_MJ'], s['gate_none_g_MJ'],
            s['gate_sysexp_g_MJ'], s['WtW_energy_g_MJ'], s['RED_total_g_MJ'], s['RED_saving'] * 100,
            s['check_mass_closure_pct'], s['check_methanol_C_closure_pct'], s['check_boiler_MJ_vs_job9_pct']))


if __name__ == '__main__':
    main(sys.argv[1:])
