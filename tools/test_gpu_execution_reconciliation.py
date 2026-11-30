import copy
import json
import unittest
import command_request_codec as codec
from gpu_execution_reconciliation import reconcile
class ReconciliationTests(unittest.TestCase):
 def setUp(self):
  identity={k:f'{n:08d}-1111-4111-8111-111111111111' for n,k in enumerate(['installation_id','obs_context_id','obs_source_uuid','filter_instance_id'],1)}
  self.message=dict(schema=codec.SCHEMA,operation='submit',request_id='88888888-1111-4111-8111-111111111111',command_id='c1',requested_binding=identity,input_semantics_hash='a'*64,compatibility=copy.deepcopy(codec.COMPATIBILITY),expected_revision=0,action='set_scratch',payload={'a':50,'b':0})
  base_state=dict(gain=1,settings_gain=1,revision=0,settings_revision=0,updates=1,gain_user_value=False)
  self.baseline=dict(pid=123,binding=identity,frame_time=1,input_ticks=1,filter_ticks=1,settings=[base_state],update_calls=0)
  self.response=dict(index=2,pid=123,applied=False,reason='observe',revision=1,update_calls=1,frame_time=2,input_ticks=2,filter_ticks=2,settings=[dict(gain=.5,settings_gain=.5,revision=1,settings_revision=1,updates=2,gain_user_value=True)],binding=identity,receipt=dict(command_id='c1',request_hash=codec.semantic_hash(self.message),execution='observed_applied',revision=1,gain=.5,update_calls=1))
 def decide(self,response=None,raw=None):
  report=reconcile(raw if raw is not None else json.dumps(self.response if response is None else response),message=self.message,pid=123,index=2,baseline=self.baseline)
  self.assertEqual(report['write_gate'],'blocked');self.assertFalse(report['may_replay']);self.assertEqual(report['persistence'],'unverified');return report['execution']
 def test_verified_volatile_receipt(self):self.assertEqual(self.decide(),'observed_applied')
 def test_matching_state_without_receipt_is_unknown(self):
  self.response['receipt']=None;self.assertEqual(self.decide(),'unknown')
 def test_wrong_command_digest_is_unknown(self):
  self.response['receipt']['request_hash']='b'*64;self.assertEqual(self.decide(),'unknown')
 def test_wrong_binding_is_unknown(self):
  self.response['binding']=copy.deepcopy(self.response['binding']);self.response['binding']['obs_source_uuid']='99999999-1111-4111-8111-111111111111';self.assertEqual(self.decide(),'unknown')
 def test_stale_response_index_is_unknown(self):
  self.response['index']=1;self.assertEqual(self.decide(),'unknown')
 def test_other_process_is_unknown(self):
  self.response['pid']=124;self.assertEqual(self.decide(),'unknown')
 def test_callback_not_applied_is_unknown(self):
  self.response['settings'][0]['updates']=1;self.assertEqual(self.decide(),'unknown')
 def test_boolean_counter_is_unknown(self):
  self.response['settings'][0]['revision']=True;self.assertEqual(self.decide(),'unknown')
 def test_malformed_and_duplicate_keys_are_unknown(self):
  self.assertEqual(self.decide(raw='{bad'),'unknown');self.assertEqual(self.decide(raw=json.dumps(self.response).replace('"pid": 123','"pid":123,"pid":123')),'unknown')
 def test_correlated_preupdate_failure_does_not_enable_retry(self):
  r=self.response;r['revision']=0;r['update_calls']=0;r['settings']=copy.deepcopy(self.baseline['settings']);r['receipt'].update(execution='not_executed',revision=0,gain=1,update_calls=0);self.assertEqual(self.decide(),'not_executed')
 def test_disconnected_has_no_execution_fact(self):
  report=reconcile(None,message=self.message,pid=123,index=2,baseline=self.baseline);self.assertEqual(report['execution'],'unknown');self.assertFalse(report['may_replay'])
if __name__=='__main__':unittest.main()
