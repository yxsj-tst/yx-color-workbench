import copy
import unittest
from unittest.mock import Mock,patch
import command_request_codec as request
from command_result_codec import ProtocolError
from gpu_historical_query_service import HistoricalGPUQueryService
class HistoricalQueryTests(unittest.TestCase):
 def setUp(self):
  identity={k:f'{n:08d}-1111-4111-8111-111111111111' for n,k in enumerate(['installation_id','obs_context_id','obs_source_uuid','filter_instance_id'],1)}
  self.old=dict(schema=request.SCHEMA,operation='submit',request_id='88888888-1111-4111-8111-111111111111',command_id='A',requested_binding=identity,input_semantics_hash='a'*64,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload={'a':50,'b':0})
  self.new=copy.deepcopy(self.old);self.new.update(command_id='B',expected_revision=1,payload={'a':25,'b':0})
  self.current=Mock();self.current._ticket.return_value={'original_request':self.new};self.current._proof.return_value={'result':{'revision':2,'state_hash':'b'*64}}
  self.service=HistoricalGPUQueryService('unused.json',archive_pin='c'*64,expected_message=self.old,current_service=self.current)
  self.old_result={'revision':1,'state_hash':'d'*64};patcher=patch.object(self.service,'_history_proof',return_value={'result':self.old_result});self.history=patcher.start();self.addCleanup(patcher.stop)
  self.query=dict(schema=request.SCHEMA,operation='query',request_id='99999999-1111-4111-8111-111111111111',command_id='A',requested_binding=identity,expected_request_hash=request.semantic_hash(self.old))
  self.obs={'settings':[{'gain':.25}]}
 def inspect(self):
  r=self.service.inspect(query=self.query,current_observation=self.obs,reader_pid=123,reader_returncode=0,reader_prefix='unused-reader')
  self.assertEqual(r['write_gate'],'blocked');self.assertFalse(r['may_replay']);return r
 def test_historical_result_and_current_are_separate(self):
  r=self.inspect();self.assertEqual(r['result']['revision'],1);self.assertEqual(r['observed']['revision'],2);self.assertNotEqual(r['result']['state_hash'],r['observed']['state_hash'])
 def test_bad_history_keeps_current_without_old_result(self):
  self.history.side_effect=ProtocolError('bad completion');r=self.inspect();self.assertEqual(r['status'],'unknown');self.assertIsNone(r['result']);self.assertEqual(r['observed']['revision'],2)
 def test_missing_current_does_not_borrow_archived_state(self):
  self.obs=None;r=self.inspect();self.assertEqual(r['result']['revision'],1);self.assertIsNone(r['observed']);self.current._proof.assert_not_called()
 def test_current_proof_divergent_keeps_old_result_only(self):
  self.current._proof.side_effect=ProtocolError('current divergence');r=self.inspect();self.assertEqual(r['result']['revision'],1);self.assertIsNone(r['observed'])
 def test_wrong_query_hash_exposes_neither_result_nor_current(self):
  self.query['expected_request_hash']='f'*64;r=self.inspect();self.assertIsNone(r['result']);self.assertIsNone(r['observed']);self.history.assert_not_called();self.current._ticket.assert_not_called()
 def test_wrong_query_identity_exposes_nothing(self):
  self.query=copy.deepcopy(self.query);self.query['requested_binding']['obs_source_uuid']='77777777-1111-4111-8111-111111111111';r=self.inspect();self.assertIsNone(r['result']);self.assertIsNone(r['observed'])
 def test_reply_mutation_does_not_overwrite_archive_result(self):
  r=self.inspect();r['result']['revision']=99;self.assertEqual(self.inspect()['result']['revision'],1);self.assertEqual(self.old_result['revision'],1)
if __name__=='__main__':unittest.main()
