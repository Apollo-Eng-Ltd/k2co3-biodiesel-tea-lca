"""Paper 4, job 11: impact assessment beyond GWP for the K2CO3 biodiesel cases.

Builds on job 10 (results/job10/p4_lci.py): takes its foreground inventory and adds
fossil cumulative energy demand (CED), water consumption, acidification (EF 3.1) and
freshwater and marine eutrophication (EF 3.x), with open factors only. Also runs the
land-use-change (LUC) sensitivity on GWP for Jatropha and soybean oil.

Usage:  python results/job11/p4_lcia.py          (all six j7b cases, writes CSVs)
From Python: run_lcia(case, Pa, Pl, **overrides) -> dict
Stdlib only; Python 3.10 and 3.14.
"""
import csv, json, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'results', 'job10'))
from p4_lci import run_lci, read_streams, row, load_params as load_lci_params, CASES, FEED_TYPE  # noqa: E402

CATS = ['GWP', 'CED', 'AP', 'EPm', 'EPf', 'WC']
UNITS = {'GWP': 'kg CO2e', 'CED': 'MJ', 'AP': 'mol H+ eq', 'EPm': 'kg N eq', 'EPf': 'kg P eq', 'WC': 'm3'}
MW_SO2_H2SO4 = 64.06 / 98.08
MW_NH3_N = 17.03 / 14.007


def load_params(path=None):
    return json.load(open(path or os.path.join(HERE, 'p4_lcia_params.json')))


def _imp(nox=0.0, so2=0.0, nh3=0.0, n_water=0.0, p_water=0.0, p_soil=0.0, cf=None):
    """Emissions in kg -> (AP, EPm, EPf)."""
    a, m, f = cf['AP_molH_per_kg'], cf['EPm_kgN_per_kg'], cf['EPf_kgP_per_kg']
    AP = so2 * a['SO2'] + nox * a['NOx'] + nh3 * a['NH3']
    EPm = nox * m['NOx_air'] + nh3 * m['NH3_air'] + n_water * m['N_water']
    EPf = p_water * f['P_water'] + p_soil * f['P_soil']
    return AP, EPm, EPf


