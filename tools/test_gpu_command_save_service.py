import copy
import hashlib
import tempfile
from pathlib import Path
import unittest
import command_request_codec as request
from command_result_codec import ProtocolError
from gpu_command_save_service import GPUCommandSaveService,make_ticket
from restore_recovery_service import canonical
class GPUCommandSaveTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  b={k:f'{n:08d}-1111-4111-8111-111111111111' for n,k in enumerate(['installation_id','obs_context_id','obs_source_uuid','filter_instance_id'],1)}
  raw=bytes([128,64,32,255]);(self.root/'a.bin').write_bytes(raw)
  self.context=dict(format='rgba8',width=1,height=1,custom=True,source_srgb=False,filter_srgb=False,input_sha256=hashlib.sha256(raw).hexdigest())
  self.m=dict(schema=request.SCHEMA,operation='submit',request_id='88888888-1111-4111-8111-111111111111',command_id='c1',requested_binding=b,input_semantics_hash=hashlib.sha256(canonical(self.context)).hexdigest(),compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload={'a':50,'b':0})
  self.record=dict(request=self.m,request_hash=request.semantic_hash(self.m),result_revision=1)
  self.graph=dict(uuid=b['obs_source_uuid'],filters=[dict(uuid=b['filter_instance_id'],id='p4-gpu-identity-filter',enabled=True,settings=dict(lab_revision=1,lab_gain=.5,lab_command=self.record))]);self.save_graph()
  pixels=bytes([64,32,16,255])
  for n in ['save-1-first.bin','save-1-repeat.bin','reader-0-first.bin','reader-0-repeat.bin']:(self.root/n).write_bytes(pixels)
  encoded,pin=make_ticket(self.m,root=self.root,context=self.context,writer_pid=100);(self.root/'ticket.json').write_bytes(encoded);self.service=GPUCommandSaveService(self.root/'ticket.json',ticket_pin=pin)
  self.query=dict(schema=request.SCHEMA,operation='query',request_id='99999999-1111-4111-8111-111111111111',command_id='c1',requested_binding=b,expected_request_hash=request.semantic_hash(self.m))
  self.obs=dict(pid=101,loaded=True,update_calls=0,binding=b,index=0,input_hash=self.m['input_semantics_hash'],width=1,height=1,source_flags=9,filter_flags=1,revision=1,settings=[dict(gain=.5,settings_gain=.5,revision=1,settings_revision=1,updates=1)],saved_command=copy.deepcopy(self.record))
  self.kw=dict(query=self.query,reader_pid=101,reader_returncode=0,reader_prefix=self.root/'reader')
 def save_graph(self):(self.root/'saved.json').write_bytes(canonical(self.graph))
 def inspect(self):return self.service.inspect(self.obs,**self.kw)
 def inventory(self):return {p.name:p.read_bytes() for p in self.root.iterdir()}
 def test_query_missing_completion_is_readonly(self):
  before=self.inventory();r=self.inspect();self.assertEqual(r['status'],'unknown');self.assertEqual(r['execution'],'saved_command_observed');self.assertEqual(before,self.inventory())
 def test_explicit_publish_then_confirmed_query_stays_blocked(self):
  r=self.service.confirm(self.obs,session_can_confirm=True,**self.kw);self.assertEqual(r['status'],'save_confirmed_process_restart');self.assertEqual(r['write_gate'],'blocked');self.assertFalse(r['may_replay']);before=self.inventory();self.assertEqual(self.inspect(),r);self.assertEqual(before,self.inventory())
 def test_confirmation_requires_trusted_authority(self):
  before=self.inventory()
  with self.assertRaises(ProtocolError):self.service.confirm(self.obs,**self.kw)
  self.assertEqual(before,self.inventory())
 def test_same_pixels_without_command_cannot_confirm(self):
  del self.graph['filters'][0]['settings']['lab_command'];self.save_graph();self.obs['saved_command']=None;self.assertEqual(self.inspect()['execution'],'unknown')
 def test_wrong_command_hash_is_unknown(self):
  self.record['request_hash']='b'*64;self.save_graph();self.obs['saved_command']=copy.deepcopy(self.record);self.assertEqual(self.inspect()['execution'],'unknown')
 def test_same_process_not_restart_evidence(self):
  self.kw['reader_pid']=100;self.obs['pid']=100;self.assertEqual(self.inspect()['status'],'unknown')
 def test_changed_ticket_fails_closed(self):
  (self.root/'ticket.json').write_bytes(b'{}');self.assertEqual(self.inspect()['status'],'unknown')
 def test_missing_completion_does_not_repair(self):
  self.service.confirm(self.obs,session_can_confirm=True,**self.kw);(self.root/'completion.json').unlink();before=self.inventory();self.assertEqual(self.inspect()['status'],'unknown');self.assertEqual(before,self.inventory())
 def test_conflicting_completion_never_overwritten(self):
  (self.root/'completion.json').write_bytes(b'{}')
  with self.assertRaises(ProtocolError):self.service.confirm(self.obs,session_can_confirm=True,**self.kw)
  self.assertEqual((self.root/'completion.json').read_bytes(),b'{}')
if __name__=='__main__':unittest.main()
