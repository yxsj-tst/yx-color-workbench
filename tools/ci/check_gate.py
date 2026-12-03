"""Final CI status; skipped, failed, cancelled or missing dependencies fail closed."""
import os
from repo_checks import successful_gate

results = os.environ.get('RESULTS', '').split(',')
if len(results) != 3 or not successful_gate(results):
    raise SystemExit('CI dependency failed/cancelled/skipped/missing: '+repr(results))
print('ci-gate: all dependencies successful; runtime/release not granted')
