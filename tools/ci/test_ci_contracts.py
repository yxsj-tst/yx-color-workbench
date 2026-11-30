"""Meaningful failure paths for the new CI admission and aggregate gates."""
import unittest
from repo_checks import CheckFailure,inspect_file,successful_gate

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

if __name__=='__main__':
    unittest.main()
