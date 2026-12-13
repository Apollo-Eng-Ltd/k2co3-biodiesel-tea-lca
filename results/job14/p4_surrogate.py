"""Paper 4, job 14 stage 2: surrogate models for the job 13 Aspen samples.

For each set (veg with CWVO prices and LCA, veg with BFVO prices and LCA, jco) and each output,
fit and compare two regressors on the same 80/20 train/test split:
  GPR: Gaussian process, constant x anisotropic kernel + white noise; the kernel family
       (RBF, Matern 3/2, Matern 5/2) is chosen by 5-fold CV on the training set, the kernel
       hyperparameters by maximum marginal likelihood (10 restarts).
  ANN: multilayer perceptron (tanh, L-BFGS); hidden layers and L2 penalty chosen by 5-fold
       CV grid search on the training set.
Inputs are min-max scaled on the training set (practically the job 13 sampling bounds); outputs are standardised.
Writes job14_surrogate_metrics.csv, job14_surrogate_predictions.csv, job14_cv_choices.csv
and models/<set>__<output>__<GPR|ANN>.joblib (dict with the fitted pipeline, input names
and bounds, sklearn version).

Usage: python p4_surrogate.py [folder]   (folder holding job14_veg_training.csv and
job14_jco_training.csv; default: this script's folder). Needs scikit-learn, pandas, joblib.
"""
import os, sys, json, time, warnings
import numpy as np, pandas as pd, joblib, sklearn
from sklearn.model_selection import train_test_split, KFold, GridSearchCV, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, StandardScaler
from sklearn.compose import TransformedTargetRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, Matern, WhiteKernel
from sklearn.neural_network import MLPRegressor
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_percentage_error
from sklearn.exceptions import ConvergenceWarning

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else HERE
SEED = 1401
BOUNDS = {'s_FFA_wt': (0.20, 0.60), 's_R': (6.0, 8.0), 's_t_min_veg': (20.0, 120.0), 's_t_min_jco': (60.0, 180.0),
          's_T_C': (50.0, 65.0), 's_rec': (0.50, 0.95), 's_PT1_bar': (0.40, 1.013)}   # job 13 LHS ranges
OUTS = ['MSP_USD_t', 'FCI_MUSD', 'COM_USD_t', 'RED_total_g_MJ', 'gate_energy_g_MJ',
        'CED_MJ_MJ', 'AP_mmol_MJ', 'EPm_mgN_MJ', 'T1BOT_T_C']


def bounds_for(set_name, ins):
    return np.array([BOUNDS[x + ('_jco' if set_name == 'jco' else '_veg') if x == 's_t_min' else x] for x in ins])


def scaler(b):
    return MinMaxScaler()      # on an LHS sample the training min/max is within ~1 % of the sampling bounds


def gpr_model(b, base):
    k = ConstantKernel(1.0, (1e-3, 1e3)) * base + WhiteKernel(1e-4, (1e-9, 1e-1))
    g = GaussianProcessRegressor(kernel=k, normalize_y=False, n_restarts_optimizer=10, random_state=SEED)
    return Pipeline([('x', scaler(b)), ('m', TransformedTargetRegressor(regressor=g, transformer=StandardScaler()))])


def ann_model(b):
    m = MLPRegressor(activation='tanh', solver='lbfgs', max_iter=5000, tol=1e-7, random_state=SEED)
    return Pipeline([('x', scaler(b)), ('m', TransformedTargetRegressor(regressor=m, transformer=StandardScaler()))])


def metrics(y, p):
    return dict(R2=r2_score(y, p), RMSE=float(np.sqrt(mean_squared_error(y, p))),
                MAPE_pct=100 * mean_absolute_percentage_error(y, p),
                range_y=float(np.ptp(y)), RMSE_pct_of_range=100 * float(np.sqrt(mean_squared_error(y, p))) / float(np.ptp(y)))