def agri_per_kg_oil(kind, Pa, frac_leach=None, frac_gasm=None, p_loss=None):
    """Non-GWP burdens of 1 kg crude oil at the mill. Returns dict CED, AP, EPm, EPf, WC (m3) and emissions."""
    ag, ced, cf = Pa['agriculture'], Pa['CED_fossil'], Pa['characterisation']
    ip = ag['IPCC']
    fu = Pa['fuel_emissions_g_per_MJ_fuel']
    bg = Pa['background_emissions_g_per_kg']
    tr_MJ_tkm = 0.81
    if kind == 'jatropha_oil':
        d = ag['jatropha']
        leach = ip['FracLEACH_wet'] if frac_leach is None else frac_leach
        gasm = ip['FracGASM'] if frac_gasm is None else frac_gasm
        Nmin, Norg = d['N_mineral_kg_ha_y'], d['N_organic_kg_ha_y']
        nh3 = (Nmin * ip['FracGASF'] + Norg * gasm) * MW_NH3_N
        n_w = (Nmin + Norg) * leach
        truck_MJ = d['seed_kg_ha_y'] / 1000. * d['seed_truck_km'] * tr_MJ_tkm
        nox = (truck_MJ * fu['truck_diesel']['NOx'] + Nmin * bg['N_fertiliser_per_kg_N']['NOx']) / 1000.
        so2 = (truck_MJ * fu['truck_diesel']['SO2'] + d['P2O5_mineral_kg_ha_y'] * bg['P2O5_fertiliser']['SO2']) / 1000.
        pw = d['P_loss_water_kg_ha_y'] if p_loss is None else p_loss
        AP, EPm, EPf = _imp(nox, so2, nh3, n_w, pw, cf=cf)
        k = d['alloc_to_oil'] / d['oil_kg_ha_y']
        out = {'CED': ced['jatropha_oil_MJ_kg'], 'AP': AP * k, 'EPm': EPm * k, 'EPf': EPf * k,
               'WC': d['blue_water_m3_ha_y'] * k}
    elif kind == 'fresh_oil':
        d = ag['soybean']
        leach = ip['FracLEACH_wet']          # Brazilian soy belt is a wet climate; dry-climate case applies to Jatropha only
        nh3 = d['N_mineral_kg_ha_y'] * ip['FracGASF'] * MW_NH3_N
        n_w = (d['N_mineral_kg_ha_y'] + d['N_residue_kg_ha_y']) * leach
        truck_MJ = d['beans_kg_ha_y'] / 1000. * d['bean_truck_km'] * tr_MJ_tkm
        diesel = d['field_diesel_MJ_ha_y']
        crush_MJ = d['crush_fossil_MJ_per_kg_beans'] * d['beans_kg_ha_y']
        nox = (diesel * fu['tractor_diesel']['NOx'] + truck_MJ * fu['truck_diesel']['NOx'] +
               crush_MJ * fu['gas_boiler']['NOx'] + d['N_mineral_kg_ha_y'] * bg['N_fertiliser_per_kg_N']['NOx']) / 1000.
        so2 = (diesel * fu['tractor_diesel']['SO2'] + truck_MJ * fu['truck_diesel']['SO2'] +
               d['P2O5_kg_ha_y'] * bg['P2O5_fertiliser']['SO2']) / 1000.
        pw = d['P_loss_water_kg_ha_y'] if p_loss is None else p_loss
        AP, EPm, EPf = _imp(nox, so2, nh3, n_w, pw, cf=cf)
        fe = ced['fertiliser_MJ_per_kg']
        CED_ha = ((diesel + truck_MJ) * ced['diesel_MJ_per_MJ'] + crush_MJ * ced['natural_gas_MJ_per_MJ'] +
                  d['N_mineral_kg_ha_y'] * fe['N'] + d['P2O5_kg_ha_y'] * fe['P2O5'] + d['K2O_kg_ha_y'] * fe['K2O'] +
                  d['pesticide_ai_kg_ha_y'] * fe['pesticide_ai'])
        WC_ha = d['blue_water_m3_ha_y'] + d['crush_water_kg_per_kg_beans'] * d['beans_kg_ha_y'] / 1000.
        k = d['alloc_oil_energy'] / (d['beans_kg_ha_y'] * d['oil_mass_fraction'])
        out = {'CED': CED_ha * k, 'AP': AP * k, 'EPm': EPm * k, 'EPf': EPf * k, 'WC': WC_ha * k}
    else:
        out = {'CED': 0.0, 'AP': 0.0, 'EPm': 0.0, 'EPf': 0.0, 'WC': 0.0}
    return out


def luc_kg_per_kg_oil(kind, scen, Pa):
    """RED II el per kg oil (kg CO2e/kg oil, before FAME/glycerol allocation) and eB flag."""
    L = Pa['LUC']
    crop = 'jatropha' if kind == 'jatropha_oil' else 'soybean'
    act = L[crop]['actual']
    ref = L[crop]['scenarios'][scen]
    CSA = act['SOC'] * act['FLU'] + act['CVEG']
    CSR = ref['SOC'] * ref['FLU'] + ref['CVEG']
    ag = Pa['agriculture']
    if crop == 'jatropha':
        k = ag['jatropha']['alloc_to_oil'] / ag['jatropha']['oil_kg_ha_y']
    else:
        s = ag['soybean']
        k = s['alloc_oil_energy'] / (s['beans_kg_ha_y'] * s['oil_mass_fraction'])
    el = (CSR - CSA) * 3.664 / 20. * 1000. * k        # kg CO2e per kg oil
    return el, CSR, CSA, bool(ref.get('eB', False))


