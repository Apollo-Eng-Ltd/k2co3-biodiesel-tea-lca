"""Paper 4, job 18: main-text Figs. 2, 3, 4 and 6 in the MATLAB default look.

Usage: python p4_figs.py [fig2 fig3 fig4 fig6]   (default: all)
Reads results/job8, job9, job10, job11, job14 CSVs; writes Fig<n>_*.pdf/.svg/.png (600 dpi) and
the plotted numbers as Fig<n>_*_data.csv in results/job18/. Width 7.2 in (JCP full page width).
Font: Arial, else Liberation Sans (same metrics). numpy, pandas, matplotlib.
"""
import os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
CASES = ['CWVO', 'BFVO', 'JCO']
# MATLAB 'lines' colour order, then two greys for extra series
C = [(0, .4470, .7410), (.8500, .3250, .0980), (.9290, .6940, .1250), (.4940, .1840, .5560),
     (.4660, .6740, .1880), (.3010, .7450, .9330), (.6350, .0780, .1840), (.55, .55, .55), (.82, .82, .82)]


def style():
    plt.rcParams.update({'font.family': 'sans-serif',
                         'font.sans-serif': ['Arial', 'Liberation Sans', 'Helvetica', 'DejaVu Sans'],
                         'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'legend.fontsize': 7,
                         'xtick.labelsize': 7, 'ytick.labelsize': 7, 'xtick.direction': 'in', 'ytick.direction': 'in',
                         'xtick.top': True, 'ytick.right': True, 'axes.linewidth': 0.5, 'xtick.major.width': 0.5,
                         'ytick.major.width': 0.5, 'axes.grid': False, 'legend.frameon': True,
                         'legend.edgecolor': '0.15', 'legend.fancybox': False, 'legend.framealpha': 1,
                         'savefig.dpi': 600, 'pdf.fonttype': 42, 'svg.fonttype': 'none', 'hatch.linewidth': 0.5,
                         'mathtext.default': 'regular'})


def save(fig, stem):
    for ext in ('pdf', 'svg', 'png'):
        fig.savefig(os.path.join(HERE, '%s.%s' % (stem, ext)), bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)
    print('wrote', stem)


def tag(ax, s):
    ax.text(-0.02, 1.02, s, transform=ax.transAxes, ha='right', va='bottom', fontsize=9, fontweight='bold')


