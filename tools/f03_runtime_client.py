"""Live pipe client validates original response bytes before exposing a result."""
import ctypes as c,struct,time
from ctypes import wintypes as w
import windows_pipe_identity as win
from c02_native_command_client import Client as LegacyClient
from c02_native_session_client import read,peek,write
import command_request_codec as request
from command_result_codec import ProtocolError
from f03_runtime_response_codec import ResponseGate,validate
class Client(LegacyClient):
 def __init__(self,address,expected_server,*,expected_binding,expected_input_hash):
  self.expected_binding=expected_binding;self.expected_input_hash=expected_input_hash;self.pending=None;self.gate=ResponseGate();self.last_raw=None;self.last_normalized=None;self.next_index=0
  super().__init__(address,expected_server);self.next_index=self.hello['request_index']+1;self.next_generation=self.hello['binding_generation']
 def receive(self):
  try:
   end=time.monotonic()+8;available=w.DWORD()
   while time.monotonic()<end:
    win.checked(peek(self.handle,None,0,None,c.byref(available),None))
    if available.value:break
    time.sleep(.01)
   else:raise ProtocolError('reply timeout')
   buffer=c.create_string_buffer(65536);n=w.DWORD();win.checked(read(self.handle,buffer,len(buffer),c.byref(n),None));raw=buffer.raw[:n.value];self.last_raw=raw.hex()
   if self.pending is None:
    v=validate(raw,binding=self.expected_binding,input_hash=self.expected_input_hash)
    if v['kind']!='hello':raise ProtocolError('hello required')
    return v
   v,m=self.gate.consume(raw,message=self.pending,hello={**self.hello,'binding_generation':self.sent_generation},binding=self.expected_binding,input_hash=self.expected_input_hash,next_index=self.next_index);self.last_normalized=m;self.next_index+=1;self.next_generation=v['binding_generation'];return v
  except (ProtocolError,OSError,ValueError,KeyError,TypeError) as error:
   self.gate.fail();self.last_normalized=None;self.close();raise ProtocolError(str(error)) from error
 def send_json(self,raw,*,session=None,generation=None):
  if self.gate.failed:raise ProtocolError('consumer latched closed before send')
  self.pending=request.decode(raw);generation=self.next_generation if generation is None else generation;self.sent_generation=generation
  self.last_raw=None;self.last_normalized=None;self.gate.result=None;self.gate.observed=None;self.gate.outcome='unknown'
  try:return super().send_json(raw,session=session,generation=generation)
  except (ProtocolError,OSError,ValueError,KeyError,TypeError) as error:
   self.gate.fail();self.close();raise ProtocolError(str(error)) from error
  finally:self.pending=None