def run_lcia(case, Pa, Pl, root=ROOT, prefix='j7b', cf_nox_marine=None, frac_leach=None, frac_gasm=None,
             p_loss=None, residue_nox=None, bg_factor=1.0, methanol_CED=None, K2CO3_CED=None,
             hydro_evap=False, scrub=0.99, lci_kw=None):
    lci_kw = lci_kw or {}
    r = run_lci(case, Pl, root=root, prefix=prefix, **lci_kw)
    F, T, G = r['_F'], r['_T'], r['_G']
    S = read_streams(os.path.join(root, 'results', 'job7', '%s_%s_streams.csv' % (prefix, case)))
    J9 = row(os.path.join(root, 'results', 'job9', 'job9_summary.csv'), '%s_%s' % (prefix, case))
    cf = json.loads(json.dumps(Pa['characterisation']))
    if cf_nox_marine is not None:
        cf['EPm_kgN_per_kg']['NOx_air'] = cf_nox_marine
    fu, gr, ced, bg, wat = (Pa['fuel_emissions_g_per_MJ_fuel'], Pa['grid'], Pa['CED_fossil'],
                            Pa['background_emissions_g_per_kg'], Pa['water_consumption_kg_per_kg'])
    tr, ut = Pl['transport'], Pl['utilities']
    ftype = FEED_TYPE[case]

    # ---- per-unit factors ----
    mode_MJ = {'truck': tr['truck_MJ_tkm'], 'tanker_FAME': tr['tanker_FAME_MJ_tkm'],
               'tanker_vegoil': tr['tanker_vegoil_MJ_tkm'], 'bulk': tr['bulk_MJ_tkm']}

    def leg(name):                       # -> dict of category burdens for one transport leg (per h)
        if name not in T:
            return collections.Counter()
        tkm, mode = T[name]
        MJ = tkm * mode_MJ[mode]
        if mode == 'truck':
            e, c = fu['truck_diesel'], ced['diesel_MJ_per_MJ']
        else:
            e, c = fu['ship_HFO'], ced['HFO_MJ_per_MJ']
        AP, EPm, EPf = _imp(MJ * e['NOx'] / 1000., MJ * e['SO2'] / 1000., cf=cf)
        return collections.Counter({'CED': MJ * c, 'AP': AP, 'EPm': EPm, 'EPf': EPf})

    TDf = 1.0 / (1 - gr['TD_loss_fraction'])
    fuel_gen = 3.6 / gr['thermal_eff']
    th = gr['gas_share'] + gr['liquid_share']
    kWh = {'CED': th * fuel_gen * gr['fuel_upstream_CED'] * TDf}
    nox_kWh = (gr['gas_share'] * fu['gas_power']['NOx'] + gr['liquid_share'] * fu['liquid_power']['NOx']) * fuel_gen * TDf / 1000.
    so2_kWh = (gr['gas_share'] * fu['gas_power']['SO2'] + gr['liquid_share'] * fu['liquid_power']['SO2']) * fuel_gen * TDf / 1000.
    kWh['AP'], kWh['EPm'], kWh['EPf'] = _imp(nox_kWh, so2_kWh, cf=cf)
    kWh['WC'] = th * gr['thermal_water_L_per_kWh_gen'] * TDf / 1000.
    if hydro_evap:
        kWh['WC'] += gr['hydro_share'] * gr['akosombo_kpong_share_of_hydro'] * gr['hydro_reservoir_m3_per_kWh'] * TDf

    def chem(name, kg, ced_kg):
        b = bg[name]
        AP, EPm, EPf = _imp(kg * b['NOx'] * bg_factor / 1000., kg * b['SO2'] * bg_factor / 1000., cf=cf)
        return collections.Counter({'CED': kg * ced_kg, 'AP': AP, 'EPm': EPm, 'EPf': EPf,
                                    'WC': kg * wat[name] / 1000.})

    C = collections.OrderedDict()
    oil = F['oil feed, kg']
    a = agri_per_kg_oil(ftype, Pa, frac_leach, frac_gasm, p_loss)
    C['oil supply'] = collections.Counter({k: oil * a[k] for k in ('CED', 'AP', 'EPm', 'EPf', 'WC')})
    C['oil transport'] = leg('feed truck') + leg('feed sea')
    C['methanol supply'] = chem('methanol', F['methanol, kg'], methanol_CED if methanol_CED is not None else ced['methanol_MJ_kg'])
    C['K2CO3 supply'] = chem('K2CO3', F['K2CO3, kg'], K2CO3_CED if K2CO3_CED is not None else ced['K2CO3_MJ_kg'])
    C['H2SO4 supply'] = chem('H2SO4', F['H2SO4, kg'], ced['H2SO4_MJ_kg'])
    C['chemicals transport'] = leg('methanol sea') + leg('K2CO3 sea') + leg('H2SO4 sea') + leg('chemicals truck')
    elec = F['electricity (process), kWh'] + F['electricity (cooling water), kWh']
    C['electricity'] = collections.Counter({k: elec * v for k, v in kWh.items()})
    lpg = F['  of which LPG, MJ']
    AP, EPm, EPf = _imp(lpg * fu['gas_boiler']['NOx'] / 1000., cf=cf)
    C['LPG (supply + combustion)'] = collections.Counter({'CED': lpg * ced['LPG_MJ_per_MJ'], 'AP': AP, 'EPm': EPm, 'EPf': EPf})
    rnox = residue_nox if residue_nox is not None else fu['residue_boiler']['NOx']
    AP, EPm, EPf = _imp(F['  of which residue, MJ'] * rnox / 1000., cf=cf)
    C['residue firing (fossil C, CH4, N2O)'] = collections.Counter({'AP': AP, 'EPm': EPm, 'EPf': EPf})
    C['carbonate CO2 vent'] = collections.Counter()
    # wastewater: aeration electricity; effluent holds no N or P (methanol, glycerol, FAME, soap)
    ww_kWh = F['wastewater COD, kg'] * Pl['waste']['WWT_kWh_per_kg_COD']
    C['wastewater treatment'] = collections.Counter({k: ww_kWh * v for k, v in kWh.items()})
    # solid and hazardous waste: truck, surplus residue incineration NOx, SO2 from acid waste after scrubbing
    so2_es = S['ESWASTE']['H2SO4'] * MW_SO2_H2SO4 * (1 - scrub) if 'ESWASTE' in S else 0.0
    res_MJ = F['  surplus to incineration, kg'] * J9['bp_residue_LHV_MJ_kg']
    AP, EPm, EPf = _imp(res_MJ * rnox / 1000., so2_es, cf=cf)
    C['solid and hazardous waste'] = leg('waste truck') + collections.Counter({'AP': AP, 'EPm': EPm, 'EPf': EPf})
    # plant water consumption
    cw_make = F['cooling-tower make-up water, kg']
    cyc = ut['cw_cycles']
    evap = cw_make * (cyc - 1) / cyc
    boiler_loss = F['boiler make-up water, kg'] - wat['boiler_blowdown_fraction_of_steam'] * F['steam, kg']
    ww_h2o = sum(S[s]['H2O'] for s in ('WASHWAT', 'GLYWW', 'ESWASTE') if s in S)
    wash_net = F['wash water, kg'] - ww_h2o
    C['plant water consumption'] = collections.Counter({'WC': (evap + boiler_loss + wash_net) / 1000.})
    # GWP from job 10 (same item names)
    for k, v in G.items():
        C.setdefault(k, collections.Counter())
        C[k]['GWP'] = v
    dist = leg('FAME truck to port') + leg('FAME sea to Rotterdam')

    # ---- totals and allocation ----
    fame = r['FAME_kg_h']
    E = r['FAME_MJ_h']
    out = collections.OrderedDict(case=case)
    share = {'energy': r['share_energy'], 'economic': r['share_economic'], 'none': 1.0}
    for c in CATS:
        gate = sum(C[k][c] for k in C)
        out['%s_gate_unalloc_per_t' % c] = gate / (fame / 1000.)
        for s, f in share.items():
            out['%s_gate_%s_per_MJ' % (c, s)] = gate * f / E
        d = dist[c] if c != 'GWP' else r['distribution_g_MJ'] * E / 1000.
        out['%s_distribution_per_MJ' % c] = d / E
        out['%s_WtG_energy_per_MJ' % c] = (gate * share['energy'] + d) / E
    out['GWP_RED_total_g_MJ'] = r['RED_total_g_MJ']
    out['GWP_RED_saving'] = r['RED_saving']
    out['fossil_energy_ratio_gate'] = 1.0 / out['CED_gate_energy_per_MJ']
    out['fossil_energy_ratio_delivered'] = 1.0 / out['CED_WtG_energy_per_MJ']
    out['water_plant_kg_per_t'] = C['plant water consumption']['WC'] * 1000. / (fame / 1000.)
    out['check_wash_net_kg_h'] = wash_net
    out['check_grid_CED_MJ_kWh'] = kWh['CED']
    out['_C'] = C
    out['_dist'] = dist
    out['_r'] = r
    return out