# ---------------------------------------------------------------- Fig. 3: cost of manufacture and MSP
def fig3():
    s8 = pd.read_csv(os.path.join(R, 'job8', 'job8_summary.csv')).set_index('feed')
    s9 = pd.read_csv(os.path.join(R, 'job9', 'job9_summary.csv'))
    s9['feed'] = s9.case.str.replace('j7b_', ''); s9 = s9.set_index('feed')
    cat = [('Oil', ['RM_oil_USD_y']),
           ('Methanol', ['RM_methanol_USD_y']),
           ('K$_2$CO$_3$, H$_2$SO$_4$ and water', ['RM_K2CO3_USD_y', 'RM_H2SO4_USD_y', 'RM_wash_water_USD_y']),
           ('Utilities and waste treatment', ['UT_total_USD_y', 'WT_total_USD_y']),
           ('Labour, laboratory and overhead', ['FX_operating_labour_USD_y', 'FX_supervision_USD_y',
                                                'FX_laboratory_USD_y', 'FX_plant_overhead_USD_y']),
           ('Maintenance, supplies, taxes, insurance', ['FX_maintenance_USD_y', 'FX_operating_supplies_USD_y',
                                                        'FX_taxes_insurance_USD_y']),
           ('Administration, distribution, R&D', ['FX_administration_USD_y', 'FX_distribution_selling_USD_y',
                                                  'FX_RnD_USD_y'])]
    rows = []
    for c in CASES:
        t = s8.loc[c, 'FAME_t_y']
        d = {k: s8.loc[c, cols].sum() / t for k, cols in cat}
        assert abs(sum(d.values()) - s8.loc[c, 'COM_USD_per_t_FAME']) < 0.01, c
        d['Capital recovery and income tax'] = s9.loc[c, 'capital_and_tax_share_of_MSP_USD_t']
        d['By-product credits'] = -(s9.loc[c, 'revenue_byproducts_USD_t'] + s9.loc[c, 'bp_COM_reduction_USD_y'] / t)
        tot = sum(d.values())
        d['MSP'] = s9.loc[c, 'MSP_USD_t']
        assert abs(tot - d['MSP']) < 0.5, (c, tot, d['MSP'])
        d['FCI_MUSD'] = s9.loc[c, 'FCI_USD'] / 1e6
        rows.append(pd.Series(d, name=c))
    D = pd.DataFrame(rows)
    grp = {'reactor': 'Reactors', 'column shell': 'Columns', 'trays': 'Columns', 'heat exchanger': 'Heat exchangers',
           'vessel': 'Vessels and centrifuges', 'centrifuge': 'Vessels and centrifuges', 'compressor': 'Compressors',
           'pump': 'Pumps (with spares)', 'tank': 'Storage tanks'}
    order_b = ['Reactors', 'Columns', 'Heat exchangers', 'Vessels and centrifuges', 'Compressors',
               'Pumps (with spares)', 'Storage tanks']
    B = {}
    for c in CASES:
        e = pd.read_csv(os.path.join(R, 'job8', 'j7b_%s_equipment.csv' % c))
        assert e['type'].isin(list(grp)).all(), set(e['type']) - set(grp)
        B[c] = e.assign(g=e['type'].map(grp)).groupby('g').CBM_USD.sum().reindex(order_b).fillna(0) / 1e6
        assert abs(B[c].sum() * 1e6 - s8.loc[c, 'sum_CBM_USD']) < 1, c
    B = pd.DataFrame(B).T
    pd.concat([D, B.add_prefix('CBM_MUSD_')], axis=1).round(3).to_csv(os.path.join(HERE, 'Fig3_cost_data.csv'))

    fig = plt.figure(figsize=(7.2, 3.7))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.2, 1], wspace=0.3, left=0.085, right=0.99, top=0.95, bottom=0.37)
    ax = fig.add_subplot(gs[0]); x = np.arange(len(CASES)); w = 0.55
    keys = [k for k, _ in cat] + ['Capital recovery and income tax']
    bot = np.zeros(len(CASES))
    for i, k in enumerate(keys):
        ax.bar(x, D[k], w, bottom=bot, color=C[i], edgecolor='k', lw=0.3, label=k); bot += D[k].values
    ax.bar(x, D['By-product credits'], w, color='w', edgecolor='k', lw=0.3, hatch='/////', label='By-product credits')
    ax.plot(x, D['MSP'], 'kd', ms=4.5, mfc='w', mew=0.8, label='MSP', zorder=5)
    for xi, (m, b) in enumerate(zip(D['MSP'], bot)):
        ax.text(xi, b + 25, 'MSP %.0f' % m, ha='center', va='bottom', fontsize=6.8)
    ax.axhline(0, color='k', lw=0.5)
    ax.set_xticks(x); ax.set_xticklabels(CASES); ax.set_xlim(-0.6, 2.6)
    ax.set_ylim(-200, 2150); ax.set_ylabel('Cost per tonne FAME (USD t$^{-1}$)')
    ax.tick_params(axis='x', which='both', top=False)
    ax.legend(loc='upper left', bbox_to_anchor=(-0.16, -0.08), ncol=2, fontsize=6.2, handlelength=1.2,
              columnspacing=0.8)
    tag(ax, '(a)')

    bx = fig.add_subplot(gs[1]); bot = np.zeros(len(CASES))
    for i, k in enumerate(order_b):
        bx.bar(x, B[k], w, bottom=bot, color=C[i], edgecolor='k', lw=0.3, label=k); bot += B[k].values
    for xi, (b, f) in enumerate(zip(bot, D['FCI_MUSD'])):
        bx.text(xi, b + 0.06, 'FCI %.2f' % f, ha='center', va='bottom', fontsize=6.8)
    bx.set_xticks(x); bx.set_xticklabels(CASES); bx.set_xlim(-0.6, 2.6); bx.set_ylim(0, 4.4)
    bx.tick_params(axis='x', which='both', top=False)
    bx.set_ylabel('Bare-module cost (MUSD, 2026)')
    bx.legend(loc='upper left', bbox_to_anchor=(-0.18, -0.08), ncol=2, fontsize=6.2, handlelength=1.2,
              columnspacing=0.8)
    tag(bx, '(b)')
    save(fig, 'Fig3_cost_breakdown')


