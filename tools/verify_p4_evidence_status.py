"""Check evidence accounting without converting subset tests into formal passes."""
import csv
import argparse
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--matrix', default='review/p4-evidence-status-2026-11-30.csv')
args = parser.parse_args()
with (repo/'review/p4-command-result-acceptance.csv').open(newline='', encoding='utf-8-sig') as source:
    plan = list(csv.DictReader(source))
with (repo/args.matrix).open(newline='', encoding='utf-8-sig') as source:
    evidence = list(csv.DictReader(source))
assert [row['id'] for row in plan] == [row['id'] for row in evidence]
assert len(evidence) == 18
assert all(row['status'] == 'planned' for row in plan)
assert all(row['formal_status'] == 'planned' and row['remaining'] for row in evidence)
for row in evidence:
    for reference in row['evidence'].split(';'):
        assert len(list(repo.glob(reference+'-*.md'))) == 1, reference
print('p4_evidence_status: items=18, formal_passes=0, remaining_documented=18, evidence_references=resolved')
print('p4_gate=not_passed; subset_evidence_is_not_product_acceptance')
