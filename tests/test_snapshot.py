#!/usr/bin/env python3
# No model, network, application imports, or actual readiness calls.
from pathlib import Path
import ast, importlib.util, sys, unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pure_precold',ROOT/'scheduler/precold_policy.py')
policy=importlib.util.module_from_spec(spec);sys.modules[spec.name]=policy;spec.loader.exec_module(policy)
def row(load=.2,temp=40,util=0,wait=0):
 return dict(sample=dict(acpi=[45],gpu=[[temp,util]],load=[load,.1,.1],issues=[],memory={'MemAvailable':24*1024**3},metrics={'18082':[{'value':wait}]}),counter_before={'n':0},counter_after={'n':0},formal_before=True,formal_after=True,transport_calls=[{'method':'GET','port':18082,'path':'/metrics','status':200}],source_free=True,model_request=False,authorization=False)
def fake(rows):
 clock=[0];i=[0]
 def observe(b):
  r=rows[min(i[0],len(rows)-1)];i[0]+=1;return r
 def fake_readiness(x,b):
  # Test callback only; does not claim original hardware/topology verification.
  return (b if b is not None else {}, max(x['acpi'])<=50 and x['gpu'][0][0]<=44 and x['load'][0]<=.6 and x['gpu'][0][1]==0)
 return policy.Prewait(lambda:clock[0],lambda n:clock.__setitem__(0,clock[0]+n),observe,fake_readiness,0),clock,i
class Test(unittest.TestCase):
 def test_ast(self):
  for f in ROOT.rglob('*.py'):ast.parse(f.read_text(encoding='utf-8'),filename=str(f))
 def test_margin(self):
  p,c,i=fake([row(.5),row(.2)]);token=p.wait();self.assertGreaterEqual(c[0],35);self.assertEqual(token.sample_count,8)
  self.assertTrue(p.consume(token))
  with self.assertRaises(ValueError):p.consume(token)
 def test_insufficient_margin(self):
  p,c,i=fake([row(.55)])
  with self.assertRaises(ValueError):p.wait()
  self.assertIsNone(p.token);self.assertLess(c[0],180)
 def test_active_gpu(self):
  p,c,i=fake([row(util=1)])
  with self.assertRaises(ValueError):p.wait()
  self.assertEqual(i[0],1)
 def test_queue(self):
  p,c,i=fake([row(wait=1)])
  with self.assertRaises(ValueError):p.wait()
  self.assertEqual(i[0],1)
if __name__=='__main__':unittest.main()
