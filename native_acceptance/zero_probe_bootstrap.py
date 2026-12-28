"""Offline reviewed r204 exact import probe adapter; never allows a bind."""
import hashlib, importlib, os, sys
from pathlib import Path
PROBE_PIN='0000000000000000000000000000000000000000000000000000000000000000'
class Bootstrap:
 def __init__(self):
  f=Path(__file__).resolve().with_name('denied_ipv6_probe.py')
  assert f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==PROBE_PIN
  import denied_ipv6_probe as probe
  assert Path(probe.__file__).resolve()==f and probe.MODULE not in sys.modules
  self.probe=probe;self.codes=probe.pinned_codes();self.gate=probe.ProbeGate();self.retained=[];self.receipt=None
 def deny_exact(self,event,args,frame):
  # Called directly by host audit with sys._getframe(1); unknown still denied/sticky by host.
  proof=self.probe.bind_observation(event,args,frame,self.codes)
  if self.gate.observe(proof):
   sock=args[0];fd=sock.fileno();assert type(fd) is int and fd>=0 and not self.retained
   identity={'pid':os.getpid(),'object_id':id(sock),'fd_before':fd};self.retained.append((sock,identity));raise self.probe.DeniedIPv6Probe('exact import capability probe denied before bind')
  return False
 def prebootstrap(self,denials):
  p=self.probe;assert p.MODULE not in sys.modules and not denials
  try:mod=importlib.import_module(p.MODULE)
  finally:self.gate.ready()
  assert self.gate.app_ready and self.gate.count==1 and not self.gate.terminal and not denials and len(self.retained)==1
  sock,ident=self.retained[0];assert sock.fileno()==-1
  assert mod is sys.modules.get(p.MODULE) and mod.__file__==str(p.SOURCE) and mod.__spec__.origin==str(p.SOURCE) and mod._has_ipv6.__code__==self.codes[1] and mod.HAS_IPV6 is False and p.verify_pins()
  self.receipt={'schema':'r205-exact-denied-bootstrap-v1','socket_identity':ident,'fd_after':sock.fileno(),'socket_closed':True,'expected_denied_probe_count':self.gate.count,'gate_permanently_closed':self.gate.app_ready,'source_sha256':p.PINS[str(p.SOURCE)],'module':p.MODULE,'has_ipv6':mod.HAS_IPV6,'actual_bind_authority':False}
  return self.receipt
 def terminal(self,denials):
  assert self.receipt is not None and self.gate.app_ready and self.gate.count==1 and not self.gate.terminal and self.retained[0][0].fileno()==-1 and not denials
  return self.receipt
