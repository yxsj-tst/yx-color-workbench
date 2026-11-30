"""Native strict-request envelope client; raw JSON is passed unchanged."""
import ctypes as c,struct
from ctypes import wintypes as w
from c02_native_session_client import Client as SessionClient,write
import windows_pipe_identity as win
class Client(SessionClient):
 def send_json(self,raw,*,session=None,generation=None):
  if isinstance(raw,str):raw=raw.encode('utf-8')
  session=self.hello['connection_session_id'] if session is None else session;generation=self.hello['binding_generation'] if generation is None else generation
  packet=struct.pack('<8s37sQI',b'YXCS3B01',session.encode()+b'\0',generation,len(raw))+raw;n=w.DWORD();win.checked(write(self.handle,packet,len(packet),c.byref(n),None));assert n.value==len(packet);return packet.hex(),self.receive()
