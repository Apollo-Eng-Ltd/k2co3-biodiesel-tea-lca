"""Paper 4, job 15: NSGA-II on the GPR surrogates, design selection and Jatropha infill.

Steps (each writes into this folder, results/job15/):
  python p4_optimise.py fit        refit GPRs on all job 13 points (job 14 kernel family per output)
                                   -> models_full/<set>__<output>__GPR_full.joblib, job15_gpr_full_fit.csv
  python p4_optimise.py nsga       NSGA-II (pymoo) per set, MSP vs RED II total, with and without the
                                   LP-steam constraint T1 bottoms <= 137.9 C; 3 seeds merged
                                   -> job15_front_<set>_<LPonly|free>.csv, job15_selected_designs.csv,
                                      job15_verify_designs.json (Aspen check list), job15_verify_surrogate_pred.csv,
                                      job15_objective_conflict.csv
  python p4_optimise.py infill     8-point maximin LHS in the Jatropha corner -> job15_infill_designs.json
  python p4_optimise.py aug        after the Aspen checks (job15_opt15_targets.csv, job15_inf15_targets.csv):
                                   Jatropha set augmented to 112 points, GPRs refit, NSGA-II rerun
                                   -> models_full/jco_aug__*.joblib, job15_jco_training_aug.csv,
                                      job15_front_jco_aug_*.csv, job15_round2_designs.json
Aspen side (PC): aspen/flowsheet/gen_job15.py DESIGNS.json SUB, queue via aspen/queue.txt,
export_job13.py SUB, then results/job15/p4_verify.py SUB (SUB = opt15, inf15, ver15b).
Needs scikit-learn, pymoo (0.6), pandas, joblib. Ran in the cloud Claude Science session on 7 Dec 2026
(scikit-learn 1.9.1, pymoo 0.6.2); joblib files may need a refit under another scikit-learn version.
"""
import os, sys, json, glob, warnings
import numpy as np, pandas as pd, joblib, sklearn
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, StandardScaler
from sklearn.compose import TransformedTargetRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, Matern, WhiteKernel
from sklearn.exceptions import ConvergenceWarning
from scipy.stats import spearmanr

warnings.filterwarnings('ignore', category=ConvergenceWarning)
HERE = os.path.dirname(os.path.abspath(__file__))
J14 = os.path.join(os.path.dirname(HERE), 'job14')
P = lambda *a: os.path.join(HERE, *a)
SEED = 1401
VARS = ['s_R', 's_t_min', 's_T_C', 's_rec', 's_PT1_bar']
BND = {'veg': np.array([[6, 8], [20, 120], [50, 65], [0.5, 0.95], [0.40, 1.013]], float),
       'jco': np.array([[6, 8], [60, 180], [50, 65], [0.5, 0.95], [0.40, 1.013]], float)}
FFA = {'veg_CWVO': 0.462, 'veg_BFVO': 0.222}      # Boakye (2013) Table 6; feed property, fixed in the optimisation
T1MAX = 137.9                                      # LP steam 147.9 C less the 10 K approach of the job 14 MP-steam rule
BASEDES = {'veg_CWVO': [6, 40, 60, 0.8, 0.4], 'veg_BFVO': [6, 40, 60, 0.8, 0.4], 'jco': [8, 120, 60, 0.8, 0.4]}
OUTS = ['MSP_USD_t', 'FCI_MUSD', 'COM_USD_t', 'RED_total_g_MJ', 'gate_energy_g_MJ', 'CED_MJ_MJ',
        'AP_mmol_MJ', 'EPm_mgN_MJ', 'T1BOT_T_C']
SEEDS = [1501, 1502, 1503]
FAM = {'RBF': lambda k: RBF(np.ones(k), (1e-2, 1e3)),
       'Matern32': lambda k: Matern(np.ones(k), (1e-2, 1e3), nu=1.5),
       'Matern52': lambda k: Matern(np.ones(k), (1e-2, 1e3), nu=2.5)}


def gpr(fam, k):
    ker = ConstantKernel(1.0, (1e-3, 1e3)) * FAM[fam](k) + WhiteKernel(1e-4, (1e-9, 1e-1))
    g = GaussianProcessRegressor(kernel=ker, n_restarts_optimizer=10, random_state=SEED)
    return Pipeline([('x', MinMaxScaler()), ('m', TransformedTargetRegressor(regressor=g, transformer=StandardScaler()))])


def data():
    veg = pd.read_csv(os.path.join(J14, 'job14_veg_training.csv'))
    jco = pd.read_csv(os.path.join(J14, 'job14_jco_training.csv'))
    cv = pd.read_csv(os.path.join(J14, 'job14_cv_choices.csv'))
    return veg, jco, cv