def write_csv(path, rows, fields):
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for x in rows:
            w.writerow({k: x.get(k, '') for k in fields})


def rnd(v, n=6):
    return float('%.*g' % (n, v)) if isinstance(v, float) else v


def luc_table(Pa, Pl):
    rows = []
    L = Pa['LUC']
    for case, crop, kind in (('JCO', 'jatropha', 'jatropha_oil'), ('EJCO', 'jatropha', 'jatropha_oil'), ('BFVO', 'soybean', 'fresh_oil')):
        base = Pl['feedstock_kgCO2e_per_kg_oil'][kind]
        for scen in L[crop]['scenarios']:
            el, CSR, CSA, eB = luc_kg_per_kg_oil(kind, scen, Pa)
            r = run_lci(case, Pl, feed_factor=base + el)
            red = r['RED_total_g_MJ'] - (L['eB_g_MJ'] if eB else 0.0)
            x = {'case': case, 'reference land use': scen, 'CSR_tC_ha': CSR, 'CSA_tC_ha': CSA,
                 'el_kgCO2e_per_kg_oil': round(el, 4), 'el_g_per_MJ_FAME_alloc': round((r['RED_total_g_MJ'] - run_lci(case, Pl)['RED_total_g_MJ']), 2),
                 'eB_applied': eB, 'gate_energy_g_MJ': round(r['gate_energy_g_MJ'] - (L['eB_g_MJ'] if eB else 0.0), 2),
                 'RED_total_g_MJ': round(red, 2), 'RED_saving_pct': round((94. - red) / 94. * 100, 1)}
            if crop == 'soybean':
                x['RED_plus_ILUC_g_MJ'] = round(red + L['ILUC_oilcrops_g_MJ'], 1)
                x['saving_with_ILUC_pct'] = round((94. - red - L['ILUC_oilcrops_g_MJ']) / 94. * 100, 1)
            rows.append(x)
    return rows


