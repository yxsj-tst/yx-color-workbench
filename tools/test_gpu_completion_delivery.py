import copy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
from gpu_completion_delivery import CompletionDeliveryGate,SCHEMA
from gpu_completion_controller import execute
from restore_recovery_service import canonical
class DeliveryTests(unittest.TestCase):
 def setUp(self):
  self.q=dict(schema='yx-color-workbench.scratch-command-request.v0-draft',operation='query',request_id='88888888-1111-4111-8111-111111111111',command_id='A',requested_binding={k:f'{n:08d}-1111-4111-8111-111111111111' for n,k in enumerate(['installation_id','obs_context_id','obs_source_uuid','filter_instance_id'],1)},expected_request_hash='a'*64)
  self.p=dict(schema='gpu-command-save-observation-v0-lab',status='unknown',execution='saved_command_observed',result={'revision':1,'state_hash':'b'*64},persistence_scope='none',write_gate='blocked',may_replay=False,reason='completion_missing');self.gate=CompletionDeliveryGate(self.q)
 def envelope(self,payload=None,operation='query',q=None):
  q=q or self.q;return dict(schema=SCHEMA,operation=operation,**{k:q[k] for k in ['request_id','command_id','requested_binding','expected_request_hash']},payload=copy.deepcopy(payload or self.p))
 def consume(self,raw,**kwargs):
  r=self.gate.consume(raw,query=kwargs.get('query',self.q),operation=kwargs.get('operation','query'));self.assertEqual(r['write_gate'],'blocked');self.assertFalse(r['may_replay']);return r
 def prime(self):return self.consume(canonical(self.envelope()))
 def test_lost_reply_preserves_known_execution_not_confirmation(self):
  self.prime();r=self.consume(None,operation='confirm');self.assertEqual(r['status'],'unknown');self.assertEqual(r['result'],self.p['result']);self.assertEqual(r['execution'],'saved_command_observed');self.assertEqual(r['persistence_scope'],'none')
 def test_partial_reply_is_not_success(self):
  self.prime();r=self.consume(canonical(self.envelope())[:50]);self.assertEqual(r['status'],'unknown');self.assertEqual(r['result'],self.p['result'])
 def test_correlated_confirm_can_confirm_without_write_grant(self):
  p=copy.deepcopy(self.p);p.update(status='save_confirmed_process_restart',persistence_scope='process_restart_readback');r=self.consume(canonical(self.envelope(p,'confirm')),operation='confirm');self.assertEqual(r['status'],'save_confirmed_process_restart')
 def test_wrong_query_scope_exposes_no_prior_result(self):
  self.prime();q=copy.deepcopy(self.q);q['expected_request_hash']='c'*64;r=self.consume(canonical(self.envelope(q=q)),query=q);self.assertIsNone(r['result']);self.assertIsNotNone(self.gate.known_result)
 def test_stale_request_id_does_not_confirm(self):
  self.prime();e=self.envelope();e['request_id']='99999999-1111-4111-8111-111111111111';self.assertEqual(self.consume(canonical(e))['status'],'unknown')
 def test_unknown_schema_and_duplicate_keys_fail_closed(self):
  self.prime();e=self.envelope();e['schema']='future';self.assertEqual(self.consume(canonical(e))['status'],'unknown')
  raw=canonical(self.envelope()).replace(b'"operation":"query"',b'"operation":"query","operation":"query"');self.assertEqual(self.consume(raw)['status'],'unknown')
 def test_changed_result_cannot_overwrite_same_command(self):
  self.prime();p=copy.deepcopy(self.p);p['result']['revision']=2;r=self.consume(canonical(self.envelope(p)));self.assertEqual(r['result']['revision'],1);self.assertEqual(self.gate.known_result['revision'],1)
 def test_delivery_cannot_grant_ready(self):
  self.prime();p=copy.deepcopy(self.p);p['write_gate']='ready';r=self.consume(canonical(self.envelope(p)));self.assertEqual(r['status'],'unknown')
 def test_response_mutation_does_not_change_known_fact(self):
  r=self.prime();r['result']['revision']=99;self.assertEqual(self.gate.known_result['revision'],1)
 def test_query_controller_never_calls_confirm(self):
  with tempfile.TemporaryDirectory() as directory:
   observed=Path(directory)/'observed.json';observed.write_bytes(b'{}');config=dict(ticket_path='unused',ticket_pin='a'*64,observation_path=str(observed),reader_pid=1,reader_returncode=0,reader_prefix='unused',query=self.q)
   with patch('gpu_completion_controller.GPUCommandSaveService') as service,patch('gpu_completion_controller.GPUCompletionAttemptService') as confirmation:
    service.return_value.inspect.return_value=self.p;execute(config,'query');service.return_value.confirm.assert_not_called();confirmation.assert_not_called()
if __name__=='__main__':unittest.main()