def load_models():
    M = {}
    for f in glob.glob(P('models_full', '*.joblib')):
        d = joblib.load(f)
        M.setdefault(d['set'], {})[d['output']] = d['model']
    M['veg_BFVO']['T1BOT_T_C'] = M['veg_CWVO']['T1BOT_T_C']
    return M


def pred(M, s, X, outs=OUTS, std=()):
    Z = np.column_stack([np.full(len(X), FFA[s]), X]) if s.startswith('veg') else X
    r = {o: M[s][o].predict(Z) for o in outs}
    for o in std:
        p = M[s][o]; tt = p.named_steps['m']
        _, sd = tt.regressor_.predict(p.named_steps['x'].transform(Z), return_std=True)
        r[o + '_sd'] = sd * tt.transformer_.scale_[0]
    return r


def fit():
    veg, jco, cv = data()
    os.makedirs(P('models_full'), exist_ok=True)
    INV = ['s_FFA_wt'] + VARS
    SETS = {'veg_CWVO': (veg, INV, lambda o: o if o == 'T1BOT_T_C' else o + '_CWVO'),
            'veg_BFVO': (veg, INV, lambda o: o if o == 'T1BOT_T_C' else o + '_BFVO'),
            'jco': (jco, VARS, lambda o: o)}
    rows = []
    for s, (d, ins, col) in SETS.items():
        for o in OUTS:
            if o == 'T1BOT_T_C' and s == 'veg_BFVO':
                continue
            fam = cv[(cv.set == s) & (cv.output == o)].GPR_kernel.iloc[0]
            y = d[col(o)].to_numpy(); m = gpr(fam, len(ins)).fit(d[ins].to_numpy(), y)
            rows.append(dict(set=s, output=o, kernel=fam, fitted=str(m.named_steps['m'].regressor_.kernel_)))
            joblib.dump(dict(model=m, inputs=ins, output=o, set=s, sklearn=sklearn.__version__, n=len(y)),
                        P('models_full', '%s__%s__GPR_full.joblib' % (s, o)))
    pd.DataFrame(rows).to_csv(P('job15_gpr_full_fit.csv'), index=False)


def run_nsga(M, s, con):
    from pymoo.core.problem import Problem
    from pymoo.algorithms.moo.nsga2 import NSGA2
    from pymoo.operators.sampling.lhs import LHS
    from pymoo.operators.crossover.sbx import SBX
    from pymoo.operators.mutation.pm import PM
    from pymoo.optimize import minimize
    from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
    b = BND['veg' if s.startswith('veg') else 'jco']

    class Prob(Problem):
        def __init__(self):
            super().__init__(n_var=5, n_obj=2, n_ieq_constr=1 if con else 0, xl=b[:, 0], xu=b[:, 1])

        def _evaluate(self, X, out, *a, **k):
            r = pred(M, s, X, ['MSP_USD_t', 'RED_total_g_MJ'] + (['T1BOT_T_C'] if con else []))
            out['F'] = np.column_stack([r['MSP_USD_t'], r['RED_total_g_MJ']])
            if con:
                out['G'] = (r['T1BOT_T_C'] - T1MAX)[:, None]
    XX, FF = [], []
    for sd in SEEDS:
        alg = NSGA2(pop_size=100, sampling=LHS(), crossover=SBX(prob=0.9, eta=15), mutation=PM(eta=20), eliminate_duplicates=True)
        res = minimize(Prob(), alg, ('n_gen', 200), seed=sd, verbose=False)
        XX.append(res.X); FF.append(res.F)
    X, F = np.vstack(XX), np.vstack(FF)
    i = NonDominatedSorting().do(F, only_non_dominated_front=True); X, F = X[i], F[i]
    _, u = np.unique(np.round(F, 6), axis=0, return_index=True); X, F = X[u], F[u]
    o = np.argsort(F[:, 0]); X = X[o]
    r = pred(M, s, X, std=['MSP_USD_t', 'RED_total_g_MJ'])
    df = pd.DataFrame(X, columns=VARS)
    for k, v in r.items():
        df[k] = v
    return df


def picks(df):
    f = df[['MSP_USD_t', 'RED_total_g_MJ']].to_numpy(); n = (f - f.min(0)) / np.ptp(f, 0)
    d = np.sqrt((n ** 2).sum(1))
    return {'minMSP': int(df.MSP_USD_t.idxmin()), 'minRED': int(df.RED_total_g_MJ.idxmin()), 'knee': int(np.argmin(d))}


def design(name, s, r):
    v = dict(name=name, feed='JCO' if s.startswith('jco') else 'VEG', R=round(float(r.s_R), 3), t=round(float(r.s_t_min), 1),
             T=round(float(r.s_T_C), 2), rec=round(float(r.s_rec), 4), PT1=round(float(r.s_PT1_bar), 4))
    if s in FFA:
        v['FFA_wt'] = FFA[s]
    return v