# ---------------------------------------------------------------- Fig. 4: GWP contribution and LUC
def fig4():
    cb = pd.read_csv(os.path.join(R, 'job10', 'job10_gwp_contrib_kgCO2e_per_t.csv')).set_index('case')
    sm = pd.read_csv(os.path.join(R, 'job10', 'job10_summary.csv')).set_index('case')
    luc = pd.read_csv(os.path.join(R, 'job11', 'job11_luc.csv'))
    cat = [('Oil supply and transport', ['oil supply', 'oil transport']),
           ('Methanol supply', ['methanol supply']),
           ('K$_2$CO$_3$ and H$_2$SO$_4$ supply', ['K2CO3 supply', 'H2SO4 supply']),
           ('Chemicals transport', ['chemicals transport']),
           ('Electricity', ['electricity']),
           ('Wastewater and waste treatment', ['wastewater treatment', 'solid and hazardous waste']),
           ('Boiler fuel and carbonate CO$_2$', ['LPG (supply + combustion)', 'residue firing (fossil C, CH4, N2O)',
                                                 'carbonate CO2 vent'])]
    rows = []
    for c in CASES:
        f = sm.loc[c, 'share_energy'] / 37.0          # kg CO2e per t FAME -> g CO2e per MJ, energy allocation
        d = {k: cb.loc[c, cols].sum() * f for k, cols in cat}
        assert abs(sum(d.values()) - sm.loc[c, 'gate_energy_g_MJ']) < 1e-3, c
        d['Truck and tanker to Rotterdam'] = sm.loc[c, 'distribution_g_MJ']
        d['Combustion (fossil methanol carbon)'] = sm.loc[c, 'use_fossil_methoxy_g_MJ']
        assert abs(sum(d.values()) - sm.loc[c, 'WtW_energy_g_MJ']) < 1e-3, c
        d['RED II total'] = sm.loc[c, 'RED_total_g_MJ']
        rows.append(pd.Series(d, name=c))
    D = pd.DataFrame(rows); D.round(3).to_csv(os.path.join(HERE, 'Fig4_gwp_data.csv'))
    L = luc[luc.case.isin(['JCO', 'BFVO'])].copy()
    L[['case', 'reference land use', 'el_g_per_MJ_FAME_alloc', 'RED_total_g_MJ', 'RED_saving_pct']].to_csv(
        os.path.join(HERE, 'Fig4_luc_data.csv'), index=False)

    fig = plt.figure(figsize=(7.2, 3.4))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.1], wspace=0.78, left=0.075, right=0.985, top=0.95, bottom=0.37)
    ax = fig.add_subplot(gs[0]); x = np.arange(3); w = 0.55; bot = np.zeros(3)
    keys = [k for k in D.columns if k != 'RED II total']
    for i, k in enumerate(keys):
        ax.bar(x, D[k], w, bottom=bot, color=C[i], edgecolor='k', lw=0.3, label=k); bot += D[k].values
    ax.plot(x + 0.38, D['RED II total'], 'k<', ms=4.5, mfc='w', mew=0.8, label='RED II total', zorder=5)
    for xi, v in enumerate(D['RED II total']):
        ax.text(xi + 0.47, v, '%.1f' % v, ha='left', va='center', fontsize=6.5)
    thr = 94 * 0.35
    ax.axhline(thr, color='k', ls='--', lw=0.6)
    ax.text(2.85, thr + 0.6, '65 % saving (32.9)', fontsize=6.5, va='bottom', ha='right')
    ax.set_xticks(x); ax.set_xticklabels(CASES); ax.set_xlim(-0.6, 2.9); ax.set_ylim(0, 42)
    ax.tick_params(axis='x', which='both', top=False)
    ax.set_ylabel('GHG emissions (g CO$_2$e MJ$^{-1}$)')
    ax.legend(loc='upper left', bbox_to_anchor=(-0.22, -0.08), ncol=2, fontsize=6.1, handlelength=1.2,
              columnspacing=0.7)
    tag(ax, '(a)')

    bx = fig.add_subplot(gs[1])
    lab = {'annual cropland': 'Annual cropland', 'grassland': 'Grassland',
           'grassland, severely degraded (eB)': 'Degraded grassland (e$_B$ bonus)',
           'dry woodland 10-30 % canopy': 'Dry woodland, 10-30 % canopy', 'scrubland': 'Scrubland',
           'dry forest >30 % canopy (not RED II eligible)': 'Dry forest, >30 % canopy$^{a}$',
           'existing cropland': 'Existing cropland', 'pasture (grassland)': 'Pasture',
           'cerrado-type scrubland (Africa value as proxy)': 'Cerrado-type scrubland$^{b}$'}
    Lj = L[L.case == 'JCO']; Lb = L[L.case == 'BFVO']
    yj = np.arange(len(Lj))[::-1] + len(Lb) + 1; yb = np.arange(len(Lb))[::-1]
    bx.barh(yj, Lj.RED_total_g_MJ, 0.6, color=C[4], edgecolor='k', lw=0.3, label='JCO')
    bx.barh(yb, Lb.RED_total_g_MJ, 0.6, color=C[1], edgecolor='k', lw=0.3, label='BFVO')
    bx.axvline(0, color='k', lw=0.5)
    bx.axvline(thr, color='k', ls='--', lw=0.6); bx.axvline(94, color='k', ls=':', lw=0.8)
    bx.text(98, len(L) + 0.5, 'Fossil\ncomparator', fontsize=6.2, va='top')
    bx.set_yticks(np.r_[yj, yb])
    bx.set_yticklabels([lab[s] for s in np.r_[Lj['reference land use'].values, Lb['reference land use'].values]],
                       fontsize=6.5)
    bx.set_ylim(-0.7, len(L) + 0.7); bx.set_xlim(-150, 300)
    bx.tick_params(axis='y', which='both', right=False, left=False)
    bx.set_xlabel('RED II total with land-use change (g CO$_2$e MJ$^{-1}$)')
    bx.legend(loc='upper right', fontsize=6.5)
    bx.text(-0.52, -0.25, '$^{a}$Not eligible under RED II.  $^{b}$Africa scrubland carbon stock used as a proxy.',
            transform=bx.transAxes, fontsize=6.0, va='top', ha='left')
    tag(bx, '(b)')
    save(fig, 'Fig4_gwp_contribution_luc')


