"""Paper 4, job 14: parity plots (Aspen-pipeline value against surrogate prediction) in the
MATLAB default look (boxed axes, inward ticks, Helvetica/Arial, MATLAB 'lines' colours).

One figure per set, 2 x 4 panels (8 objectives); test cases of both surrogates, y = x line.
Usage: python p4_parity.py [folder]   (reads job14_surrogate_predictions.csv and
job14_surrogate_metrics.csv; writes job14_parity_<set>.png at 400 dpi, 7.2 in wide).
"""
import os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else HERE
MATLAB_BLUE, MATLAB_ORANGE = (0, 0.4470, 0.7410), (0.8500, 0.3250, 0.0980)
LABEL = {'MSP_USD_t': 'MSP (USD t$^{-1}$)', 'FCI_MUSD': 'FCI (MUSD)', 'COM_USD_t': 'COM (USD t$^{-1}$)',
         'RED_total_g_MJ': 'RED II GHG (g CO$_2$e MJ$^{-1}$)', 'gate_energy_g_MJ': 'Gate GHG (g CO$_2$e MJ$^{-1}$)',
         'CED_MJ_MJ': 'Fossil CED (MJ MJ$^{-1}$)', 'AP_mmol_MJ': 'AP (mmol H$^+$ MJ$^{-1}$)',
         'EPm_mgN_MJ': 'EPm (mg N MJ$^{-1}$)'}
SETNAME = {'veg_CWVO': 'Vegetable-oil samples, waste-oil basis (CWVO)',
           'veg_BFVO': 'Vegetable-oil samples, fresh-oil basis (BFVO)', 'jco': 'Raw Jatropha oil (JCO)'}


def matlab_style(sizes=(9, 8, 7)):
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Helvetica', 'Arial', 'DejaVu Sans'],
                         'font.size': sizes[0], 'axes.labelsize': sizes[0], 'axes.titlesize': sizes[0],
                         'legend.fontsize': sizes[1], 'xtick.labelsize': sizes[2], 'ytick.labelsize': sizes[2],
                         'xtick.direction': 'in', 'ytick.direction': 'in', 'xtick.top': True, 'ytick.right': True,
                         'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5,
                         'axes.spines.top': True, 'axes.spines.right': True, 'axes.grid': False,
                         'legend.frameon': True, 'legend.edgecolor': '0.15', 'legend.fancybox': False,
                         'savefig.dpi': 400, 'savefig.bbox': 'tight', 'pdf.fonttype': 42})


def parity(set_name, P, M, path):
    outs = list(LABEL)
    fig, axs = plt.subplots(2, 4, figsize=(7.2, 4.1))
    for ax, o in zip(axs.flat, outs):
        q = P[(P.set == set_name) & (P.output == o) & (P.split == 'test')]
        g, a = q[q.model == 'GPR'], q[q.model == 'ANN']
        lo = min(q.aspen.min(), q.surrogate.min()); hi = max(q.aspen.max(), q.surrogate.max())
        pad = 0.06 * (hi - lo); lo, hi = lo - pad, hi + pad
        ax.plot([lo, hi], [lo, hi], 'k-', lw=0.6, zorder=1)
        ax.plot(g.aspen, g.surrogate, 'o', ms=3.2, mfc='none', mec=MATLAB_BLUE, mew=0.8, label='GPR', zorder=3)
        ax.plot(a.aspen, a.surrogate, '^', ms=3.0, mfc='none', mec=MATLAB_ORANGE, mew=0.8, label='ANN', zorder=2)
        ax.set_xlim(lo, hi); ax.set_ylim(lo, hi); ax.set_aspect('equal', adjustable='box')
        tk = [t for t in matplotlib.ticker.MaxNLocator(nbins=4).tick_values(lo, hi) if lo + 0.1 * (hi - lo) <= t <= hi]
        ax.set_xticks(tk); ax.set_yticks(tk)      # no tick in the lowest 10 %, so the corner labels never meet
        m = M[(M.set == set_name) & (M.output == o)].set_index('model')
        ax.text(0.96, 0.04, 'R$^2$ %.3f / %.3f' % (m.loc['GPR', 'R2_test'], m.loc['ANN', 'R2_test']),
                transform=ax.transAxes, ha='right', va='bottom', fontsize=7)
        ax.set_title(LABEL[o], loc='center', fontsize=8)
    for ax in axs[1]:
        ax.set_xlabel('Process model')
    for ax in axs[:, 0]:
        ax.set_ylabel('Surrogate')
    h, l = axs.flat[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=2, bbox_to_anchor=(0.5, -0.02), fontsize=8,
               title='Test cases (R$^2$ shown as GPR / ANN)', title_fontsize=8)
    fig.tight_layout(rect=(0, 0.07, 1, 1), w_pad=0.6, h_pad=0.8)
    fig.savefig(path)
    return fig


if __name__ == '__main__':
    matlab_style()
    P = pd.read_csv(os.path.join(D, 'job14_surrogate_predictions.csv'))
    M = pd.read_csv(os.path.join(D, 'job14_surrogate_metrics.csv'))
    for s in ('veg_CWVO', 'veg_BFVO', 'jco'):
        f = parity(s, P, M, os.path.join(D, 'job14_parity_%s.png' % s)); plt.close(f)