def sensitivity(Pa, Pl, cases=('CWVO', 'BFVO', 'JCO')):
    ced = Pa['CED_fossil']
    scen = [('base', {}),
            ('marine EP: NOx CF 0.039 (ReCiPe 2008)', {'cf_nox_marine': Pa['characterisation']['EPm_NOx_air_alt']}),
            ('N leaching 0 (dry climate, Jatropha only)', {'frac_leach': Pa['agriculture']['IPCC']['FracLEACH_dry']}),
            ('NH3 from cake 5 % (worked in)', {'frac_gasm': Pa['agriculture']['IPCC']['FracGASM_low']}),
            ('P loss to water high (2 kg/ha)', {'p_loss': 2.0}),
            ('P loss to water low (0.2 kg/ha)', {'p_loss': 0.2}),
            ('residue boiler NOx 500 g/GJ', {'residue_nox': Pa['fuel_emissions_g_per_MJ_fuel']['residue_boiler_NOx_range'][1]}),
            ('chemical background emissions x3', {'bg_factor': 3.0}),
            ('methanol CED 38 MJ/kg', {'methanol_CED': ced['methanol_range'][1]}),
            ('methanol CED 30 MJ/kg', {'methanol_CED': ced['methanol_range'][0]}),
            ('K2CO3 CED 17 MJ/kg', {'K2CO3_CED': ced['K2CO3_range'][1]}),
            ('Akosombo reservoir evaporation counted', {'hydro_evap': True}),
            ('acid-waste SO2 scrubbing 90 %', {'scrub': 0.90})]
    rows = []
    for c in cases:
        for name, kw in scen:
            o = run_lcia(c, Pa, Pl, **kw)
            x = {'case': c, 'scenario': name}
            for k in CATS[1:]:
                x[k + '_WtG_energy_per_MJ'] = rnd(o[k + '_WtG_energy_per_MJ'], 4)
            rows.append(x)
        # allocation alternatives (gate only)
        o = run_lcia(c, Pa, Pl)
        for s in ('economic', 'none'):
            x = {'case': c, 'scenario': 'allocation: %s (gate only)' % s}
            for k in CATS[1:]:
                x[k + '_WtG_energy_per_MJ'] = rnd(o['%s_gate_%s_per_MJ' % (k, s)] + o['%s_distribution_per_MJ' % k], 4)
            rows.append(x)
    return rows