def nsga():
    M = load_models(); tag = {'veg_CWVO': 'c', 'veg_BFVO': 'b', 'jco': 'j'}; sel, des, con_rows = [], [], []
    for s in ['veg_CWVO', 'veg_BFVO', 'jco']:
        for con in (False, True):
            df = run_nsga(M, s, con); df.to_csv(P('job15_front_%s_%s.csv' % (s, 'LPonly' if con else 'free')), index=False)
            if not con:
                continue
            for k, i in picks(df).items():
                r = df.loc[i]; sel.append({**r.to_dict(), 'set': s, 'pick': k}); des.append(design('o15%s_%s' % (tag[s], k), s, r))
            OBJ = ['MSP_USD_t', 'RED_total_g_MJ', 'CED_MJ_MJ', 'AP_mmol_MJ', 'EPm_mgN_MJ', 'FCI_MUSD']
            rho = spearmanr(df[OBJ]).correlation
            for j, o in enumerate(OBJ[1:], 1):
                con_rows.append(dict(set=s, objective=o, rho_with_MSP_on_front=rho[0, j], rho_with_RED_on_front=rho[1, j]))
    j = [d for d in des if d['name'] == 'o15j_minMSP'][0]
    des.append(dict(j, name='o15j_minMSP_T60', T=60.0))   # inside the 2013 temperature data, no unmodelled 65 C decline
    pd.DataFrame(sel).to_csv(P('job15_selected_designs.csv'), index=False)
    pd.DataFrame(con_rows).to_csv(P('job15_objective_conflict.csv'), index=False)
    json.dump(des, open(P('job15_verify_designs.json'), 'w'), indent=1)


def infill():
    rng = np.random.default_rng(1505)
    box = np.array([[6.5, 7.5], [140, 180], [60, 65], [0.85, 0.95], [0.40, 1.013]])
    best, bd = None, -1
    for _ in range(2000):
        U = np.column_stack([(rng.permutation(8) + rng.random(8)) / 8 for _ in range(5)])
        d = np.sqrt(((U[:, None] - U[None]) ** 2).sum(-1)); np.fill_diagonal(d, 9)
        if d.min() > bd:
            best, bd = U, d.min()
    X = box[:, 0] + best * (box[:, 1] - box[:, 0])
    json.dump([dict(name='o15j_inf%02d' % (i + 1), feed='JCO', R=round(x[0], 3), t=round(x[1], 1), T=round(x[2], 2),
                    rec=round(x[3], 4), PT1=round(x[4], 4)) for i, x in enumerate(X)], open(P('job15_infill_designs.json'), 'w'), indent=1)


def tgt(f):
    t = pd.read_csv(P(f)); t['AP_mmol_MJ'] = t.AP_mol_MJ * 1e3; t['EPm_mgN_MJ'] = t.EPm_kgN_MJ * 1e6
    return t


def aug():
    veg, jco, cv = data()
    ver = tgt('job15_opt15_targets.csv'); inf = tgt('job15_inf15_targets.csv')
    cols = ['case'] + VARS + ['conv_pct', 'FAME_kg_h', 'MeOH_kg_t', 'heating_kW', 'T1BOT_T_C', 'MP_steam_kW'] + [o for o in OUTS if o != 'T1BOT_T_C']
    j2 = pd.concat([jco[cols], ver[ver.feed == 'JCO'][cols], inf[cols]], ignore_index=True)
    j2.to_csv(P('job15_jco_training_aug.csv'), index=False)
    for o in OUTS:
        fam = cv[(cv.set == 'jco') & (cv.output == o)].GPR_kernel.iloc[0]
        m = gpr(fam, 5).fit(j2[VARS].to_numpy(), j2[o].to_numpy())
        joblib.dump(dict(model=m, inputs=VARS, output=o, set='jco_aug', sklearn=sklearn.__version__, n=len(j2)),
                    P('models_full', 'jco_aug__%s__GPR_full.joblib' % o))
    M = load_models(); des = []
    for con in (False, True):
        df = run_nsga(M, 'jco_aug', con); df.to_csv(P('job15_front_jco_aug_%s.csv' % ('LPonly' if con else 'free')), index=False)
        if con:
            des = [design('o15k_%s' % k, 'jco_aug', df.loc[i]) for k, i in picks(df).items()]
    json.dump(des, open(P('job15_round2_designs.json'), 'w'), indent=1)


if __name__ == '__main__':
    {'fit': fit, 'nsga': nsga, 'infill': infill, 'aug': aug}[sys.argv[1]]()
