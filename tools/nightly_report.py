"""Nightly data check for the repo, used by the GitHub Actions backup job (.github/workflows/nightly-check.yml).

Runs tools/qa_data.py --doi (every DOI looked up at doi.org, plus the data, evidence, figure, tour and receptor-map
checks), then writes reports/nightly-check.md and the day's row in reports/history.csv in the same format the local
sync job uses. Prints the commit subject on the last line.

    python tools/nightly_report.py --day 2026-11-30 [--source "GitHub Actions"]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument('--day', required=True)
ap.add_argument('--source', default='GitHub Actions')
a = ap.parse_args()
os.makedirs(os.path.join(ROOT, 'shots'), exist_ok=True)

t0 = time.time()
r = subprocess.run([sys.executable, '-X', 'utf8', 'tools/qa_data.py', '--doi'], cwd=ROOT, capture_output=True,
                   text=True, encoding='utf-8', errors='replace', timeout=2400)
mins = (time.time() - t0) / 60
out = (r.stdout or '') + (r.stderr or '')
m = re.search(r'evidence items on regions (\d+), stimulation (\d+), tour items (\d+), figures used (\d+), DOIs (\d+)', out)
regions = re.search(r'regions (\d+) ', out)
try:
    issues = json.load(open(os.path.join(ROOT, 'shots', 'qa_data.json'), encoding='utf-8'))
except Exception:
    issues = None
ok_run = r.returncode == 0 and m is not None and issues is not None
n_doi = int(m.group(5)) if m else 0
doi_bad = len(issues.get('DOI: not found at doi.org', [])) if issues else 0
doi_unchecked = len(issues.get('DOI: could not check', [])) if issues else 0
other = {k: v for k, v in (issues or {}).items() if not k.startswith('DOI:')}
n_other = sum(len(v) for v in other.values())

lines = [f'# Nightly check, {a.day}', '',
         'Run every night against the project data: every DOI is looked up at doi.org, and the region',
         'data, evidence fields, figure files, tours and receptor maps are checked (`tools/qa_data.py --doi`).',
         f'This run: {a.source}.', '']
if not ok_run:
    lines += ['**The check did not finish tonight.** Last lines of its output:', '', '```', out.strip()[-800:], '```']
else:
    lines += ['| Item | Result |', '|---|---|',
              f'| Regions | {regions.group(1) if regions else "?"} |',
              f'| Evidence entries on regions | {m.group(1)} |',
              f'| Stimulation cards | {m.group(2)} |',
              f'| Evidence-tour items | {m.group(3)} |',
              f'| Figures in use | {m.group(4)} |',
              f'| DOIs checked at doi.org | {n_doi} |',
              f'| DOIs not found | {doi_bad} |',
              f'| DOIs that could not be checked tonight | {doi_unchecked} |',
              f'| Other data findings | {n_other} |',
              f'| Run time | {mins:.1f} min |', '']
    if doi_bad or other:
        lines.append('## Findings')
        for k, v in sorted((issues or {}).items()):
            if k == 'DOI: could not check':
                continue
            lines.append(f'- **{k}** ({len(v)}): ' + '; '.join(str(x) for x in v[:12]) + (' ...' if len(v) > 12 else ''))
    else:
        lines.append('No findings.')
rep = os.path.join(ROOT, 'reports')
os.makedirs(rep, exist_ok=True)
open(os.path.join(rep, 'nightly-check.md'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
hist = os.path.join(rep, 'history.csv')
head = 'date,finished,dois_checked,dois_not_found,dois_unchecked,other_findings,minutes'
rows = open(hist, encoding='utf-8').read().splitlines() if os.path.exists(hist) else [head]
rows = [l for l in rows if l and not l.startswith(a.day + ',')]
rows.append(f'{a.day},{"yes" if ok_run else "no"},{n_doi},{doi_bad},{doi_unchecked},{n_other},{mins:.1f}')
open(hist, 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
if ok_run:
    print(f'Nightly check {a.day}: {n_doi - doi_bad - doi_unchecked} of {n_doi} DOIs resolve, {n_other} data findings')
else:
    print(f'Nightly check {a.day}: check did not finish')