# ---------------------------------------------------------------- Fig. 6: parity extract
def fig6():
    P = pd.read_csv(os.path.join(R, 'job14', 'job14_surrogate_predictions.csv'))
    M = pd.read_csv(os.path.join(R, 'job14', 'job14_surrogate_metrics.csv'))
    outs = [('MSP_USD_t', 'MSP (USD t$^{-1}$)'), ('RED_total_g_MJ', 'RED II GHG (g CO$_2$e MJ$^{-1}$)'),
            ('CED_MJ_MJ', 'Fossil CED (MJ MJ$^{-1}$)')]
    sets = [('veg_CWVO', 'CWVO'), ('veg_BFVO', 'BFVO'), ('jco', 'JCO')]
    P[(P.split == 'test') & P.output.isin([o for o, _ in outs])].to_csv(
        os.path.join(HERE, 'Fig6_parity_data.csv'), index=False)
    fig, axs = plt.subplots(3, 3, figsize=(7.2, 7.1))
    fig.subplots_adjust(left=0.1, right=0.98, top=0.95, bottom=0.07, wspace=0.45, hspace=0.42)
    k = 0
    for i, (s, sn) in enumerate(sets):
        for j, (o, ol) in enumerate(outs):
            ax = axs[i, j]; q = P[(P.set == s) & (P.output == o) & (P.split == 'test')]
            g, a = q[q.model == 'GPR'], q[q.model == 'ANN']
            lo = min(q.aspen.min(), q.surrogate.min()); hi = max(q.aspen.max(), q.surrogate.max())
            pad = 0.06 * (hi - lo); lo, hi = lo - pad, hi + pad
            ax.plot([lo, hi], [lo, hi], 'k-', lw=0.6, zorder=1)
            ax.plot(g.aspen, g.surrogate, 'o', ms=3.4, mfc='none', mec=C[0], mew=0.8, label='GPR', zorder=3)
            ax.plot(a.aspen, a.surrogate, '^', ms=3.2, mfc='none', mec=C[1], mew=0.8, label='ANN', zorder=2)
            ax.set_xlim(lo, hi); ax.set_ylim(lo, hi); ax.set_aspect('equal', adjustable='box')
            tk = [t for t in matplotlib.ticker.MaxNLocator(nbins=4).tick_values(lo, hi)
                  if lo + 0.1 * (hi - lo) <= t <= hi]
            ax.set_xticks(tk); ax.set_yticks(tk)
            m = M[(M.set == s) & (M.output == o)].set_index('model')
            ax.text(0.96, 0.04, 'R$^2$ GPR %.3f\nR$^2$ ANN %.3f' % (m.loc['GPR', 'R2_test'], m.loc['ANN', 'R2_test']),
                    transform=ax.transAxes, ha='right', va='bottom', fontsize=6.5)
            ax.set_title('%s: %s' % (sn, ol), fontsize=7.5)
            ax.set_xlabel('Process model', fontsize=7); ax.set_ylabel('Surrogate', fontsize=7)
            ax.text(-0.04, 1.03, '(%s)' % 'abcdefghi'[k], transform=ax.transAxes, ha='right', va='bottom',
                    fontsize=8.5, fontweight='bold'); k += 1
            if i == 0 and j == 0:
                ax.legend(loc='upper left', fontsize=6.5, handletextpad=0.3, borderpad=0.3)
    save(fig, 'Fig6_parity')


