import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
import command_request_codec as request
from command_result_codec import ProtocolError
from gpu_completion_attempt_service import GPUCompletionAttemptService
from restore_recovery_service import publish_completion_record
class CompletionAttemptTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  b={k:f'{n:08d}-1111-4111-8111-111111111111' for n,k in enumerate(['installation_id','obs_context_id','obs_source_uuid','filter_instance_id'],1)}
  self.m=dict(schema=request.SCHEMA,operation='submit',request_id='88888888-1111-4111-8111-111111111111',command_id='A',requested_binding=b,input_semantics_hash='a'*64,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload={'a':50,'b':0})
  self.q=dict(schema=request.SCHEMA,operation='query',request_id='99999999-1111-4111-8111-111111111111',command_id='A',requested_binding=b,expected_request_hash=request.semantic_hash(self.m))
  self.service=GPUCompletionAttemptService(self.root/'ticket.json',ticket_pin='b'*64)
  self.service._ticket=Mock(return_value=dict(root=str(self.root),original_request=self.m))
  self.proof=dict(schema='unit-publication-proof',result=dict(revision=1,state_hash='c'*64))
  self.service._proof=Mock(return_value=self.proof);self.kw=dict(query=self.q,reader_pid=200,reader_returncode=0,reader_prefix=self.root/'reader')
 def attempt(self,**kwargs):return self.service.confirm({},session_can_confirm=True,**self.kw,**kwargs)
 def check_unknown(self,r):
  self.assertEqual(r['status'],'unknown');self.assertEqual(r['execution'],'saved_command_observed');self.assertEqual(r['result'],self.proof['result']);self.assertEqual(r['write_gate'],'blocked');self.assertFalse(r['may_replay']);self.assertEqual(r['persistence_scope'],'none')
 def inventory(self):return {p.name:p.read_bytes() if p.is_file() else 'directory' for p in self.root.iterdir()}
 def test_healthy_control(self):self.assertEqual(self.attempt()['status'],'save_confirmed_process_restart')
 def test_prepublication_failures_preserve_known_result(self):
  for stage in ['before_open','prefix_written','record_closed']:
   with self.subTest(stage=stage):
    def fault(name):
     if name==stage:raise OSError(5,'injected publication failure')
    self.check_unknown(self.attempt(fault=fault));self.assertFalse((self.root/'completion.json').exists())
 def test_readonly_inspect_never_finishes_partial_file(self):
  def fault(stage):
   if stage=='prefix_written':raise OSError(28,'injected full disk')
  self.check_unknown(self.attempt(fault=fault));before=self.inventory();self.check_unknown(self.service.inspect({},**self.kw));self.assertEqual(before,self.inventory())
 def test_published_cleanup_error_is_unknown_until_query(self):
  def fault(stage):
   if stage=='published':raise OSError(5,'injected cleanup failure')
  self.check_unknown(self.attempt(fault=fault));before=self.inventory();self.assertEqual(self.service.inspect({},**self.kw)['status'],'save_confirmed_process_restart');self.assertEqual(before,self.inventory())
 def test_occupied_directory_is_preserved(self):
  (self.root/'completion.json').mkdir();self.check_unknown(self.attempt());self.assertTrue((self.root/'completion.json').is_dir())
 def test_conflicting_record_is_preserved(self):
  (self.root/'completion.json').write_bytes(b'{"old":true}');self.check_unknown(self.attempt());self.assertEqual((self.root/'completion.json').read_bytes(),b'{"old":true}')
 def test_no_auto_retry_after_publication_failure(self):
  def fault(stage):
   if stage=='record_closed':raise OSError(5,'injected publication failure')
  with patch('gpu_completion_attempt_service.publish_completion_record',wraps=publish_completion_record) as publisher:
   self.check_unknown(self.attempt(fault=fault));self.assertEqual(publisher.call_count,1)
 def test_invalid_proof_is_not_relabelled_known_execution(self):
  self.service._proof.side_effect=ProtocolError('invalid execution evidence')
  with self.assertRaises(ProtocolError):self.attempt()
  self.assertEqual(self.inventory(),{})
 def test_authority_rejected_before_proof(self):
  with self.assertRaises(ProtocolError):self.service.confirm({},**self.kw)
  self.service._proof.assert_not_called()
if __name__=='__main__':unittest.main()
