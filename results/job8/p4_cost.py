#!/usr/bin/env python3
"""Paper 4, job 8: equipment sizing, capital cost and operating cost for the
K2CO3 biodiesel flowsheet, read from the job 7 exporter CSVs.

Usage (from the project folder):
    python results/job8/p4_cost.py --prefix j7b --cases CWVO,SWVO,BFVO,BWVO,EJCO,JCO \
        --indir results/job7 --outdir results/job8 --params results/job8/p4_cost_params.json

From Python (jobs 9, 13-16):
    import p4_cost
    P = p4_cost.load_params('p4_cost_params.json')
    res = p4_cost.run_case('j7b_CWVO', 'results/job7', P)   # dict: equipment, opex, summary

Inputs per case: <case>_streams.csv and <case>_blocks.csv (export_job7.py) and the
row for the case in <prefix>_summary.csv (reactor volume and diameter).
Standard library only; runs on Python 3.8+.

Correlations: Turton, Bailie, Whiting, Shaeiwitz, Bhattacharyya (2018), Analysis,
Synthesis and Design of Chemical Processes, 5th ed., Appendix A (purchased cost
log10 Cp0 = K1 + K2 log10 A + K3 (log10 A)^2, CEPCI 397) and Chapter 8 (bare
module, grass-roots capital, cost of manufacturing).
"""
import csv, json, math, os, sys, argparse, copy

# ----------------------------------------------------------------------------
# Turton et al. (2018) Appendix A constants.  (K1, K2, K3, Amin, Amax, unit)
# 'v' = constant seen in a reproduction of Table A.1 during job 8; 'r' = entered
# from the book from memory; check every 'r' value against the printed table.
# ----------------------------------------------------------------------------
CORR = {
    'hx_fixed':      (4.3247, -0.3030, 0.1634, 10.0, 1000.0, 'm2', 'v'),
    'hx_double_pipe':(3.3444,  0.2745, -0.0472, 1.0, 10.0, 'm2', 'v'),
    'hx_kettle':     (4.4646, -0.5277, 0.3955, 10.0, 100.0, 'm2', 'v'),
    'vessel_vert':   (3.4974,  0.4485, 0.1074, 0.3, 520.0, 'm3', 'r'),
    'vessel_horiz':  (3.5565,  0.3776, 0.0905, 0.1, 628.0, 'm3', 'v'),
    'tray_sieve':    (2.9949,  0.4465, 0.3961, 0.07, 12.3, 'm2', 'r'),
    'pump_centrif':  (3.3892,  0.0536, 0.1538, 1.0, 300.0, 'kW', 'r'),
    'reactor_jacketed_agitated': (4.1052, 0.5320, -0.0005, 0.1, 35.0, 'm3', 'r'),
    'centrifugal_separator':     (4.3612, -0.1236, -0.0049, 0.5, 1.0, 'm', 'v'),
    'compressor_rotary':         (5.0355, -1.8002, 0.8253, 18.0, 950.0, 'kW', 'r'),
    'tank_fixed_roof':           (4.8509, -0.3973, 0.1445, 90.0, 30000.0, 'm3', 'r'),
}
# Bare-module data.  B1, B2 for F_BM = B1 + B2 FM FP (Turton Table A.4); fixed F_BM otherwise.
BM = {
    'hx':      {'B1': 1.63, 'B2': 1.66},
    'vert':    {'B1': 2.25, 'B2': 1.82},
    'horiz':   {'B1': 1.49, 'B2': 1.52},
    'pump':    {'B1': 1.89, 'B2': 1.35},
}
FM = {'hx_CS_SS': 1.81, 'vessel_SS': 3.1, 'vessel_CS': 1.0, 'pump_SS': 2.3, 'pump_CS': 1.6}
FBM_FIXED = {'tray_sieve_SS': 1.8, 'reactor': 4.0, 'centrifuge': 1.5,
             'compressor_rotary_CS': 2.4, 'tank': 1.1}

MW = {'TG': 885.43, 'DG': 620.99, 'MG': 356.54, 'FAME': 296.49, 'FFA': 282.46, 'MEOH': 32.04,
      'GLY': 92.09, 'H2O': 18.015, 'CO2': 44.01, 'H2SO4': 98.08, 'K2CO3': 138.21,
      'K2SO4': 174.26, 'KOLEATE': 320.55}
# Liquid (and solid) densities, kg/m3: oil and biodiesel from Boakye (2013) Table 6 and
# Appendix A.5; others pure-component handbook values near 25 C.
RHO = {'TG': 915., 'DG': 915., 'MG': 915., 'FAME': 880., 'FFA': 891., 'MEOH': 791.,
       'GLY': 1261., 'H2O': 998., 'H2SO4': 1830., 'KOLEATE': 1000., 'K2CO3': 2290.,
       'K2SO4': 2660.}
R_GAS = 8.314


def load_params(path):
    with open(path) as f:
        return json.load(f)


