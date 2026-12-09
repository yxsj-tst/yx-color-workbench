"""Meaningful failure paths for the new CI admission and aggregate gates."""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from merge_policy import JOB_STEPS
from repo_checks import CheckFailure,inspect_file,successful_gate

ROOT = Path(__file__).resolve().parents[2]

class GateTests(unittest.TestCase):
    def test_force_added_private_and_binary_files_fail(self):
        for path in ('review/runtime-private/a.json','review/intake/private/frame.png','.ci-deps/sdk/a.h','plugin.dll'):
            with self.subTest(path=path),self.assertRaises(CheckFailure):
                inspect_file(path,b'{}')

    def test_credential_rejection_does_not_echo_credential(self):
        token='gh'+'p_'+'A'*32
        with self.assertRaises(CheckFailure) as error:
            inspect_file('config.txt',token.encode())
        self.assertNotIn(token,str(error.exception))

    def test_duplicate_or_nonfinite_json_fails(self):
        for data in (b'{"a":1,"a":2}',b'{"a":NaN}'):
            with self.subTest(data=data),self.assertRaises(CheckFailure):
                inspect_file('config.json',data)

    def test_source_and_reviewed_synthetic_assets_are_allowed(self):
        inspect_file('tools/example.py',b'x = 1\n')
        inspect_file('review/generated/synthetic-v0/example.png',b'not decoded here')

    def test_failed_cancelled_skipped_unknown_or_empty_cannot_pass_gate(self):
        for state in ('failure','cancelled','skipped','unknown'):
            self.assertFalse(successful_gate(['success',state]))
        self.assertFalse(successful_gate([]))

    def test_all_successful_dependencies_pass(self):
        self.assertTrue(successful_gate(['success','success','success']))

    def test_merge_gate_requires_product_test_job(self):
        self.assertEqual(
            JOB_STEPS.get('product'),
            'Run product test suite',
        )

    def test_ci_gate_accepts_all_four_successful_dependencies(self):
        result = self._run_ci_gate('success,success,success,success')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ci_gate_does_not_duplicate_workflow_dependency_count(self):
        result = self._run_ci_gate('success,success,success,success,success')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ci_gate_rejects_unsuccessful_dependency(self):
        result = self._run_ci_gate('success,failure,success,success')
        self.assertNotEqual(result.returncode, 0)

    def test_workflow_wires_product_into_aggregate_gate(self):
        workflow = (ROOT / '.github/workflows/ci.yml').read_text(encoding='utf-8')
        self.assertIn('  product:\n', workflow)
        self.assertIn('needs: [portable, product, windows, native]', workflow)

    def test_product_job_installs_qt_egl_runtime(self):
        workflow = (ROOT / '.github/workflows/ci.yml').read_text(encoding='utf-8')
        product = self._job_block(workflow, 'product')
        self.assertIn('sudo apt-get install --no-install-recommends -y libegl1', product)

    def test_windows_job_owns_windows_pipe_runtime_test(self):
        workflow = (ROOT / '.github/workflows/ci.yml').read_text(encoding='utf-8')
        windows = self._job_block(workflow, 'windows')
        self.assertIn(
            'python -B -m unittest product.tests.test_runtime_write_path',
            windows,
        )

    @staticmethod
    def _job_block(workflow, name):
        marker = f'  {name}:\n'
        start = workflow.index(marker) + len(marker)
        remainder = workflow[start:]
        next_job = re.search(r'^  [a-z][a-z0-9-]*:\n', remainder, re.MULTILINE)
        return remainder[:next_job.start()] if next_job else remainder

    @staticmethod
    def _run_ci_gate(results):
        environment = os.environ.copy()
        environment['RESULTS'] = results
        return subprocess.run(
            [sys.executable, '-B', 'tools/ci/check_gate.py'],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

if __name__=='__main__':
    unittest.main()
