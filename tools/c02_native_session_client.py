"""Exact 77-byte experimental frame client; kernel-checks server, no role grants."""
import ctypes as c,json,struct,time
from ctypes import wintypes as w
import windows_pipe_identity as win
read=win.api(win.K,'ReadFile',[w.HANDLE,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.c_void_p])
peek=win.api(win.K,'PeekNamedPipe',[w.HANDLE,c.c_void_p,w.DWORD,c.c_void_p,c.POINTER(w.DWORD),c.c_void_p])
write=win.api(win.K,'WriteFile',[w.HANDLE,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.c_void_p])
class Client:
 def __init__(self,address,expected_server):
  self.handle=None;deadline=time.monotonic()+8
  while time.monotonic()<deadline:
   h=win.create_file(address,win.ACCESS,0,None,3,0,None)
   if h!=win.INVALID:break
   time.sleep(.025)
  else:raise TimeoutError('native pipe unavailable')
  self.handle=h
  try:
   self.guard=win.PeerGuard(h,expected_server,server_side=False);mode=w.DWORD(2);win.checked(win.pipe_state(h,c.byref(mode),None,None));self.security=win.pipe_acl(h);win.verify_acl(self.security,expected_server['logon_sid']);self.hello=self.receive()
  except BaseException:self.close();raise
 def receive(self):
  deadline=time.monotonic()+8;available=w.DWORD()
  while time.monotonic()<deadline:
   win.checked(peek(self.handle,None,0,None,c.byref(available),None))
   if available.value:break
   time.sleep(.01)
  else:raise TimeoutError('native reply timeout')
  data=c.create_string_buffer(16384);n=w.DWORD();win.checked(read(self.handle,data,len(data),c.byref(n),None));return json.loads(data.raw[:n.value])
 def send(self,operation=1,*,session=None,generation=None,revision=0,value=22,flags=0,magic=b'YXCS3A01'):
  session=self.hello['connection_session_id'] if session is None else session;generation=self.hello['binding_generation'] if generation is None else generation
  raw=struct.pack('<8sII37sQqq',magic,operation,flags,session.encode()+b'\0',generation,revision,value);n=w.DWORD();win.checked(write(self.handle,raw,len(raw),c.byref(n),None));assert n.value==len(raw);return raw.hex(),self.receive()
 def close(self):
  if getattr(self,'guard',None):self.guard.close();self.guard=None
  if self.handle is not None:win.close(self.handle);self.handle=None
if __name__=='__main__':
 import argparse
 from pathlib import Path
 p=argparse.ArgumentParser();p.add_argument('--pipe',required=True);p.add_argument('--server',required=True);p.add_argument('--out',required=True);a=p.parse_args();client=Client(a.pipe,json.loads(Path(a.server).read_text()));Path(a.out).write_text(json.dumps(dict(hello=client.hello,security=client.security)));client.close()