# ----------------------------------------------------------------------------
# reading job 7 exports
# ----------------------------------------------------------------------------
def read_streams(path):
    S = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            s = r['stream']
            d = S.setdefault(s, {'T': None, 'P': None, 'comp': {}, 'solid': {}})
            try:
                d['T'] = float(r['T_C'])
            except (TypeError, ValueError):
                pass
            d['P'] = float(r['P_bar'])
            kg = float(r['kg_h'])
            if r['substream'].upper().startswith('CIS'):
                d['solid'][r['component']] = d['solid'].get(r['component'], 0.0) + kg
            else:
                d['comp'][r['component']] = d['comp'].get(r['component'], 0.0) + kg
    for d in S.values():
        d['liq'] = sum(v for k, v in d['comp'].items() if k != 'CO2')
        d['sol'] = sum(d['solid'].values())
        d['mass'] = d['liq'] + d['sol'] + d['comp'].get('CO2', 0.0)
        d['vol'] = sum(v / RHO[k] for k, v in d['comp'].items() if k in RHO) + \
            sum(v / RHO[k] for k, v in d['solid'].items() if k in RHO)      # m3/h liquid+solid
    return S


def read_blocks(path):
    B = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            d = B.setdefault(r['block'], {})
            d[r['quantity']] = float(r['kW']) if r['kW'] not in ('', None) else float(r['value'])
    return B


def read_summary_row(path, case):
    with open(path) as f:
        for r in csv.DictReader(f):
            if r['case'] == case:
                return r
    raise KeyError(case)


# ----------------------------------------------------------------------------
# cost helpers
# ----------------------------------------------------------------------------
def cp0(key, A):
    """Purchased cost (2001 USD, CEPCI 397) with the size clamped to the correlation range.
    Above Amax the unit is split into n equal parallel units. Returns (cost, n, A_used, note)."""
    K1, K2, K3, Amin, Amax, unit, flag = CORR[key]
    note = ''
    n = 1
    if A > Amax:
        n = int(math.ceil(A / Amax))
        A1 = A / n
        note = 'split into %d units' % n
    else:
        A1 = A
    if A1 < Amin:
        note = 'below correlation minimum (%.3g %s); costed at minimum' % (Amin, unit)
        A1 = Amin
    lg = math.log10(A1)
    c = 10 ** (K1 + K2 * lg + K3 * lg * lg)
    return c * n, n, A1, note


def fp_vessel(P_barg, D):
    if P_barg < -0.5:
        return 1.25
    f = (((P_barg + 1) * D) / (2 * (850 - 0.6 * (P_barg + 1))) + 0.00315) / 0.0063
    return max(1.0, f)


def fq_trays(N):
    if N >= 20:
        return 1.0
    lg = math.log10(N)
    return 10 ** (0.4771 + 0.08516 * lg - 0.3473 * lg * lg)


def lmtd(dt1, dt2):
    dt1, dt2 = max(dt1, 0.1), max(dt2, 0.1)
    if abs(dt1 - dt2) < 1e-6:
        return dt1
    return (dt1 - dt2) / math.log(dt1 / dt2)