def main():
    warnings.filterwarnings('ignore', category=ConvergenceWarning)
    veg = pd.read_csv(os.path.join(D, 'job14_veg_training.csv'))
    jco = pd.read_csv(os.path.join(D, 'job14_jco_training.csv'))
    INV = ['s_FFA_wt', 's_R', 's_t_min', 's_T_C', 's_rec', 's_PT1_bar']
    SETS = {'veg_CWVO': (veg, INV, lambda o: o if o == 'T1BOT_T_C' else o + '_CWVO'),
            'veg_BFVO': (veg, INV, lambda o: o if o == 'T1BOT_T_C' else o + '_BFVO'),
            'jco': (jco, INV[1:], lambda o: o)}
    os.makedirs(os.path.join(HERE, 'models'), exist_ok=True)
    kf = KFold(5, shuffle=True, random_state=SEED)
    grid = {'m__regressor__hidden_layer_sizes': [(8,), (16,), (32,), (8, 8), (16, 16), (32, 32)],
            'm__regressor__alpha': [1e-5, 1e-4, 1e-3, 1e-2, 1e-1]}
    MET, PRED, CVC = [], [], []
    for s, (d, ins, col) in SETS.items():
        b = bounds_for(s, ins)
        X = d[ins].to_numpy()
        idx_tr, idx_te = train_test_split(np.arange(len(d)), test_size=0.2, random_state=SEED)
        nd = len(ins)
        families = {'RBF': RBF(np.ones(nd), (1e-2, 1e3)),
                    'Matern32': Matern(np.ones(nd), (1e-2, 1e3), nu=1.5),
                    'Matern52': Matern(np.ones(nd), (1e-2, 1e3), nu=2.5)}
        if s == 'veg_BFVO':     # T1BOT is the same response as in veg_CWVO; fit once
            outs = [o for o in OUTS if o != 'T1BOT_T_C']
        else:
            outs = OUTS
        for o in outs:
            y = d[col(o)].to_numpy()
            Xtr, Xte, ytr, yte = X[idx_tr], X[idx_te], y[idx_tr], y[idx_te]
            t0 = time.time()
            # GPR: kernel family by 5-fold CV (R2), hyperparameters by marginal likelihood
            cvs = {}
            for fam, base in families.items():
                m = gpr_model(b, base); m.named_steps['m'].regressor.n_restarts_optimizer = 2
                cvs[fam] = cross_val_score(m, Xtr, ytr, cv=kf, scoring='neg_root_mean_squared_error').mean()
            fam = max(cvs, key=cvs.get)
            gp = gpr_model(b, families[fam]).fit(Xtr, ytr)
            # ANN: architecture and L2 penalty by 5-fold CV grid search
            gs = GridSearchCV(ann_model(b), grid, cv=kf, scoring='neg_root_mean_squared_error', n_jobs=-1).fit(Xtr, ytr)
            nn = gs.best_estimator_
            CVC.append(dict(set=s, output=o, GPR_kernel=fam, GPR_cv_RMSE=-cvs[fam],
                            GPR_cv_RMSE_all=json.dumps({k: round(-v, 6) for k, v in cvs.items()}),
                            GPR_fitted_kernel=str(gp.named_steps['m'].regressor_.kernel_),
                            ANN_hidden=str(gs.best_params_['m__regressor__hidden_layer_sizes']),
                            ANN_alpha=gs.best_params_['m__regressor__alpha'], ANN_cv_RMSE=-gs.best_score_,
                            seconds=round(time.time() - t0, 1)))
            for name, m in (('GPR', gp), ('ANN', nn)):
                pte, ptr = m.predict(Xte), m.predict(Xtr)
                r = dict(set=s, output=o, model=name, n_train=len(ytr), n_test=len(yte))
                r.update({k + '_test': v for k, v in metrics(yte, pte).items()})
                r.update({k + '_train': v for k, v in metrics(ytr, ptr).items() if k in ('R2', 'RMSE')})
                MET.append(r)
                for split, ii, yy, pp in (('train', idx_tr, ytr, ptr), ('test', idx_te, yte, pte)):
                    for i, a, p_ in zip(ii, yy, pp):
                        PRED.append(dict(set=s, output=o, model=name, split=split, case=d['case'].iloc[i], aspen=a, surrogate=p_))
                joblib.dump({'model': m, 'inputs': ins, 'bounds': b.tolist(), 'output': o, 'set': s,
                             'sklearn': sklearn.__version__, 'seed': SEED},
                            os.path.join(HERE, 'models', '%s__%s__%s.joblib' % (s, o, name)))
            print(s, o, fam, CVC[-1]['ANN_hidden'], CVC[-1]['ANN_alpha'],
                  ' '.join('%s R2 %.4f MAPE %.3f%%' % (r['model'], r['R2_test'], r['MAPE_pct_test']) for r in MET[-2:]),
                  '%.0fs' % (time.time() - t0), flush=True)
    pd.DataFrame(MET).to_csv(os.path.join(HERE, 'job14_surrogate_metrics.csv'), index=False)
    pd.DataFrame(PRED).to_csv(os.path.join(HERE, 'job14_surrogate_predictions.csv'), index=False)
    pd.DataFrame(CVC).to_csv(os.path.join(HERE, 'job14_cv_choices.csv'), index=False)


if __name__ == '__main__':
    main()
