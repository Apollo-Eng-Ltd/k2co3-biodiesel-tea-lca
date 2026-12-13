"""Paper 4, job 9: discounted cash flow for the K2CO3 biodiesel plant.

Builds on job 8 (results/job8/p4_cost.py). Standard library only; runs on Python 3.10+.
CLI:  python results/job9/p4_cashflow.py --prefix j7b --cases CWVO,SWVO,BFVO,BWVO,EJCO,JCO \
          --indir results/job7 --outdir results/job9
From Python:  run_cashflow(case, indir, P_cost, P_cf) -> dict (summary, cashflow rows, credits)
All money in constant 2026 USD; the discount rate is real.
"""
import argparse, csv, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'job8'))
import p4_cost as pc  # noqa: E402


def load(path):
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# by-product credits
# ---------------------------------------------------------------------------
def byproducts(S, cs, Pc, Pf):
    H = Pc['basis']['hours_per_year']
    fx = Pc['basis']['fx_GHS_per_USD']
    pr, ut, pp = Pc['prices'], Pc['utilities'], Pf['products']
    t = lambda kg_h: kg_h * H / 1000.0
    out = {}
    out['glycerol_t_y'] = t(S['GLYPUR']['mass'])
    out['glycerol_purity'] = S['GLYPUR']['comp'].get('GLY', 0.0) / S['GLYPUR']['mass']
    out['K2SO4_t_y'] = t(S['SALT']['sol'])
    # residue energy
    comp = {}
    for s in ('RESID', 'ORGPH'):
        for k, v in S[s]['comp'].items():
            comp[k] = comp.get(k, 0.0) + v
    m_res = sum(comp.values())
    E_res_MJ_h = sum(v * pp['LHV_MJ_kg'].get(k, 0.0) for k, v in comp.items())
    out['residue_kg_h'] = m_res
    out['residue_LHV_MJ_kg'] = E_res_MJ_h / m_res if m_res else 0.0
    fuel_MJ_h = cs['steam_kg_h'] * (ut['steam_h_kJ_kg'] - ut['feedwater_h_kJ_kg']) / ut['boiler_efficiency'] / 1000.0
    out['boiler_fuel_MJ_h'] = fuel_MJ_h
    used = min(E_res_MJ_h, fuel_MJ_h) if pp['residue_to_boiler'] else 0.0
    out['residue_fuel_used_MJ_h'] = used
    out['residue_burned_fraction'] = used / E_res_MJ_h if E_res_MJ_h > 0 else 0.0
    out['boiler_fuel_share_from_residue'] = used / fuel_MJ_h if fuel_MJ_h > 0 else 0.0
    lpg_usd_GJ = pr['LPG_GHS_kg'] / fx / pr['LPG_LHV_MJ_kg'] * 1000.0
    out['LPG_USD_GJ'] = lpg_usd_GJ
    out['credit_glycerol_USD_y'] = out['glycerol_t_y'] * pp['glycerol_price_USD_t']
    out['credit_K2SO4_USD_y'] = out['K2SO4_t_y'] * pp['K2SO4_price_USD_t']
    out['credit_residue_fuel_USD_y'] = used * H / 1000.0 * lpg_usd_GJ
    # disposal charges in job 8 that are no longer incurred
    frac = sum(Pc['fixed_cost_factors'][k] for k in ('royalties_x_COM', 'distribution_x_COM', 'RnD_x_COM'))
    avoided = cs['WT_K2SO4_salt_USD_y'] + cs['WT_organic_residue_USD_y'] * out['residue_burned_fraction']
    out['avoided_waste_USD_y'] = avoided
    out['COM_reduction_USD_y'] = avoided / (1.0 - frac)   # COM is linear in variable costs
    return out


# ---------------------------------------------------------------------------
# working capital
# ---------------------------------------------------------------------------
def working_capital(cs, bp, revenue, comd, Pf):
    w = Pf['working_capital']
    d = w['raw_material_days']
    rm = (cs['RM_oil_USD_y'] * d['oil'] + cs['RM_methanol_USD_y'] * d['methanol'] +
          cs['RM_K2CO3_USD_y'] * d['K2CO3'] + cs['RM_H2SO4_USD_y'] * d['H2SO4']) / 365.0
    mc_t = cs['manufacturing_cost_USD_y'] / cs['FAME_t_y']
    prod = (cs['FAME_t_y'] * mc_t * w['product_days']['FAME'] +
            bp['glycerol_t_y'] * Pf['products']['glycerol_price_USD_t'] * w['product_days']['glycerol']) / 365.0
    rec = revenue * w['receivable_days'] / 365.0
    pay = cs['RM_total_USD_y'] * w['payable_days'] / 365.0
    cash = comd * w['cash_days_of_COM'] / 365.0
    return {'WC_raw_materials': rm, 'WC_products': prod, 'WC_receivables': rec, 'WC_cash': cash,
            'WC_payables': -pay, 'WC_total': rm + prod + rec + cash - pay}


