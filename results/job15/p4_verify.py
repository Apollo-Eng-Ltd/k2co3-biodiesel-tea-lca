"""Paper 4, job 15: evaluate the Aspen check cases of the NSGA-II designs.

Runs the job 8-11 scripts (through job 14's p4_targets.run, job 14 params with the MP-steam rule)
on aspen/job13/opt15 after `python3 export_job13.py opt15` (run in aspen/flowsheet).
Each case is evaluated under the feed label of its optimisation set: o15c_* as CWVO,
o15b_* as BFVO, o15j_* as JCO. Writes results/job15/job15_verify_targets.csv.
Usage (from the PC folder root): python results/job15/p4_verify.py [SUB]  (SUB opt15 default, or inf15, ver15b; stdlib only)
"""
import os, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'results', 'job14'))
import p4_targets as pt
SUB = sys.argv[1] if len(sys.argv) > 1 else 'opt15'
pt.INPUTS[SUB] = ['s_FFA_wt', 's_R', 's_t_min', 's_T_C', 's_rec', 's_PT1_bar']
LAB = {'o15c': 'CWVO', 'o15b': 'BFVO', 'o15j': 'JCO', 'o15k': 'JCO'}   # o15k = Jatropha round 2 (after infill)
cases = [r['case'] for r in pt.rows(os.path.join(ROOT, 'results', 'job13', SUB, 'job13_%s_summary.csv' % SUB))]
jobs = [(c, LAB[c[:4]]) for c in cases]
table, fails = pt.run(SUB, jobs, SUB)
for ext in ('targets.csv', 'failures.json'):
    shutil.copyfile(os.path.join(ROOT, 'results', 'job14', 'job14_%s_' % SUB + ext), os.path.join(HERE, 'job15_%s_' % SUB + ext))
print('written results/job15/job15_%s_targets.csv' % SUB, len(table), 'rows,', len(fails), 'failures')
