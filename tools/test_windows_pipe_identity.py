"""Actual Win32 identity/ACL invariants; no accounts or system policy modified."""
import copy
import os
import unittest
import uuid

from command_result_codec import ProtocolError
from windows_pipe_identity import ACCESS, VerifiedPipeListener, process_identity, verify_acl


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.me = process_identity(os.getpid())

    def test_identity_is_stable_for_original_process(self):
        self.assertEqual(process_identity(os.getpid()), self.me)
        self.assertTrue(self.me['user_sid'].startswith('S-1-'))
        self.assertTrue(self.me['logon_sid'].startswith('S-1-5-5-'))
        self.assertGreater(self.me['creation_time'], 0)

    def test_actual_pipe_has_exact_protected_logon_acl(self):
        address = r'\\.\pipe\yx-cwb-verified-'+str(uuid.uuid4())
        with VerifiedPipeListener(address, expected_peer=self.me, authkey=b'x'*32) as listener:
            verify_acl(listener.security, self.me['logon_sid'])
            self.assertFalse(ACCESS & 4)  # No FILE_CREATE_PIPE_INSTANCE via generic write grant.
            self.assertEqual(len(listener.security['entries']), 1)

    def test_existing_name_is_not_adopted(self):
        address = r'\\.\pipe\yx-cwb-verified-'+str(uuid.uuid4())
        with VerifiedPipeListener(address, expected_peer=self.me, authkey=b'x'*32):
            with self.assertRaises(OSError) as raised:
                VerifiedPipeListener(address, expected_peer=self.me, authkey=b'y'*32)
            self.assertEqual(raised.exception.winerror, 5)

    def test_broad_inherited_or_wrong_logon_acl_rejected(self):
        good = dict(protected=True, entries=[dict(type=0, mask=ACCESS, sid=self.me['logon_sid'])])
        variants = [dict(good, protected=False), dict(good, entries=[])]
        for field, value in [('mask', ACCESS|4), ('sid', 'S-1-1-0'), ('sid', 'S-1-5-7'), ('type', 1)]:
            bad = copy.deepcopy(good)
            bad['entries'][0][field] = value
            variants.append(bad)
        for value in variants:
            with self.assertRaises(ProtocolError):
                verify_acl(value, self.me['logon_sid'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