# ----------------------------------------------------------------------------
# main routine
# ----------------------------------------------------------------------------
def run_case(case, indir, P, summary_file=None):
    S = read_streams(os.path.join(indir, case + '_streams.csv'))
    B = read_blocks(os.path.join(indir, case + '_blocks.csv'))
    if summary_file is None:
        summary_file = os.path.join(indir, case.split('_')[0] + '_summary.csv')
    srow = read_summary_row(summary_file, case)

    bas, pr, ut, de = P['basis'], P['prices'], P['utilities'], P['design']
    fx = bas['fx_GHS_per_USD']
    H = bas['hours_per_year']
    esc = bas['CEPCI_target'] / bas['CEPCI_base_equipment'] * bas['location_factor']
    esterif = 'ESCOL' in B
    feed = case.split('_')[-1]
    tau = de['tau_min']
    fill = de['fill_fraction']
    U = de['U_W_m2K']
    Ts = ut['steam_T_C']

    EQ = []        # equipment rows
    duties = {}    # utility duties, kW (positive = heat supplied by steam, negative = removed by CW)
    elec = {}      # kW
    checks = {}
    nnp = 0        # Turton non-particulate count

    def add(tag, typ, desc, size_name, size_val, unit, key, fbm_mode, mat, fp=1.0, qty=1, extra_note='', nnp_count=False):
        nonlocal nnp
        c, n, A_used, note = cp0(key, size_val)
        c *= qty
        n *= qty
        if fbm_mode in BM:
            fmv = FM[mat]
            fbm = BM[fbm_mode]['B1'] + BM[fbm_mode]['B2'] * fmv * fp
            fbm0 = BM[fbm_mode]['B1'] + BM[fbm_mode]['B2']
        else:
            fmv = ''
            fbm = FBM_FIXED[fbm_mode]
            fbm0 = {'tray_sieve_SS': 1.0}.get(fbm_mode, fbm)
        EQ.append({'tag': tag, 'type': typ, 'description': desc, 'size_parameter': size_name,
                   'size': round(size_val, 4), 'unit': unit, 'n_units': n,
                   'size_costed_each': round(A_used, 4), 'correlation': key,
                   'constants_check': CORR[key][6], 'material': mat, 'FM': fmv, 'FP': round(fp, 3),
                   'FBM': round(fbm, 3), 'Cp_2001_USD': round(c, 0), 'Cp_USD': round(c * esc, 0),
                   'CBM_USD': round(c * fbm * esc, 0), 'CBM0_USD': round(c * fbm0 * esc, 0),
                   'note': '; '.join(x for x in (note, extra_note) if x)})
        if nnp_count:
            nnp += n

    # ---------------- heat checks (job 8 step 1) ----------------
    # R1: FAME formed in R1 x literature heat of reaction
    fame_in = S['R0LIQ']['comp'].get('FAME', 0.0)
    fame_out = S['RXLIQ']['comp'].get('FAME', 0.0)
    n_fame = (fame_out - fame_in) / MW['FAME'] * 1000 / 3600     # mol/s
    q_r1_lit = n_fame * de['dH_methanolysis_kJ_per_mol_FAME']      # kW (negative = exothermic)
    q_r1_aspen = B['R1'].get('QCALC', 0.0)
    checks.update({'R1_Q_aspen_kW': q_r1_aspen, 'R1_FAME_formed_mol_s': n_fame,
                   'R1_dH_aspen_kJ_per_mol_FAME': q_r1_aspen / n_fame if n_fame else 0.0,
                   'R1_Q_literature_kW': q_r1_lit})
    # R0: sensible heat of the methanol/catalyst slurry to 60 C (oil arrives at 60 C)
    cm = S['CATMIX']
    dT = 60.0 - (cm['T'] if cm['T'] is not None else 35.0)
    q_r0 = (cm['comp'].get('MEOH', 0) * de['cp_meoh_kJ_kgK'] + cm['comp'].get('H2O', 0) * de['cp_water_kJ_kgK']
            + cm['solid'].get('K2CO3', 0) * de['cp_K2CO3_kJ_kgK']) * dT / 3600
    checks.update({'R0_Q_aspen_kW': B['R0'].get('QCALC', 0.0), 'CATSEP_Q_aspen_kW': B['CATSEP'].get('QCALC', 0.0),
                   'R0_plus_CATSEP_aspen_kW': B['R0'].get('QCALC', 0.0) + B['CATSEP'].get('QCALC', 0.0),
                   'R0_Q_sensible_kW': q_r0})
    # oil preheat and wash-water heating (outside the flowsheet)
    oil = S['OILIN']
    q_oil = oil['mass'] * de['cp_oil_kJ_kgK'] * (oil['T'] - de['oil_T_in_C']) / 3600
    ww = S['WATERIN']
    q_ww = ww['mass'] * de['cp_water_kJ_kgK'] * (ww['T'] - de['washwater_T_in_C']) / 3600
    checks.update({'oil_preheat_kW': q_oil, 'washwater_heat_kW': q_ww})

    # ---------------- reactors and agitated vessels ----------------
    def agitated(tag, desc, vol_m3h, tmin, slurry=False):
        V = vol_m3h * tmin / 60.0 / fill
        add(tag, 'reactor', desc, 'volume', V, 'm3', 'reactor_jacketed_agitated', 'reactor', 'SS',
            extra_note='tau %g min, fill %.2f' % (tmin, fill), nnp_count=True)
        elec[tag + ' agitator'] = V * fill * (ut['agitator_kW_per_m3_slurry'] if slurry else ut['agitator_kW_per_m3_liquid'])

    agitated('M-101', 'K2CO3-methanol mixing tank (MIXCAT)', S['CATMIX']['vol'], tau['MIXCAT'], True)
    agitated('R-101', 'FFA neutralisation contactor (R0)', S['R0OUT']['vol'], tau['R0'], True)
    duties['R-101 jacket (sensible heat, calc.)'] = q_r0
    # R1 tubular reactor: volume and diameter from job 7
    V1 = float(srow['reactor_V_m3']); D1 = float(srow['reactor_D_m'])
    add('R-102', 'reactor', 'tubular transesterification reactor (R1), vertical vessel', 'volume', V1, 'm3',
        'vessel_vert', 'vert', 'vessel_SS', fp=fp_vessel(0.0, D1),
        extra_note='D %.2f m, L %.2f m; jacket for %.1f kW not costed separately' % (D1, float(srow['reactor_L_m']), abs(q_r1_lit)),
        nnp_count=True)
    duties['R-102 jacket (literature dH)'] = q_r1_lit
    agitated('R-103', 'soap neutralisation tank (NEUTR)', S['NEUTOUT']['vol'], tau['NEUTR'])
    duties['R-103 jacket (Aspen)'] = B['NEUTR'].get('QCALC', 0.0)
    if esterif:
        for i in (1, 2, 3):
            agitated('R-20%d' % i, 'acid esterification reactor pass %d (ESR%d)' % (i, i), S['ESOUT%d' % i]['vol'], tau['ESR'])
            duties['R-20%d jacket (Aspen)' % i] = B['ESR%d' % i].get('QCALC', 0.0)

    # ---------------- solid-liquid separators ----------------
    add('S-101', 'centrifuge', 'K2CO3 solid-liquid separator (CATSEP)', 'bowl diameter', de['centrifuge_D_m'], 'm',
        'centrifugal_separator', 'centrifuge', 'SS', extra_note='feed %.2f m3/h, solids %.1f kg/h' % (S['R0OUT']['vol'], S['R0OUT']['sol']))
    elec['S-101 drive'] = ut['centrifuge_kW']
    add('S-102', 'centrifuge', 'K2SO4 separator (SALTSEP)', 'bowl diameter', de['centrifuge_D_m'], 'm',
        'centrifugal_separator', 'centrifuge', 'SS', extra_note='feed %.2f m3/h, solids %.1f kg/h' % (S['NEUTOUT']['vol'], S['NEUTOUT']['sol']))
    elec['S-102 drive'] = ut['centrifuge_kW']

    # ---------------- decanters, settlers and drums ----------------
    def horiz(tag, desc, vol_m3h, tmin, P_barg=0.0):
        V = vol_m3h * tmin / 60.0 / fill
        D = (4 * V / (math.pi * de['horizontal_L_over_D'])) ** (1 / 3.)
        add(tag, 'vessel', desc, 'volume', V, 'm3', 'vessel_horiz', 'horiz', 'vessel_SS', fp=fp_vessel(P_barg, D),
            extra_note='tau %g min, D %.2f m' % (tmin, D))

    def vert(tag, desc, V, P_barg=0.0, note=''):
        D = (4 * V / (math.pi * 3.0)) ** (1 / 3.)
        add(tag, 'vessel', desc, 'volume', V, 'm3', 'vessel_vert', 'vert', 'vessel_SS', fp=fp_vessel(P_barg, D), extra_note=note)

    horiz('V-101', 'ester/glycerol decanter (D1)', S['T1COOL']['vol'], tau['D1'])
    horiz('V-102', 'glycerol/organic decanter (ORGDEC)', S['GLYLIQ']['vol'], tau['ORGDEC'])
    horiz('V-103', 'water-wash settler (WASH)', S['ESTPH']['vol'] + S['WATERIN']['vol'], tau['WASH'])
    vert('V-104', 'FAME purification drum (FAMEPUR, simplified unit)', S['WASHED']['vol'] * tau['FAMEPUR'] / 60. / fill,
         note='simplified separator; tau %g min' % tau['FAMEPUR'])
    vert('V-105', 'glycerol flash drum (GLYFL, 0.1 bar)', S['GLYLIQ']['vol'] * tau['GLYFL'] / 60. / fill, P_barg=0.1 - 1.013,
         note='liquid hold-up %g min' % tau['GLYFL'])
    if esterif:
        for i in (1, 2, 3):
            horiz('V-20%d' % i, 'esterification settler pass %d (ESS%d)' % (i, i), S['ESOUT%d' % i]['vol'], tau['ESS'])

    # ---------------- columns ----------------
    def column(tag, blk, dist, bott, feedname, lam_bot, mw_bot, note=''):
        Pc = S[dist]['P']
        Ttop, Tbot = S[dist]['T'], S[bott]['T']
        D_mass = S[dist]['liq']
        # reflux ratio is molar in the model; distillate is nearly pure methanol, so mass RR = molar RR
        RR = COLSPEC[blk]['RR']
        Vtop = D_mass * (1 + RR) / 3600.                                  # kg/s
        Vbot = B[blk]['REB_DUTY'] / lam_bot                               # kg/s, upper bound
        rhoL = 750.0 if blk != 'GLYDRY' else 900.0
        def area(Vkg, T, mw):
            rhoV = Pc * 1e5 * mw / 1000. / (R_GAS * (T + 273.15))
            lt = de['tray_spacing_m']
            u = (-0.171 * lt * lt + 0.27 * lt - 0.047) * math.sqrt((rhoL - rhoV) / rhoV) * de['flooding_fraction']
            return Vkg / rhoV / u
        A = max(area(Vtop, Ttop, MW['MEOH']), area(Vbot, Tbot, mw_bot))
        Dc = max(math.sqrt(4 * A / math.pi), de['min_column_D_m'])
        Ntheo = COLSPEC[blk]['NSTAGE']
        Nreal = int(math.ceil((Ntheo - 2) / de['tray_efficiency']))
        Hc = Nreal * de['tray_spacing_m'] + de['column_top_space_m'] + de['column_bottom_space_m']
        Vshell = math.pi * Dc * Dc / 4 * Hc
        Pg = Pc - 1.013
        add(tag, 'column shell', '%s shell (%s)' % (blk, note), 'volume', Vshell, 'm3', 'vessel_vert', 'vert', 'vessel_SS',
            fp=fp_vessel(Pg, Dc), extra_note='D %.2f m, H %.1f m, %d real trays (%d model stages, E0 %.2f), %.2f bar; Vtop %.0f kg/h, Vbot<= %.0f kg/h'
            % (Dc, Hc, Nreal, Ntheo, de['tray_efficiency'], Pc, Vtop * 3600, Vbot * 3600), nnp_count=True)
        At = math.pi * Dc * Dc / 4
        c_tray, n, A_used, tnote = cp0('tray_sieve', At)
        fq = fq_trays(Nreal)
        c_all = c_tray * Nreal * fq
        EQ.append({'tag': tag + '-T', 'type': 'trays', 'description': '%s sieve trays' % blk, 'size_parameter': 'tray area',
                   'size': round(At, 4), 'unit': 'm2', 'n_units': Nreal, 'size_costed_each': round(A_used, 4),
                   'correlation': 'tray_sieve', 'constants_check': CORR['tray_sieve'][6], 'material': 'SS', 'FM': '',
                   'FP': '', 'FBM': FBM_FIXED['tray_sieve_SS'], 'Cp_2001_USD': round(c_all, 0), 'Cp_USD': round(c_all * esc, 0),
                   'CBM_USD': round(c_all * FBM_FIXED['tray_sieve_SS'] * esc, 0), 'CBM0_USD': round(c_all * 1.0 * esc, 0),
                   'note': 'Fq %.3f; %s' % (fq, tnote)})
        # reflux drum
        Lref = D_mass * (1 + RR)
        rho_d = 791.0 if blk != 'GLYDRY' else 800.0
        horiz(tag.replace('T-', 'V-R'), '%s reflux drum' % blk, Lref / rho_d, tau['REFLUX_DRUM'], P_barg=Pg)
        return Dc, Hc, Nreal, Ttop, Tbot

    COLSPEC = {'T1': {'NSTAGE': 6, 'RR': 1.0}, 'GLYDRY': {'NSTAGE': 8, 'RR': 2.0}, 'ESCOL': {'NSTAGE': 10, 'RR': 1.5}}
    t1 = column('T-101', 'T1', 'MEOHREC', 'T1BOT', 'RXLIQ', de['lambda_meoh_kJ_kg'], MW['MEOH'], 'methanol recovery, vacuum')
    gd = column('T-102', 'GLYDRY', 'GLYREC', 'GLYWW', 'GLYCON', de['lambda_water_kJ_kg'], MW['H2O'], 'methanol drying')
    if esterif:
        ec = column('T-201', 'ESCOL', 'ESREC', 'ESWASTE', 'ESLAYT', de['lambda_meoh_kJ_kg'], 25.0, 'esterification methanol recovery')

    # ---------------- heat exchangers ----------------
    cw_in, cw_max, appr = ut['cw_T_in_C'], ut['cw_T_out_max_C'], ut['cw_approach_K']

    def hx(tag, desc, Q, Uv, dTlm, kind='', note=''):
        A = abs(Q) * 1000. / (Uv * dTlm)
        key = 'hx_double_pipe' if A < 10 else ('hx_kettle' if kind == 'reboiler' else 'hx_fixed')
        add(tag, 'heat exchanger', desc, 'area', A, 'm2', key, 'hx', 'hx_CS_SS',
            extra_note='Q %.1f kW, U %d W/m2K, LMTD %.1f K%s' % (Q, Uv, dTlm, ('; ' + note) if note else ''), nnp_count=True)

    def cond(tag, desc, Q, Thot_in, Thot_out, Uv):
        cw_out = min(cw_max, Thot_in - appr)      # counter-current: hot inlet meets CW outlet
        dt = lmtd(Thot_in - cw_out, Thot_out - cw_in)
        hx(tag, desc, Q, Uv, dt, note='CW %g to %.0f C' % (cw_in, cw_out))
        duties[tag] = -abs(Q)

    MP = ut.get('mp_steam')      # job 14: optional medium-pressure steam where LP steam gives too small an approach
    mp_tags = []

    def reb(tag, desc, Q, Tcold_out, Tcold_in, Uv, kind=''):
        if MP and max(Tcold_out, Tcold_in) > Ts - MP['min_approach_K']:
            Tm = MP['T_C']
            dt = lmtd(Tm - Tcold_in, Tm - Tcold_out)
            hx(tag, desc, Q, Uv, dt, kind=kind, note='MP steam %.0f C (LP approach < %g K)' % (Tm, MP['min_approach_K']))
            mp_tags.append(tag)
        else:
            dt = lmtd(Ts - Tcold_in, Ts - Tcold_out)
            hx(tag, desc, Q, Uv, dt, kind=kind, note='LP steam %.0f C' % Ts)
        duties[tag] = abs(Q)

    reb('E-101', 'oil preheater 25 to 60 C (added in job 8)', q_oil, oil['T'], de['oil_T_in_C'], U['steam_oil'])
    reb('E-102', 'wash-water heater 25 to 50 C (added in job 8)', q_ww, ww['T'], de['washwater_T_in_C'], U['steam_water'])
    cond('E-103', 'T1 condenser', B['T1']['COND_DUTY'], t1[3], t1[3], U['cond_organic_cw'])
    reb('E-104', 'T1 reboiler', B['T1']['REB_DUTY'], t1[4], t1[4], U['steam_boil_organic'], 'reboiler')
    cond('E-105', 'T1 bottoms cooler (COOL1)', B['COOL1']['QCALC'], S['T1BOT']['T'], S['T1COOL']['T'], U['liq_organic_cw'])
    reb('E-106', 'glycerol flash heater (GLYFL)', B['GLYFL']['QCALC'], S['GLYLIQ']['T'], S['GLYNS']['T'], U['steam_glycerol'])
    cond('E-107', 'flash-vapour condenser after compressor (GLYCND)', B['GLYCND']['QCALC'], de['glycnd_T_dew_C'], S['GLYCON']['T'], U['cond_mixed_cw'])
    cond('E-108', 'GLYDRY condenser', B['GLYDRY']['COND_DUTY'], gd[3], gd[3], U['cond_organic_cw'])
    reb('E-109', 'GLYDRY reboiler', B['GLYDRY']['REB_DUTY'], gd[4], gd[4], U['steam_boil_water'], 'reboiler')
    if esterif:
        cond('E-201', 'ESCOL condenser', B['ESCOL']['COND_DUTY'], ec[3], ec[3], U['cond_organic_cw'])
        reb('E-202', 'ESCOL reboiler', B['ESCOL']['REB_DUTY'], ec[4], ec[4], U['steam_boil_water'], 'reboiler')

    # ---------------- compressors / vacuum ----------------
    gv = S['GLYVAP']
    n_mol = sum(v / MW[k] for k, v in gv['comp'].items()) * 1000 / 3600.      # mol/s
    k_ = 1.2
    ratio = de['glyfl_comp_P_out_bar'] / gv['P']
    w_is = n_mol * R_GAS * (gv['T'] + 273.15) * k_ / (k_ - 1) * (ratio ** ((k_ - 1) / k_) - 1) / 1000.  # kW
    w_c = w_is / ut['compressor_efficiency']
    add('C-101', 'compressor', 'flash-vapour vacuum compressor 0.1 to 1.5 bar', 'power', w_c, 'kW', 'compressor_rotary',
        'compressor_rotary_CS', 'CS', extra_note='%.1f kg/h vapour' % gv['mass'], nnp_count=True)
    elec['C-101'] = w_c / ut['motor_efficiency']
    add('C-102', 'compressor', 'T1 vacuum pump (0.4 bar, air leakage)', 'power', ut['vacuum_pump_T1_kW'], 'kW',
        'compressor_rotary', 'compressor_rotary_CS', 'CS', nnp_count=True)
    elec['C-102'] = ut['vacuum_pump_T1_kW']

    # ---------------- pumps ----------------
    pump_list = [('P-101', 'oil feed', 'OILIN'), ('P-102', 'fresh methanol', 'MEOHIN'), ('P-103', 'catalyst slurry to R0', 'CATMIX'),
                 ('P-104', 'T1 reflux', None), ('P-105', 'T1 bottoms (from 0.4 bar)', 'T1BOT'), ('P-106', 'methanol recycle', 'MEOHREC'),
                 ('P-107', 'ester phase to wash', 'ESTPH'), ('P-108', 'glycerol phase', 'GLYPH'), ('P-109', 'flash liquid (from 0.1 bar)', 'GLYLIQ'),
                 ('P-110', 'glycerol product', 'GLYPUR'), ('P-111', 'FAME product', 'FAMEPROD'), ('P-112', 'wash water', 'WATERIN'),
                 ('P-113', 'H2SO4 dosing', 'ACIDIN'), ('P-114', 'GLYDRY reflux', None), ('P-115', 'GLYDRY bottoms', 'GLYWW')]
    if esterif:
        pump_list += [('P-201', 'ESCOL reflux', None), ('P-202', 'ESCOL bottoms', 'ESWASTE'), ('P-203', 'esterification methanol', 'ESMEOHT'),
                      ('P-204', 'oil to pass 2', 'ESOIL1'), ('P-205', 'oil to pass 3', 'ESOIL2'), ('P-206', 'esterified oil to R0', 'EJCO'),
                      ('P-207', 'H2SO4 dosing (esterification)', 'ESACID1')]
    refl = {'P-104': S['MEOHREC']['liq'] * COLSPEC['T1']['RR'] / 791., 'P-114': S['GLYREC']['liq'] * COLSPEC['GLYDRY']['RR'] / 791.}
    if esterif:
        refl['P-201'] = S['ESREC']['liq'] * COLSPEC['ESCOL']['RR'] / 791.
    for tag, desc, st in pump_list:
        q = refl[tag] if st is None else S[st]['vol']
        if tag == 'P-207':
            q = sum(S['ESACID%d' % i]['vol'] for i in (1, 2, 3))
        w = q / 3600. * ut['pump_dP_bar'] * 1e5 / ut['pump_efficiency'] / 1000.     # kW shaft
        add(tag, 'pump', 'centrifugal pump, ' + desc, 'shaft power', w, 'kW', 'pump_centrif', 'pump', 'pump_SS',
            qty=1 + de['pump_spares'], extra_note='%.3f m3/h, %.0f bar; %d installed spare' % (q, ut['pump_dP_bar'], de['pump_spares']))
        elec[tag] = w / ut['motor_efficiency']

    # ---------------- storage tanks ----------------
    sd = de['storage_days']
    def tank(tag, desc, vol_m3h, days):
        # Atmospheric liquid storage of 10 m3 and more: API fixed-roof tank correlation (costed at its
        # 90 m3 minimum when smaller). Below 10 m3: carbon-steel vertical vessel.
        V = vol_m3h * 24 * days / 0.9
        if V >= de.get('tank_vessel_switch_m3', 10.0):
            add(tag, 'tank', desc, 'volume', V, 'm3', 'tank_fixed_roof', 'tank', 'CS', extra_note='%g days, 90 %% full' % days)
        else:
            D = (4 * V / (math.pi * 1.5)) ** (1 / 3.)
            add(tag, 'tank', desc, 'volume', V, 'm3', 'vessel_vert', 'vert', 'vessel_CS', extra_note='%g days, 90 %% full; small tank costed as vertical vessel' % days)
    tank('TK-101', 'oil feed storage', S['OILIN']['vol'], sd['oil'])
    tank('TK-102', 'methanol storage', S['MEOHIN']['vol'] + (S['ESMEOHF']['vol'] if esterif else 0), sd['methanol'])
    tank('TK-103', 'FAME product storage', S['FAMEPROD']['vol'], sd['FAME'])
    tank('TK-104', 'glycerol storage', S['GLYPUR']['vol'], sd['glycerol'])
    acid_vol = S['ACIDIN']['vol'] + (sum(S['ESACID%d' % i]['vol'] for i in (1, 2, 3)) if esterif else 0)
    tank('TK-105', 'H2SO4 storage', acid_vol, sd['H2SO4'])
    k2co3_bulk = S['CATIN']['sol'] / 1100.     # m3/h at bulk density about 1.1 t/m3
    tank('TK-106', 'K2CO3 silo', k2co3_bulk, sd['K2CO3'])
    wwv = S['WASHWAT']['vol'] + S['GLYWW']['vol'] + (S['ESWASTE']['vol'] if esterif else 0)
    tank('TK-107', 'wastewater buffer tank', wwv, sd['wastewater'])

    # ---------------- capital ----------------
    sumCp = sum(e['Cp_USD'] for e in EQ)
    sumCBM = sum(e['CBM_USD'] for e in EQ)
    sumCBM0 = sum(e['CBM0_USD'] for e in EQ)
    cap = P['capital']
    CTM = (1 + cap['contingency_fee_x_CBM']) * sumCBM
    CGR = CTM + cap['auxiliary_x_CBM0'] * sumCBM0

    # ---------------- operating cost ----------------
    lf = pr['import_landing_factor']
    oilp = {'BFVO': pr['fresh_oil_USD_t'] * lf, 'CWVO': pr['waste_oil_USD_t'], 'SWVO': pr['waste_oil_USD_t'],
            'BWVO': pr['waste_oil_USD_t'], 'EJCO': pr['jatropha_oil_USD_t'], 'JCO': pr['jatropha_oil_USD_t']}[feed]
    t = lambda kg_h: kg_h * H / 1000.        # t/y
    m_oil = S['OILIN']['mass']
    m_meoh = S['MEOHIN']['mass'] + (S['ESMEOHF']['mass'] if esterif else 0)
    m_k2co3 = S['CATIN']['sol']
    m_acid = S['ACIDIN']['mass'] + (sum(S['ESACID%d' % i]['mass'] for i in (1, 2, 3)) if esterif else 0)
    m_wash = S['WATERIN']['mass']
    water_usd = pr['water_GHS_m3'] / fx
    elec_usd = pr['electricity_GHS_kWh'] / fx
    RM = {'oil': t(m_oil) * oilp, 'methanol': t(m_meoh) * pr['methanol_USD_t'] * lf,
          'K2CO3': t(m_k2co3) * pr['K2CO3_USD_t'] * lf, 'H2SO4': t(m_acid) * pr['H2SO4_USD_t'] * lf,
          'wash_water': t(m_wash) * water_usd}
    # utilities
    lpg_usd = pr['LPG_GHS_kg'] / fx
    steam_usd_kg = (ut['steam_h_kJ_kg'] - ut['feedwater_h_kJ_kg']) / (ut['boiler_efficiency'] * pr['LPG_LHV_MJ_kg'] * 1000) * lpg_usd \
        + ut['steam_makeup_fraction'] * water_usd / 1000.
    cw_usd_GJ = (1e6 / ut['cw_evap_kJ_kg'] * ut['cw_cycles'] / (ut['cw_cycles'] - 1)) / 1000. * water_usd \
        + (1e6 / (4.18 * (ut['cw_T_out_max_C'] - ut['cw_T_in_C']))) / 1000. * ut['cw_kWh_per_m3_circulated'] * elec_usd
    Qh = sum(v for v in duties.values() if v > 0)
    Qc = -sum(v for v in duties.values() if v < 0)
    We = sum(elec.values())
    steam_kg_h = Qh * 3600 / ut['steam_latent_kJ_kg']
    Q_mp = sum(duties[k] for k in mp_tags)
    if Q_mp > 0:   # report steam as LP-equivalent kg/h, so boiler fuel downstream (jobs 9, 10) matches the MP heat
        dh_lp = ut['steam_h_kJ_kg'] - ut['feedwater_h_kJ_kg']
        steam_kg_h = (Qh - Q_mp) * 3600 / ut['steam_latent_kJ_kg'] \
            + Q_mp * 3600 / MP['latent_kJ_kg'] * (MP['h_kJ_kg'] - ut['feedwater_h_kJ_kg']) / dh_lp
    UT = {'steam': steam_kg_h * H * steam_usd_kg, 'cooling_water': Qc * 3600 * H / 1e6 * cw_usd_GJ,
          'electricity': We * H * elec_usd}
    # waste
    ww_m3 = (S['WASHWAT']['vol'] + S['GLYWW']['vol']) * H
    es_t = t(S['ESWASTE']['mass']) if esterif else 0.0
    salt_t = t(S['SALT']['sol']); prg_t = t(S['CATPRG']['sol'])
    resid_t = t(S['RESID']['mass'] + S['ORGPH']['mass'])
    wesc = bas['CEPCI_target'] / bas['CEPCI_utility_basis']
    WT = {'wastewater': ww_m3 / 1000. * pr['wastewater_USD_1000m3'] * wesc, 'ESWASTE': es_t * pr['hazardous_USD_t'] * wesc,
          'K2SO4_salt': salt_t * pr['solid_nonhaz_USD_t'] * wesc, 'K2CO3_purge': prg_t * pr['solid_nonhaz_USD_t'] * wesc,
          'organic_residue': resid_t * pr['solid_nonhaz_USD_t'] * wesc}
    # labour
    Np = cap['particulate_steps']
    NOL = math.sqrt(6.29 + 31.7 * Np ** 2 + 0.23 * nnp)
    n_oper = int(math.ceil(cap['operators_per_position'] * NOL))
    op_usd = pr['operator_GHS_month'] * 12 * (1 + pr['employer_social_fraction']) / fx
    COL = n_oper * op_usd
    ff = P['fixed_cost_factors']
    FCI = CGR
    sum_var = sum(RM.values()) + sum(UT.values()) + sum(WT.values())
    fixed_items = {'operating_labour': COL, 'supervision': ff['supervision_x_COL'] * COL,
                   'maintenance': ff['maintenance_x_FCI'] * FCI, 'operating_supplies': ff['supplies_x_FCI'] * FCI,
                   'laboratory': ff['laboratory_x_COL'] * COL, 'taxes_insurance': ff['taxes_insurance_x_FCI'] * FCI,
                   'plant_overhead': ff['overhead_x_COL'] * COL + ff['overhead_x_FCI'] * FCI,
                   'administration': ff['admin_x_COL'] * COL + ff['admin_x_FCI'] * FCI}
    frac = ff['royalties_x_COM'] + ff['distribution_x_COM'] + ff['RnD_x_COM']
    COM = (sum_var + sum(fixed_items.values())) / (1 - frac)
    fixed_items['distribution_selling'] = ff['distribution_x_COM'] * COM
    fixed_items['RnD'] = ff['RnD_x_COM'] * COM
    fixed_items['royalties'] = ff['royalties_x_COM'] * COM
    fame_t = t(S['FAMEPROD']['mass'])

    summary = {'case': case, 'feed': feed, 'FAME_t_y': fame_t, 'n_equipment_rows': len(EQ), 'MP_steam_kW': Q_mp, 'MP_steam_units': '+'.join(mp_tags),
               'sum_Cp_USD': sumCp, 'sum_CBM_USD': sumCBM, 'sum_CBM0_USD': sumCBM0, 'C_TM_USD': CTM, 'FCI_grassroots_USD': CGR,
               'heating_kW': Qh, 'cooling_kW': Qc, 'electricity_kW': We, 'steam_kg_h': steam_kg_h,
               'steam_USD_t': steam_usd_kg * 1000, 'cw_USD_GJ': cw_usd_GJ, 'electricity_USD_kWh': elec_usd,
               'oil_price_USD_t': oilp, 'N_np': nnp, 'N_OL': NOL, 'operators': n_oper, 'operator_USD_y': op_usd}
    for k, v in RM.items(): summary['RM_' + k + '_USD_y'] = v
    for k, v in UT.items(): summary['UT_' + k + '_USD_y'] = v
    for k, v in WT.items(): summary['WT_' + k + '_USD_y'] = v
    for k, v in fixed_items.items(): summary['FX_' + k + '_USD_y'] = v
    summary['RM_total_USD_y'] = sum(RM.values()); summary['UT_total_USD_y'] = sum(UT.values())
    summary['WT_total_USD_y'] = sum(WT.values()); summary['FX_total_USD_y'] = sum(fixed_items.values())
    general = fixed_items['administration'] + fixed_items['distribution_selling'] + fixed_items['RnD']
    summary['manufacturing_cost_USD_y'] = COM - general
    summary['manufacturing_cost_USD_per_t_FAME'] = (COM - general) / fame_t
    summary['general_expenses_USD_y'] = general
    clamped = sum(e['CBM_USD'] for e in EQ if 'minimum' in e['note'])
    summary['CBM_items_at_correlation_minimum_USD'] = clamped
    summary['CBM_share_at_correlation_minimum'] = clamped / sumCBM
    summary['CBM_pumps_USD'] = sum(e['CBM_USD'] for e in EQ if e['type'] == 'pump')
    summary['CBM_pump_spares_USD'] = summary['CBM_pumps_USD'] * de['pump_spares'] / (1 + de['pump_spares'])
    # heat-integration potential: oil preheat by T1 bottoms (COOL1 releases more than the preheat needs)
    q_int = min(q_oil, abs(B['COOL1']['QCALC']))
    summary['check_integration_oil_vs_T1bottoms_kW'] = q_int
    summary['check_integration_saving_USD_y'] = q_int * 3600 / ut['steam_latent_kJ_kg'] * H * steam_usd_kg + q_int * 3600 * H / 1e6 * cw_usd_GJ
    summary['COM_excl_depreciation_USD_y'] = COM
    summary['COM_USD_per_t_FAME'] = COM / fame_t
    summary['RM_USD_per_t_FAME'] = sum(RM.values()) / fame_t
    summary['CAPEX_USD_per_annual_t'] = CGR / fame_t
    for k, v in checks.items(): summary['check_' + k] = v
    return {'equipment': EQ, 'summary': summary, 'duties_kW': duties, 'electricity_kW': elec}