# ---------------------------------------------------------------------------
# cash flow
# ---------------------------------------------------------------------------
def cashflow(FCI, comd, other_rev, fame_t, price, wc_fn, Pf, rate):
    f = Pf['finance']
    N, nc = f['plant_life_y'], f['construction_y']
    land = f['land_frac_FCI'] * FCI
    salv = f['salvage_frac_FCI'] * FCI
    rows = []
    pool = FCI
    losses = []          # [amount, year incurred]
    rev_full = fame_t * price + other_rev
    WC = wc_fn(rev_full)
    for y in range(0, nc + N + 1):
        r = {'year': y, 'investment': 0.0, 'revenue': 0.0, 'COMd': 0.0, 'capital_allowance': 0.0,
             'taxable_income': 0.0, 'CIT': 0.0, 'GSL': 0.0}
        if y == 0:
            r['investment'] = -land
        elif y <= nc:
            r['investment'] = -FCI * f['FCI_schedule'][y - 1]
            if y == nc:
                r['investment'] -= WC
        else:
            k = y - nc
            cap = f['first_year_capacity'] if k == 1 else 1.0
            r['revenue'] = rev_full * cap
            r['COMd'] = comd * cap      # (fixed part not scaled: small effect, first-year capacity 1.0 in base)
            ca = f['capital_allowance_rate'] * pool
            if k == N:
                ca = pool - salv
            pool -= ca
            r['capital_allowance'] = ca
            pbt = r['revenue'] - r['COMd'] - ca
            r['GSL'] = f['GSL_rate'] * max(0.0, pbt)
            ti = pbt
            if ti > 0:
                for L in losses:
                    if y - L[1] <= f['loss_carry_forward_y'] and L[0] > 0 and ti > 0:
                        use = min(L[0], ti); L[0] -= use; ti -= use
            else:
                losses.append([-ti, y]); ti = 0.0
            r['taxable_income'] = ti
            r['CIT'] = f['CIT_rate'] * ti
            if k == N:
                r['investment'] += WC + land + salv
        r['cash_flow'] = r['investment'] + r['revenue'] - r['COMd'] - r['CIT'] - r['GSL']
        r['discounted_cf'] = r['cash_flow'] / (1.0 + rate) ** y
        rows.append(r)
    cum = 0.0; dcum = 0.0
    for r in rows:
        cum += r['cash_flow']; dcum += r['discounted_cf']
        r['cumulative_cf'] = cum; r['cumulative_dcf'] = dcum
    return rows, WC


def npv(rows):
    return sum(r['discounted_cf'] for r in rows)


def payback(rows, key, nc):
    prev = None
    for r in rows:
        if r['year'] > nc and r[key] >= 0:
            p = rows[r['year'] - 1][key]
            return (r['year'] - 1 - nc) + (-p) / (r[key] - p)
    return float('nan')


def bisect(fn, lo, hi, tol=1e-6, it=200):
    flo, fhi = fn(lo), fn(hi)
    if flo * fhi > 0:
        return float('nan')
    for _ in range(it):
        mid = 0.5 * (lo + hi); fm = fn(mid)
        if abs(hi - lo) < tol:
            break
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
def run_cashflow(case, indir, Pc, Pf, summary_file=None, overrides=None):
    res = pc.run_case(case, indir, Pc, summary_file)
    cs = res['summary']
    S = pc.read_streams(os.path.join(indir, case + '_streams.csv'))
    bp = byproducts(S, cs, Pc, Pf)
    pp, f = Pf['products'], Pf['finance']
    FCI = cs['FCI_grassroots_USD']
    comd = cs['COM_excl_depreciation_USD_y'] - bp['COM_reduction_USD_y']
    other = bp['credit_glycerol_USD_y'] + bp['credit_K2SO4_USD_y'] + bp['credit_residue_fuel_USD_y']
    fame_t = cs['FAME_t_y']
    price = pp['FAME_price_USD_t'] - pp['FAME_freight_to_market_USD_t']
    if Pf['working_capital']['method'] == 'turton':
        wc_fn = lambda rev: Pf['working_capital']['turton_frac_FCI'] * FCI
    else:
        wc_fn = lambda rev: working_capital(cs, bp, rev, comd, Pf)['WC_total']
    i = f['discount_rate']
    rows, WC = cashflow(FCI, comd, other, fame_t, price, wc_fn, Pf, i)
    NPV = npv(rows)
    irr = bisect(lambda r: npv(cashflow(FCI, comd, other, fame_t, price, wc_fn, Pf, r)[0]), -0.5, 1.5)
    msp = {}
    for lab, rr in (('MSP', i), ('MSP_alt', f['discount_rate_alt'])):
        msp[lab] = bisect(lambda p: npv(cashflow(FCI, comd, other, fame_t, p, wc_fn, Pf, rr)[0]), 0.0, 10000.0, tol=1e-4)
    wc = working_capital(cs, bp, fame_t * price + other, comd, Pf)
    ops = [r for r in rows if r['year'] > f['construction_y']]
    s = {'case': case, 'FAME_t_y': fame_t, 'FCI_USD': FCI, 'land_USD': f['land_frac_FCI'] * FCI,
         'WC_USD': WC, 'WC_turton_check_USD': Pf['working_capital']['turton_frac_FCI'] * FCI,
         'TCI_USD': FCI * (1 + f['land_frac_FCI']) + WC,
         'COMd_job8_USD_y': cs['COM_excl_depreciation_USD_y'], 'COMd_USD_y': comd,
         'COM_incl_depreciation_USD_y': comd + f['book_depreciation_frac_FCI'] * FCI,
         'manufacturing_cost_USD_y': cs['manufacturing_cost_USD_y'] - bp['avoided_waste_USD_y'],
         'FAME_netback_USD_t': price, 'revenue_FAME_USD_y': fame_t * price, 'revenue_byproducts_USD_y': other,
         'gross_margin_USD_y': fame_t * price + other - comd,
         'NPV_USD': NPV, 'IRR': irr,
         'payback_simple_y': payback(rows, 'cumulative_cf', f['construction_y']),
         'payback_discounted_y': payback(rows, 'cumulative_dcf', f['construction_y']),
         'MSP_USD_t': msp['MSP'], 'MSP_alt_USD_t': msp['MSP_alt'],
         'MSP_USD_L': msp['MSP'] * pp['FAME_density_kg_m3'] / 1e6,
         'tax_total_USD': sum(r['CIT'] + r['GSL'] for r in ops)}
    for k in ('manufacturing_cost_USD_y', 'COMd_USD_y', 'COM_incl_depreciation_USD_y', 'revenue_byproducts_USD_y'):
        s[k.replace('_USD_y', '_USD_t')] = s[k] / fame_t
    s['net_cost_after_credits_USD_t'] = (comd - other) / fame_t
    s['capital_and_tax_share_of_MSP_USD_t'] = msp['MSP'] - s['net_cost_after_credits_USD_t']
    for k, v in bp.items():
        s['bp_' + k] = v
    for k, v in wc.items():
        s[k + '_USD'] = v
    return {'summary': s, 'cashflow': rows, 'cost': res}