def main(argv=None):
    Pa, Pl = load_params(), load_lci_params()
    summ, contrib = [], {c: [] for c in CATS}
    for case in CASES:
        o = run_lcia(case, Pa, Pl)
        summ.append({k: rnd(v) for k, v in o.items() if not k.startswith('_')})
        tf = o['_r']['FAME_kg_h'] / 1000.
        for c in CATS:
            x = {'case': case}
            for k, v in o['_C'].items():
                x[k] = rnd(v[c] / tf, 5)
            x['total gate (unallocated)'] = rnd(sum(v[c] for v in o['_C'].values()) / tf, 5)
            x['distribution to Rotterdam'] = rnd((o['_dist'][c] if c != 'GWP' else o['_r']['distribution_g_MJ'] * o['_r']['FAME_MJ_h'] / 1000.) / tf, 5)
            contrib[c].append(x)
    write_csv(os.path.join(HERE, 'job11_summary.csv'), summ, list(summ[0].keys()))
    for c in CATS:
        keys = []
        for x in contrib[c]:
            keys += [k for k in x if k not in keys]
        write_csv(os.path.join(HERE, 'job11_contrib_%s_per_t.csv' % c), contrib[c], keys)
    lt = luc_table(Pa, Pl)
    keys = []
    for x in lt:
        keys += [k for k in x if k not in keys]
    write_csv(os.path.join(HERE, 'job11_luc.csv'), lt, keys)
    sr = sensitivity(Pa, Pl)
    write_csv(os.path.join(HERE, 'job11_sensitivity.csv'), sr, list(sr[0].keys()))
    print('per MJ FAME, gate (energy allocation) | delivered Rotterdam')
    for s in summ:
        print('%-5s CED %.3f|%.3f MJ  AP %.2e|%.2e  EPm %.2e|%.2e  EPf %.2e|%.2e  WC %.2e|%.2e m3  FER %.1f  plant water %.0f kg/t' % (
            s['case'], s['CED_gate_energy_per_MJ'], s['CED_WtG_energy_per_MJ'], s['AP_gate_energy_per_MJ'], s['AP_WtG_energy_per_MJ'],
            s['EPm_gate_energy_per_MJ'], s['EPm_WtG_energy_per_MJ'], s['EPf_gate_energy_per_MJ'], s['EPf_WtG_energy_per_MJ'],
            s['WC_gate_energy_per_MJ'], s['WC_WtG_energy_per_MJ'], s['fossil_energy_ratio_delivered'], s['water_plant_kg_per_t']))
    for x in lt:
        print(x)


if __name__ == '__main__':
    main(sys.argv[1:])
