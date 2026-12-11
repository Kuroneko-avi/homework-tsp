import json,math,tempfile,unittest
from pathlib import Path
from tsp_pk.protocol import read_message,write_message,atomic_text
from tsp_pk.data import load_instances,float_length

class ProtocolTests(unittest.TestCase):
 def test_atomic_complete_versioned_tour(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'tour.msg';write_message(p,'TOUR',4,1,'jobA',[0,2,1,3])
   self.assertEqual(read_message(p,'TOUR',4,'jobA'),(1,[0,2,1,3]))
   self.assertIsNone(read_message(p,'TOUR',4,'jobB'))
   self.assertIsNone(read_message(p,'TOUR',4,'jobA',after=1))
   atomic_text(p,'TSPPK1 TOUR 4 2 4 jobA\n0 1 2 2\nEND\n')
   self.assertIsNone(read_message(p,'TOUR',4,'jobA'))
   atomic_text(p,'TSPPK1 TOUR 4 2 4 jobA\n0 1')
   self.assertIsNone(read_message(p,'TOUR',4,'jobA'))
 def test_edges_bounds(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'edges.msg';write_message(p,'EDGES',4,1,'x',[(0,2),(1,3)])
   self.assertEqual(read_message(p,'EDGES',4,'x'),(1,[(0,2),(1,3)]))
   write_message(p,'EDGES',4,2,'x',[(0,4)])
   self.assertIsNone(read_message(p,'EDGES',4,'x'))
class InputTests(unittest.TestCase):
 def test_reference_route_is_ignored(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'含空格 输入.txt';p.write_text('0 0 .1 0 .1 .1 output THIS IS NOT A ROUTE\n',encoding='utf-8')
   x=load_instances(p)[0];self.assertEqual(len(x['coordinates']),3)
   value=float_length(x['coordinates'],[0,1,2]);self.assertAlmostEqual(value,.2+math.sqrt(.02));self.assertNotEqual(value,0)
 def test_nonfinite_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.txt';p.write_text('nan 0 1 1')
   with self.assertRaises(ValueError):load_instances(p)
if __name__=='__main__':unittest.main()
