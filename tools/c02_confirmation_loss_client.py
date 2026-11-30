"""Test client: abandon an actual queued confirmation, never accept a partial reply."""
import ctypes as c,json,struct,time
from ctypes import wintypes as w
from c02_native_command_client import Client
from c02_native_session_client import write,read,peek
import windows_pipe_identity as win
class ConfirmationLossClient(Client):
 def lose_confirmation(self,raw,mode):
  assert mode in ('unread_disconnect','prefix_disconnect')
  if isinstance(raw,str):raw=raw.encode('utf-8')
  packet=struct.pack('<8s37sQI',b'YXCS3B01',self.hello['connection_session_id'].encode()+b'\0',self.hello['binding_generation'],len(raw))+raw
  n=w.DWORD();win.checked(write(self.handle,packet,len(packet),c.byref(n),None));assert n.value==len(packet)
  available=w.DWORD();deadline=time.monotonic()+8
  while time.monotonic()<deadline:
   win.checked(peek(self.handle,None,0,None,c.byref(available),None))
   if available.value:break
   time.sleep(.01)
  else:raise TimeoutError('confirmation never entered pipe')
  prefix=b'';error=0
  if mode=='prefix_disconnect':
   assert available.value>17;buffer=c.create_string_buffer(17);n=w.DWORD();ok=read(self.handle,buffer,17,c.byref(n),None);error=0 if ok else c.get_last_error();assert not ok and error==234 and n.value==17
   prefix=buffer.raw[:n.value]
   try:json.loads(prefix.decode('utf-8'))
   except (ValueError,UnicodeError):pass
   else:raise AssertionError('truncated reply parsed as valid')
  trace=dict(mode=mode,queued_response_bytes=available.value,received_bytes=len(prefix),prefix_hex=prefix.hex(),read_error=error,accepted_complete_response=False,client_persistence='unknown',write_gate='blocked',may_replay=False,old_session=self.hello['connection_session_id'],server_incarnation=self.hello['server_incarnation'])
  self.close();return packet.hex(),trace
