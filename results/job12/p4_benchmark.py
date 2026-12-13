"""Paper 4, job 12: benchmark tables, EF 3.1 normalisation and GWP benchmark figure.

Reads ../job10/job10_summary.csv and ../job11/job11_summary.csv (relative to this file)
and writes the job12_*.csv tables and job12_gwp_benchmark.png beside this file.
Literature values and their sources are listed in claude/Paper4_job12_interpretation.md.
Run: python results/job12/p4_benchmark.py   (needs pandas and matplotlib)
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
LHV = 37.0  # MJ/kg FAME, RED II Annex III
s10 = pd.read_csv(HERE.parent / "job10" / "job10_summary.csv").set_index("case")
s11 = pd.read_csv(HERE.parent / "job11" / "job11_summary.csv").set_index("case")
r, v = s10, s11

# ---- GWP benchmarks, g CO2e/MJ FAME (label, value, to_market, own) ----
GWP = [
    ("Waste oil", "This study, RED II to Rotterdam", r.loc["CWVO", "RED_total_g_MJ"], True, True),
    ("Waste oil", "This study, plant gate", r.loc["CWVO", "gate_unallocated_kgCO2e_per_t"] / LHV, False, True),
    ("Waste oil", "RED II typical value", 11.2, True, False),
    ("Waste oil", "RED II default value", 14.9, True, False),
    ("Waste oil", "JRC 2026 proposed typical", 11.1, True, False),
    ("Waste oil", "Foteinis 2020, Greece", 14.0, False, False),
    ("Waste oil", "Casas 2024, UCO shipped to Spain", 607.6 / LHV, False, False),
    ("Waste oil", "Casas 2024, made in Colombia", 304.6 / LHV, False, False),
    ("Waste oil", "Patel 2025, India", 0.22 * 1000 / LHV, False, False),
    ("Waste oil", "McManus 2011, UK plant 1", 343 / 33, False, False),
    ("Waste oil", "McManus 2011, UK plant 2", 228 / 33, False, False),
    ("Soybean-type oil", "This study, RED II to Rotterdam", r.loc["BFVO", "RED_total_g_MJ"], True, True),
    ("Soybean-type oil", "RED II typical value", 42.2, True, False),
    ("Soybean-type oil", "RED II default value", 47.0, True, False),
    ("Soybean-type oil", "JRC 2026 proposed typical", 32.0, True, False),
    ("Jatropha", "This study, RED II to Rotterdam", r.loc["JCO", "RED_total_g_MJ"], True, True),
    ("Jatropha", "This study, ISO well to wheel", r.loc["JCO", "WtW_energy_g_MJ"], True, True),
    ("Jatropha", "Ndong 2009, West Africa", 23.5, True, False),
]
gwp = pd.DataFrame(GWP, columns=["feedstock", "source", "GWP_g_MJ", "to_market", "own"])
gwp["saving_vs_94"] = 1 - gwp.GWP_g_MJ / 94
gwp.round(3).to_csv(HERE / "job12_benchmark_gwp.csv", index=False)

# ---- RED II terms ----
red = pd.DataFrame({
    "pathway": ["WCO biodiesel (RED II typical)", "CWVO", "Soybean biodiesel (RED II typical)", "BFVO"],
    "eec": [0, r.loc["CWVO", "RED_eec_g_MJ"], 21.2, r.loc["BFVO", "RED_eec_g_MJ"]],
    "etd": [1.9, r.loc["CWVO", "distribution_g_MJ"], 8.9, r.loc["BFVO", "distribution_g_MJ"]],
    "total": [11.2, r.loc["CWVO", "RED_total_g_MJ"], 42.2, r.loc["BFVO", "RED_total_g_MJ"]]})
red["ep_by_difference"] = red.total - red.eec - red.etd
red.round(2).to_csv(HERE / "job12_red2_terms.csv", index=False)

# ---- fossil energy benchmarks, MJ/MJ ----
CED = [
    ("Waste oil", "This study, CWVO delivered", v.loc["CWVO", "CED_WtG_energy_per_MJ"], "fossil CED, delivered Rotterdam"),
    ("Waste oil", "This study, CWVO gate unallocated", v.loc["CWVO", "CED_gate_unalloc_per_t"] / 1000 / LHV, "fossil CED, gate"),
    ("Waste oil", "Patel and Singh 2025", 6.78 / LHV, "total CED, gate (abstract)"),
    ("Waste oil", "McManus 2011 plant 1", 11 / 33, "embodied energy, gate"),
    ("Waste oil", "McManus 2011 plant 2", 8 / 33, "embodied energy, gate"),
    ("Soybean-type oil", "This study, BFVO delivered", v.loc["BFVO", "CED_WtG_energy_per_MJ"], "fossil CED, delivered"),
    ("Soybean-type oil", "Pradhan et al. 2011, US", 1 / 5.54, "fossil energy ratio 5.54, plant gate"),
    ("Jatropha", "This study, JCO delivered", v.loc["JCO", "CED_WtG_energy_per_MJ"], "fossil CED, delivered"),
    ("Jatropha", "Ndong et al. 2009", 0.211, "fossil energy, well to tank"),
    ("Jatropha", "Achten et al. 2010", 0.222, "non-renewable energy per MJ in engine; reported NER 1.85"),
    ("Jatropha", "Khanam et al. 2021, prototype", 32982.4 / (400 * 33), "fossil CED per 400 L"),
]
ced = pd.DataFrame(CED, columns=["feedstock", "source", "fossil_MJ_per_MJ", "basis"])
ced["inverse"] = 1 / ced.fossil_MJ_per_MJ
ced.round(3).to_csv(HERE / "job12_benchmark_ced.csv", index=False)

# ---- inventory benchmarks per t FAME ----
inv = pd.DataFrame([
    ("This study CWVO", "K2CO3", 114.5, 9.0, 10.6, "655 MJ own residue"),
    ("This study JCO", "K2CO3", 122.3, 11.3, 17.6, "1792 MJ own residue"),
    ("Ndong et al. 2009", "NaOH", 112, 18, 22, "968 MJ natural gas"),
    ("JRC 2019 rapeseed", "not stated", 95.3, np.nan, 42, "1229 MJ steam"),
    ("Achten et al. 2010", "NaOH", 20 / 97 * 1000, 0.84 / 97 * 1000, np.nan, "not read"),
    ("Khanam et al. 2021 (0.88 kg/L)", "NaOH", 80 / (400 * 0.88) * 1000, 4.8 / (400 * 0.88) * 1000, np.nan, "not read")],
    columns=["source", "catalyst", "methanol_kg_t", "catalyst_kg_t", "electricity_kWh_t", "process_heat"])
inv.round(1).to_csv(HERE / "job12_benchmark_inventory.csv", index=False)

# ---- EF 3.1 normalisation (Andreasi Bassi et al. 2023, Table 10), person-eq per t FAME delivered ----
NF = {"GWP": 7550, "AP": 55.6, "EPm": 19.5, "EPf": 1.61, "CED": 65000}
cols = {"AP": "AP_WtG_energy_per_MJ", "EPm": "EPm_WtG_energy_per_MJ", "EPf": "EPf_WtG_energy_per_MJ", "CED": "CED_WtG_energy_per_MJ"}
N = pd.DataFrame({k: v[c] * LHV * 1000 / NF[k] for k, c in cols.items()})
N.insert(0, "GWP", r["WtW_energy_g_MJ"] / 1000 * LHV * 1000 / NF["GWP"])
N.loc[["CWVO", "BFVO", "EJCO", "JCO"]].round(4).to_csv(HERE / "job12_normalised_person_eq_per_t.csv")

# ---- figure ----
plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "legend.fontsize": 7, "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.dpi": 400, "savefig.bbox": "tight",
                     "legend.frameon": False, "axes.titlelocation": "left"})
FOC, OTH = "#1f5fa8", "#8c8c8c"
fig, ax = plt.subplots(figsize=(6.0, 4.9))
y, yt, yl, st = 0, [], [], []
for gr in ["Waste oil", "Soybean-type oil", "Jatropha"]:
    yt.append(y); yl.append(gr); st.append("hdr"); y += 1
    for _, rw in gwp[gwp.feedstock == gr].iterrows():
        c = FOC if rw.own else OTH
        ax.plot(rw.GWP_g_MJ, y, "o", ms=6 if rw.own else 5, mfc=c if rw.to_market else "white", mec=c, mew=1.2, zorder=3)
        ax.text(rw.GWP_g_MJ + 1.0, y, f"{rw.GWP_g_MJ:.1f}", va="center", fontsize=7, color=c)
        yt.append(y); yl.append(rw.source); st.append("own" if rw.own else "lit"); y += 1
    y += 0.3
ax.set_yticks(yt); ax.set_yticklabels(yl)
for t, s in zip(ax.get_yticklabels(), st):
    if s == "hdr":
        t.set_fontweight("bold"); t.set_fontsize(8)
    elif s == "own":
        t.set_color(FOC)
ax.tick_params(axis="y", length=0)
ax.set_ylim(y - 0.5, -0.8)
ax.axvline(94 * 0.35, ls="--", lw=0.8, color="#555555", zorder=1)
ax.text(94 * 0.35 + 0.6, -0.5, "65 % saving\nthreshold", fontsize=7, color="#555555", va="top")
ax.set_xlim(0, 52)
ax.set_xlabel("GHG emissions (g CO$_2$e per MJ FAME)")
# title removed for the journal figure (caption carries it)
# JRC 2026 = Hurtig et al. 2026, JRC142012, Table 42 (AR5 typical values, proposed for the delegated act)
ax.plot([], [], "o", mfc="k", mec="k", ms=5, label="to market")
ax.plot([], [], "o", mfc="white", mec="k", ms=5, label="plant gate only")
ax.legend(loc="lower right")
fig.savefig(HERE / "job12_gwp_benchmark.png")
plt.close(fig)
print("job 12 tables and figure written to", HERE)
