"""The no-caller control for curriculum iteration 2: the SAME corpus pipeline minus the caller arm.

Iteration 2's phase brick differs from the champion's in two ways at once - the corpus (a league pack instead of the plan world)
and the presence of the phase-3 caller - and the acceptance measured the net: -5.30 against it3 and -3.20 against planmix. This
control isolates the caller: the four selves' packs are still on disk (`D:/ares/pack/curr2_*`), so a brick trained on those four
alone answers "did the caller cost the coverage, or was the corpus enough?".

    py -3 ml/run_curr2nc_cells.py
"""
import json
import os
import sys

sys.path.insert(0, 'ml')
import league_eval

root = 'C:/ares/tmp/curr2nc_cells'
cand = 'D:/ares/bundles/2026-12-10_curr2nc/models'
champion = 'D:/ares/bundles/2026-12-09_j117/models'
results = {}
for name, path in league_eval.HELD_OUT.items():
    results[name] = league_eval.one_way(cand, path, os.path.join(root, name, 'candidate'), 1500, [], 201)
    print('%s: %.2f%% [%.2f, %.2f]' % (name, 100 * results[name]['score'], 100 * results[name]['ci'][0],
                                       100 * results[name]['ci'][1]), flush=True)
champion_cells = {'it3': 0.6283333333333333, 'planmix': 0.5783333333333333}
payload = {name: {'candidate': value['score'], 'champion': champion_cells[name],
                  'difference': value['score'] - champion_cells[name]} for name, value in results.items()}
print(json.dumps(payload, indent=1))
json.dump(payload, open(os.path.join(root, 'verdict.json'), 'w', encoding='utf-8'), indent=1)