# ---------------------------------------------------------------- Fig. 2: LCA system boundary
def fig2():
    fig = plt.figure(figsize=(7.2, 4.2)); ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 72); ax.set_ylim(0, 42); ax.axis('off')
    fs = 6.2

    def box(x, y, w, h, s, ls='-', lw=0.6, fc='w', fsz=fs):
        ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec='k', lw=lw, ls=ls))
        ax.text(x + w / 2, y + h / 2, s, ha='center', va='center', fontsize=fsz, linespacing=1.15)

    def arr(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle='-|>', mutation_scale=6, lw=0.6, color='k',
                                     shrinkA=0, shrinkB=0))

    # boundaries
    ax.add_patch(Rectangle((0.6, 0.6), 70.8, 40.8, fc='none', ec='k', lw=0.8, ls=(0, (1, 1.5))))
    ax.text(1.4, 40.7, 'Extended system: delivered to Rotterdam and burned (well to wheel; RED II Annex V)',
            fontsize=6.8, va='top', fontweight='bold')
    ax.add_patch(Rectangle((1.6, 1.6), 50.6, 36.8, fc=(0.95, 0.95, 0.95), ec='k', lw=0.8, ls=(0, (4, 2))))
    ax.text(2.4, 37.9, 'Base system: cradle to plant gate', fontsize=6.8, va='top', fontweight='bold')

    # oil supply (left)
    oils = [(23.4, 'Waste cottonseed oil\n(CWVO): no burden up\nto collection; truck\n100 km'),
            (17.8, 'Fresh oil blend (BFVO):\nBrazilian soybean oil\nproxy; tanker 6,340 km,\ntruck 30 km'),
            (12.2, 'Raw Jatropha oil (JCO):\ncultivation, pressing\nand local transport\n(Ndong et al., 2009)')]
    for y, s in oils:
        box(2.6, y, 12.6, 5.2, s, fsz=5.9)
        arr(15.2, y + 2.6, 18.0, y + 2.6)

    # chemicals and utilities (top)
    tops = ['Methanol\n(natural gas),\nsea 8,000 km', 'K$_2$CO$_3$,\nsea 18,500 km',
            'H$_2$SO$_4$,\nsea 8,000 km', 'Electricity,\nGhana grid,\n530 g kWh$^{-1}$',
            'Water for\nwash, boiler\nand cooling']
    xs = [18.0, 24.9, 31.8, 38.7, 45.6]
    for x, s in zip(xs, tops):
        box(x, 30.4, 6.4, 5.4, s, fsz=5.5)
        arr(x + 3.2, 30.4, x + 3.2, 28.6)
    ax.text(18.0, 36.2, 'Chemicals by sea to Tema, then by truck 30 km to the plant', fontsize=5.9, va='bottom')

    # plant
    ax.add_patch(Rectangle((18.0, 12.0), 34.0, 16.6, fc='w', ec='k', lw=1.0))
    ax.text(35.0, 27.8, 'Biodiesel plant near Tema (Aspen Plus model)', ha='center', va='top', fontsize=6.8,
            fontweight='bold')
    u1 = ['Acid\nesterification\n(JCO only)', 'FFA\nneutralisation\nby K$_2$CO$_3$', 'Trans-\nesterification',
          'Methanol\nrecovery', 'Phase\nseparation\nand wash']
    ux = [19.0, 25.6, 32.2, 38.8, 45.4]
    for i, (x, s) in enumerate(zip(ux, u1)):
        box(x, 19.2, 5.6, 5.6, s, ls='--' if i == 0 else '-', lw=0.5, fsz=5.8)
        if i < 4:
            arr(x + 5.6, 22.0, ux[i + 1], 22.0)
    u2 = ['K$_2$CO$_3$ recovery\nand recycle', 'Glycerol flash,\nmethanol drying', 'FAME\npurification',
          'Residue-fired\nboiler (steam)']
    for x, s in zip([19.0, 27.3, 35.6, 43.9], u2):
        box(x, 13.0, 7.2, 4.6, s, lw=0.5, fsz=5.8)

    # outputs (bottom)
    bots = ['Glycerol\nco-product\n(energy\nallocation)', 'K$_2$SO$_4$\nco-product\n(no burden)',
            'Wastewater\ntreatment\n(aerobic)', 'K$_2$CO$_3$ purge\n(landfill);\nsurplus residue\n(incinerated)',
            'CO$_2$ from\ncarbonate\n(vented)']
    for x, s in zip(xs, bots):
        box(x, 3.0, 6.4, 5.6, s, fsz=5.5)
        arr(x + 3.2, 12.0, x + 3.2, 8.6)

    # FAME and extended chain (right)
    arr(52.0, 22.0, 55.6, 22.0)
    ax.text(52.6, 21.5, 'FAME\nat gate', ha='left', va='top', fontsize=5.6)
    box(55.6, 19.2, 6.6, 5.6, 'Truck 30 km\nto Tema\nport')
    arr(62.2, 22.0, 63.2, 22.0)
    box(63.2, 19.2, 7.4, 5.6, 'Tanker\n8,132 km to\nRotterdam')
    arr(66.9, 19.2, 66.9, 16.6)
    box(63.2, 11.0, 7.4, 5.6, 'Combustion\n(fossil carbon\nof methanol)')
    ax.text(62.6, 30.0, 'Functional unit:\n1 MJ FAME\n(LHV 37 MJ kg$^{-1}$)', ha='center', va='center',
            fontsize=6.2)
    box(53.6, 2.0, 17.0, 7.6, 'Outside both systems:\ncapital goods and labour;\nland-use change (scenarios only);\n'
        'glycerol use beyond the gate', ls=':', fsz=5.8)
    save(fig, 'Fig2_LCA_boundary')


if __name__ == '__main__':
    style()
    todo = sys.argv[1:] or ['fig2', 'fig3', 'fig4', 'fig6']
    for f in todo:
        globals()[f]()