def write_csv(path, rows, fields=None):
    if not rows:
        return
    fields = fields or list(rows[0].keys())
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--prefix', default='j7b')
    ap.add_argument('--cases', default='CWVO,SWVO,BFVO,BWVO,EJCO,JCO')
    ap.add_argument('--indir', default='results/job7')
    ap.add_argument('--outdir', default='results/job8')
    ap.add_argument('--params', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'p4_cost_params.json'))
    ap.add_argument('--tag', default='job8')
    a = ap.parse_args(argv)
    P = load_params(a.params)
    os.makedirs(a.outdir, exist_ok=True)
    summ_file = os.path.join(a.indir, a.prefix + '_summary.csv')
    rows = []
    for c in a.cases.split(','):
        case = a.prefix + '_' + c
        res = run_case(case, a.indir, P, summ_file)
        write_csv(os.path.join(a.outdir, case + '_equipment.csv'), res['equipment'])
        ut_rows = [{'item': k, 'kW': v, 'utility': 'steam' if v > 0 else 'cooling water'} for k, v in res['duties_kW'].items()]
        ut_rows += [{'item': k, 'kW': v, 'utility': 'electricity'} for k, v in res['electricity_kW'].items()]
        write_csv(os.path.join(a.outdir, case + '_utilities.csv'), ut_rows)
        rows.append(res['summary'])
        print('%-10s CBM %9.0f  FCI %10.0f  COM %10.0f USD/y  %7.1f USD/t FAME' % (
            case, res['summary']['sum_CBM_USD'], res['summary']['FCI_grassroots_USD'],
            res['summary']['COM_excl_depreciation_USD_y'], res['summary']['COM_USD_per_t_FAME']))
    write_csv(os.path.join(a.outdir, a.tag + '_summary.csv'), rows)


if __name__ == '__main__':
    main()
