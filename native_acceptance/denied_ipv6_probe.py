"""Prospective exact denied import-time capability probe. Never allow a bind.
Pure predicate consumes observations from a pinned trusted adapter, not runtime proof.
"""
import hashlib,sys,types,socket
from pathlib import Path
MODULE='urllib3.util.connection'
SOURCE=Path('/nonexistent/local-user/Dear/.saya-tools/python/lib/python3.12/site-packages/urllib3/util/connection.py')
PINS={'/nonexistent/local-user/Dear/.saya-tools/python/lib/python3.12/site-packages/urllib3/util/connection.py': '0000000000000000000000000000000000000000000000000000000000000000', '/nonexistent/local-user/Dear/.saya-tools/python/lib/python3.12/site-packages/urllib3/__init__.py': '0000000000000000000000000000000000000000000000000000000000000000', '/nonexistent/local-user/Dear/.saya-tools/python/lib/python3.12/site-packages/urllib3/util/__init__.py': '0000000000000000000000000000000000000000000000000000000000000000', '/nonexistent/local-user/Dear/.saya-tools/python/lib/python3.12/site-packages/requests/__init__.py': '0000000000000000000000000000000000000000000000000000000000000000', '/nonexistent/local-user/Dear/.saya-tools/python/lib/python3.12/site-packages/urllib3-2.8.0.dist-info/METADATA': '0000000000000000000000000000000000000000000000000000000000000000'}
EXPECTED={'event':'socket.bind','address':('::1',0),'family':int(socket.AF_INET6),'type':int(socket.SOCK_STREAM),'proto':0,'socket_type_exact':True,'local_unbound':True,'frame_function':'_has_ipv6','frame_file':str(SOURCE),'frame_line':127,'caller_function':'<module>','caller_file':str(SOURCE),'caller_line':137,'module_identity_exact':True,'function_code_exact':True,'caller_code_exact':True,'host_local_exact':True,'socket_local_exact':True,'source_pins_exact':True}
class DeniedIPv6Probe(AssertionError):pass
class ProbeGate:
 def __init__(self):self.app_ready=False;self.count=0;self.terminal=False
 def observe(self,proof):
  if self.terminal or self.app_ready or self.count!=0 or type(proof) is not dict or set(proof)!=set(EXPECTED) or not all(type(proof[k]) is type(v) and proof[k]==v for k,v in EXPECTED.items()) or len(proof['address'])!=2 or type(proof['address'][0]) is not str or type(proof['address'][1]) is not int:
   self.terminal=True;return False
  self.count=1;return True
 def ready(self):self.app_ready=True
 def no_bind_authority(self):return False

def verify_pins():
 return all(Path(k).is_file() and not Path(k).is_symlink() and hashlib.sha256(Path(k).read_bytes()).hexdigest()==v for k,v in PINS.items())
def pinned_codes():
 if not verify_pins():raise RuntimeError('dependency pin changed')
 code=compile(SOURCE.read_bytes(),str(SOURCE),'exec',dont_inherit=True,optimize=sys.flags.optimize)
 func=[x for x in code.co_consts if isinstance(x,types.CodeType) and x.co_name=='_has_ipv6']
 if len(func)!=1:raise RuntimeError('exact function code absent')
 return code,func[0]
def bind_observation(event,args,frame,codes):
 # Real adapter must be called directly by audit hook with sys._getframe(1).
 # No syscall issuing bind/connect/listen is ever performed here.
 if event!='socket.bind' or type(args) is not tuple or len(args)!=2:return None
 sock,addr=args
 if type(sock) is not socket.socket or type(addr) is not tuple or len(addr)!=2 or type(addr[0]) is not str or type(addr[1]) is not int:return None
 if frame is None or frame.f_back is None:return None
 parent=frame.f_back;module=sys.modules.get(MODULE);func=getattr(module,'_has_ipv6',None) if module else None
 try:unbound=sock.getsockname()==('::',0,0,0)
 except OSError:unbound=False
 return {'event':event,'address':addr,'family':int(sock.family),'type':int(sock.type),'proto':sock.proto,'socket_type_exact':True,'local_unbound':unbound,'frame_function':frame.f_code.co_name,'frame_file':frame.f_code.co_filename,'frame_line':frame.f_lineno,'caller_function':parent.f_code.co_name,'caller_file':parent.f_code.co_filename,'caller_line':parent.f_lineno,'module_identity_exact':bool(module and frame.f_globals is module.__dict__ and parent.f_globals is module.__dict__ and getattr(module,'__file__',None)==str(SOURCE) and getattr(getattr(module,'__spec__',None),'origin',None)==str(SOURCE)),'function_code_exact':bool(func and func.__code__ is frame.f_code and frame.f_code==codes[1]),'caller_code_exact':parent.f_code==codes[0],'host_local_exact':type(frame.f_locals.get('host')) is str and frame.f_locals.get('host')=='::1','socket_local_exact':frame.f_locals.get('sock') is sock,'source_pins_exact':verify_pins()}