def benchmarks(Pc, Pf):
    b, pp = Pf['benchmarks'], Pf['products']
    usd_L = b['diesel_floor_GHS_L'] / Pc['basis']['fx_GHS_per_USD']
    ratio = (pp['FAME_density_kg_m3'] * pp['LHV_MJ_kg']['FAME']) / (b['diesel_density_kg_m3'] * b['diesel_LHV_MJ_kg'])
    return {'diesel_floor_USD_L': usd_L, 'diesel_floor_USD_t': usd_L / b['diesel_density_kg_m3'] * 1e6,
            'FAME_energy_parity_USD_L': usd_L * ratio,
            'FAME_energy_parity_USD_t': usd_L * ratio / pp['FAME_density_kg_m3'] * 1e6,
            'volumetric_energy_ratio_FAME_diesel': ratio}


def write_csv(path, rows):
    if not rows:
        return
    keys = list(rows[0].keys())
    for r in rows[1:]:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--prefix', default='j7b')
    ap.add_argument('--cases', default='CWVO,SWVO,BFVO,BWVO,EJCO,JCO')
    ap.add_argument('--indir', default='results/job7')
    ap.add_argument('--outdir', default='results/job9')
    ap.add_argument('--cost_params', default=os.path.join(HERE, '..', 'job8', 'p4_cost_params.json'))
    ap.add_argument('--cf_params', default=os.path.join(HERE, 'p4_cashflow_params.json'))
    ap.add_argument('--tag', default='job9')
    a = ap.parse_args(argv)
    Pc, Pf = load(a.cost_params), load(a.cf_params)
    os.makedirs(a.outdir, exist_ok=True)
    sf = os.path.join(a.indir, a.prefix + '_summary.csv')
    rows = []
    for c in a.cases.split(','):
        case = a.prefix + '_' + c
        r = run_cashflow(case, a.indir, Pc, Pf, sf)
        write_csv(os.path.join(a.outdir, case + '_cashflow.csv'), r['cashflow'])
        rows.append(r['summary'])
        s = r['summary']
        print('%-9s COMd %6.0f  net %6.0f  MSP %6.0f (%6.0f @15%%) USD/t  NPV %7.2f MUSD  IRR %s' % (
            c, s['COMd_USD_t'], s['net_cost_after_credits_USD_t'], s['MSP_USD_t'], s['MSP_alt_USD_t'],
            s['NPV_USD'] / 1e6, ('%.1f%%' % (100 * s['IRR'])) if s['IRR'] == s['IRR'] else 'none'))
    write_csv(os.path.join(a.outdir, a.tag + '_summary.csv'), rows)
    with open(os.path.join(a.outdir, a.tag + '_benchmarks.json'), 'w') as f:
        json.dump(benchmarks(Pc, Pf), f, indent=1)


if __name__ == '__main__':
    main()
