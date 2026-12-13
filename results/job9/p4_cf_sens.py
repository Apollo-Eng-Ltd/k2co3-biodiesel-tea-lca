"""Job 9 one-at-a-time sensitivity of MSP (and NPV at the base netback). Python 3.10+, stdlib only."""
import copy, csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p4_cashflow as cf

Pc0 = cf.load(os.path.join(HERE, '..', 'job8', 'p4_cost_params.json'))
Pf0 = cf.load(os.path.join(HERE, 'p4_cashflow_params.json'))
indir = os.path.join(HERE, '..', 'job7')

def oilkey(case):
    return 'jatropha_oil_USD_t' if 'JCO' in case else ('fresh_oil_USD_t' if 'BFVO' in case else 'waste_oil_USD_t')

def cases(case):
    k = oilkey(case)
    def m(fc=None, ff=None):
        Pc, Pf = copy.deepcopy(Pc0), copy.deepcopy(Pf0)
        if fc: fc(Pc)
        if ff: ff(Pf)
        return Pc, Pf
    return [
        ('base', m()),
        ('oil price -20%', m(lambda P: P['prices'].__setitem__(k, P['prices'][k] * 0.8))),
        ('oil price +20%', m(lambda P: P['prices'].__setitem__(k, P['prices'][k] * 1.2))),
        ('capital cost -30%', m(lambda P: P['basis'].__setitem__('location_factor', 0.7))),
        ('capital cost +30%', m(lambda P: P['basis'].__setitem__('location_factor', 1.3))),
        ('methanol price +20%', m(lambda P: P['prices'].__setitem__('methanol_USD_t', P['prices']['methanol_USD_t'] * 1.2))),
        ('no pump spares', m(lambda P: P['design'].__setitem__('pump_spares', 0))),
        ('glycerol at 0', m(ff=lambda P: P['products'].__setitem__('glycerol_price_USD_t', 0.0))),
        ('glycerol refined price', m(ff=lambda P: P['products'].__setitem__('glycerol_price_USD_t', P['products']['glycerol_price_refined_USD_t']))),
        ('residue not burned', m(ff=lambda P: P['products'].__setitem__('residue_to_boiler', False))),
        ('discount rate 15%', m(ff=lambda P: P['finance'].__setitem__('discount_rate', 0.15))),
        ('plant life 15 y', m(ff=lambda P: P['finance'].__setitem__('plant_life_y', 15))),
        ('GSL 2.5% applies', m(ff=lambda P: P['finance'].__setitem__('GSL_rate', 0.025))),
        ('WC 15% of FCI (Turton)', m(ff=lambda P: P['working_capital'].__setitem__('method', 'turton'))),
        ('general expenses excluded', m(lambda P: [P['fixed_cost_factors'].__setitem__(x, 0.0) for x in ('distribution_x_COM', 'RnD_x_COM')])),
    ]

rows = []
for c in sys.argv[1].split(','):
    case = 'j7b_' + c
    base = None
    for lab, (Pc, Pf) in cases(case):
        s = cf.run_cashflow(case, indir, Pc, Pf)['summary']
        if base is None: base = s['MSP_USD_t']
        rows.append({'case': c, 'scenario': lab, 'MSP_USD_t': s['MSP_USD_t'], 'dMSP_USD_t': s['MSP_USD_t'] - base,
                     'NPV_MUSD_at_netback': s['NPV_USD'] / 1e6, 'IRR': s['IRR'], 'FCI_MUSD': s['FCI_USD'] / 1e6})
        print('%-5s %-26s MSP %7.0f  d %+6.0f  NPV %7.2f' % (c, lab, s['MSP_USD_t'], s['MSP_USD_t'] - base, s['NPV_USD'] / 1e6))
cf.write_csv(os.path.join(HERE, 'job9_sensitivity.csv'), rows)
