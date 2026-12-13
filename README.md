# Unsupported K₂CO₃ biodiesel: techno-economic and life cycle optimisation

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25169345.svg)](https://doi.org/10.5281/zenodo.25169345)

Process models, cost and life cycle models, surrogate models, optimisation and uncertainty analysis behind the paper:

> Mensah, J.M., Boakye, P., Boadi, D., Kornyo, O., Ohemeng-Boahen, G., Boakye, C., Obeng-Yeboah, G., Ampomah, W., Mensah, P.F. Techno-economic and life cycle optimisation of biodiesel production with unsupported K₂CO₃ from waste, fresh and Jatropha oils in Ghana. Manuscript for *Journal of Cleaner Production* (citation and DOI to be added on publication).

The work models a 10,000 t/y FAME plant in Ghana that uses unsupported K₂CO₃, which both catalyses transesterification and neutralises the free fatty acids of the oil. An Aspen Plus V11 flowsheet, fitted to the experimental study of Boakye (2013), supplies the mass and energy balances. These feed a module cost model (Turton et al., 2018), a discounted cash flow that gives the minimum selling price (MSP), and an ISO 14040/44 life cycle assessment with the RED II greenhouse gas calculation for export to the EU. Gaussian process surrogates trained on 250 sampled flowsheets drive NSGA-II on the MSP against the RED II total, the selected designs are re-run in Aspen Plus, and Monte Carlo and Sobol analyses test the results under parameter uncertainty.

Oils: waste cottonseed oil (CWVO), waste soybean oil (SWVO), a fresh cottonseed-soybean blend (BFVO), a waste-oil blend (BWVO), Jatropha oil after acid esterification (EJCO) and raw Jatropha oil (JCO). The paper reports CWVO, BFVO and JCO in the main text and the others in its Supplementary Information.

## Contents

| Folder | Step | Main files |
| --- | --- | --- |
| `aspen/flowsheet/` | Writes the Aspen Plus input files and exports their results | `gen_job7.py` (base cases), `gen_job13.py` (sampling), `gen_job15.py` (verification), `export_job7.py`, `export_job13.py`, NRTL and UNIFAC parameter blocks |
| `aspen/job7/` | Base design for each oil | `j7b_<OIL>.inp` and `.bkp`, Aspen results (`.probe.txt`), `j7b_design.json` |
| `aspen/job13/` | Sampled and verification flowsheets | `veg/` (150 vegetable-oil cases), `jco/` (100 Jatropha cases), `pilot/`, `opt15/`, `ver15b/`, `inf15/` (selected and infill designs); `.inp`, `.bkp`, `.probe.txt` and the design file of each set |
| `aspen/` | Runs Aspen Plus from Python and reads results | `p4_run_case.py`, `p4_bkp_probe.py`, `p4_dump_results.py` (Windows, Aspen Plus V11, pywin32) |
| `results/job7/` | Stream and block results of the base designs | `j7b_<OIL>_streams.csv`, `j7b_<OIL>_blocks.csv`, `j7b_summary.csv` |
| `results/job13/` | Stream and block results of every sampled and verification case | `veg/`, `jco/`, `pilot/`, `opt15/`, `ver15b/`, `inf15/` |
| `results/job8/` | Equipment sizing and costing, cost of manufacture | `p4_cost.py`, `p4_cost_params.json`, equipment and utility tables |
| `results/job9/` | Discounted cash flow, MSP, NPV | `p4_cashflow.py`, `p4_cf_sens.py`, `p4_cashflow_params.json`, cash-flow tables |
| `results/job10/` | Life cycle inventory | `p4_lci.py`, `p4_lci_sens.py`, `p4_lci_params.json`, inventories per oil |
| `results/job11/` | Impact assessment (GHG, RED II, fossil CED, AP, EPm, EPf, water), land-use change | `p4_lcia.py`, `p4_lcia_params.json`, contribution tables |
| `results/job12/` | Comparison with RED II values and published studies | `p4_benchmark.py`, benchmark tables, Fig. 5 |
| `results/job14/` | Surrogate training data, GPR and ANN fits, test metrics | `p4_targets.py`, `p4_surrogate.py`, `p4_parity.py` |
| `results/job15/` | NSGA-II optimisation, adaptive infill, Aspen verification | `p4_optimise.py`, `p4_verify.py`, Pareto fronts, selected and verified designs |
| `results/job16/` | Monte Carlo (5,000 samples) and Sobol indices | `p4_uncertainty.py`, parameter table, samples, summaries |
| `results/job18/` | Figures and the process flow diagram | `p4_figs.py`, `pfd_drawio.py`, `Fig1_PFD_A3.drawio` (editable in draw.io), plotted data |

## Requirements

- Python 3.10 or later. The cost, cash-flow and life cycle scripts (jobs 8 to 12) use the standard library only.
- Surrogates, optimisation, uncertainty and figures: see `requirements.txt` (versions used: scikit-learn 1.9.1, pymoo 0.6.2, SALib 1.6, numpy 2.2, scipy 1.15, pandas 2.3, matplotlib 3.10).
- Aspen Plus V11 on Windows, only to re-run the flowsheets. Every result the later steps need is already in `results/`, so all steps from costing onwards run without Aspen Plus.

```
pip install -r requirements.txt
```

## Reproducing the results

Run each command from the repository root.

```
# 1. Base designs (Aspen Plus V11 on Windows): write, run and export
cd aspen/flowsheet && python gen_job7.py b && cd ../..
python aspen/p4_run_case.py aspen/job7/j7b_CWVO.inp          # repeat for each oil
cd aspen/flowsheet && python export_job7.py j7b_ && cd ../..

# 2. Costing, cash flow and life cycle assessment of the base designs
python results/job8/p4_cost.py --prefix j7b --cases CWVO,SWVO,BFVO,BWVO,EJCO,JCO
python results/job9/p4_cashflow.py --prefix j7b --cases CWVO,SWVO,BFVO,BWVO,EJCO,JCO
python results/job10/p4_lci.py
python results/job11/p4_lcia.py
python results/job12/p4_benchmark.py

# 3. Sampling (Aspen Plus), training targets and surrogates
cd aspen/flowsheet
python gen_job13.py pilot
python gen_job13.py veg 150 1301
python gen_job13.py jco 100 1302
#    run every case in aspen/job13/<set>/ with aspen/p4_run_case.py, then:
python export_job13.py veg                                   # and jco, pilot
cd ../..
python results/job14/p4_targets.py veg                       # and jco, pilot
python results/job14/p4_surrogate.py
python results/job14/p4_parity.py

# 4. Optimisation and verification in Aspen Plus
python results/job15/p4_optimise.py fit
python results/job15/p4_optimise.py nsga
cd aspen/flowsheet && python gen_job15.py ../../results/job15/job15_verify_designs.json opt15 && cd ../..
#    run the cases in aspen/job13/opt15/, export them, then:
python results/job15/p4_verify.py opt15
python results/job15/p4_optimise.py infill                   # Jatropha infill round: inf15, then aug and nsga again

# 5. Uncertainty and sensitivity
python results/job16/p4_uncertainty.py --N 2048 --nmc 5000

# 6. Figures
python results/job18/p4_figs.py
python results/job18/pfd_drawio.py results/job18/Fig1_PFD_A3     # process flow diagram (draw.io file and preview)
```

Each script describes its options in its header. Steps 2, 5 and 6 and the surrogate fits run from the stored results without Aspen Plus. The surrogate models are not stored (they depend on the scikit-learn version); `p4_surrogate.py` and `p4_optimise.py fit` refit them in a few minutes.

## Data sources

- Feed properties and reaction data: Boakye, P., 2013. Biodiesel Production from Selected Non-Edible Feedstocks using Unsupported Potassium Carbonate. Kwame Nkrumah University of Science and Technology, Kumasi. http://ir.knust.edu.gh/handle/123456789/5515
- Kinetics: Noureddini, H., Zhu, D., 1997. J. Am. Oil Chem. Soc. 74, 1457-1463.
- NRTL parameters: Albuquerque et al., 2020. Fuel 271, 117688.
- Costing: Turton et al., 2018. Analysis, Synthesis, and Design of Chemical Processes, 5th ed.
- Life cycle factors: Edwards et al., 2019 (JRC input data for the RED II default values); Hurtig et al., 2026 (proposed revision of Annex V); IPCC 2019 and 2021; EF 3.0 characterisation factors.
- Prices: listed with their sources in `results/job8/p4_cost_params.json`, `results/job9/p4_cashflow_params.json` and `results/job16/job16_parameters.csv`.

## Licence

Code: MIT licence (`LICENSE`). Data, results and figures: Creative Commons Attribution 4.0 International (`LICENSE-DATA`).

## How to cite

Please cite the paper above and this archive:

> Mensah, J.M., Boakye, P., Boadi, D., Kornyo, O., Ohemeng-Boahen, G., Boakye, C., Obeng-Yeboah, G., Ampomah, W., Mensah, P.F., 2026. Unsupported K2CO3 biodiesel: techno-economic and life cycle optimisation (models, data and scripts), version 1.0.0. Zenodo. https://doi.org/10.5281/zenodo.25169346

The DOI 10.5281/zenodo.25169345 always resolves to the latest version.

## Contact

Patrick Boakye (corresponding author), Department of Chemical Engineering, Kwame Nkrumah University of Science and Technology, Kumasi, Ghana.
