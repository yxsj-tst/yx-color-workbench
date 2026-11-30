"""Cursor corruption/inflight boundaries without opening a process or OBS."""
import json
from pathlib import Path
import tempfile
import unittest

from command_result_codec import ProtocolError
from live_obs_observation import consumed_cursor
from test_command_result_codec import sample


class CursorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.results, self.trigger = root/'results.jsonl', root/'trigger.txt'
        self.response = sample(dict(operation='query', request_status='handled', outcome='accepted',
            execution_status='accepted', persistence_status='pending', scope='none',
            result_revision=3, observed_revision=3, write_gate='blocked'))
        self.entries = [dict(request=dict(request_id=self.response['request_id'], command_id=self.response['command_id'],
            requested_binding=self.response['requested_binding'], expected_request_hash=self.response['request_hash']))]

    def cursor(self):
        return consumed_cursor(self.entries, self.results, self.trigger)

    def test_empty_and_complete_cursor(self):
        self.assertEqual(self.cursor(), 0)
        self.results.write_text(json.dumps(self.response)+'\n')
        self.trigger.write_text('1')
        self.assertEqual(self.cursor(), 1)

    def test_inflight_partial_or_unmatched_cursor_fails_closed(self):
        self.trigger.write_text('1')
        with self.assertRaises(ProtocolError):
            self.cursor()
        self.results.write_text(json.dumps(self.response))
        with self.assertRaises(ProtocolError):
            self.cursor()
        self.results.write_text(json.dumps(self.response)+'\n')
        self.trigger.write_text('0')
        with self.assertRaises(ProtocolError):
            self.cursor()

    def test_foreign_reply_and_exhausted_response_count_rejected(self):
        self.trigger.write_text('1')
        changed = dict(self.response, command_id='foreign')
        self.results.write_text(json.dumps(changed)+'\n')
        with self.assertRaises(ProtocolError):
            self.cursor()
        self.results.write_text((json.dumps(self.response)+'\n')*2)
        with self.assertRaises(ProtocolError):
            self.cursor()


if __name__ == '__main__':
    unittest.main(verbosity=2)
