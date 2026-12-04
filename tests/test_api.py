import sys,unittest,base64,io
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from api.prepare import compute
from backend.prepare import parse_svg
class API(unittest.TestCase):
 def payload(self,source='tree',target='autumn'):
  img=Image.open(ROOT/f'public/assets/targets/{target}.png').convert('RGBA');img.thumbnail((480,480));bg=Image.new('RGBA',(512,512),'white');bg.alpha_composite(img,((512-img.width)//2,(512-img.height)//2));b=io.BytesIO();bg.save(b,format='PNG')
  return {'svg':(ROOT/f'public/assets/sources/{source}.svg').read_text(),'target':'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode(),'detail':48,'colors':6}
 def test_independent_inputs_compute_new_scene(self):
  a=compute(self.payload('flower','autumn'));b=compute(self.payload('flower','star'));self.assertNotEqual(a['id'],b['id']);self.assertNotEqual(a['scene']['leaves'][0]['targetCenter'],b['scene']['leaves'][0]['targetCenter']);self.assertEqual(a['scene']['metadata']['sourceShapes'],b['scene']['metadata']['sourceShapes'])
 def test_optimization_only_needs_source(self):
  p=self.payload();d=compute({'svg':p['svg'],'mode':'optimize'});self.assertEqual(len(d['shapes']),5);self.assertNotIn('leaves',d);self.assertNotIn('target',d)
  for s in d['shapes']:
   for p in s['contours']:self.assertEqual((len(p)-2)%6,0);self.assertEqual(p[:2],p[-2:])
 def test_hole_and_unsafe_source(self):
  p=self.payload('ring','star');d=compute({'svg':p['svg'],'mode':'optimize'});self.assertEqual(len(d['shapes']),1);self.assertEqual(len(d['shapes'][0]['contours']),2)
  for content in ['<script/>','<image href="https://example.com/test.png"/>','<use href="#test"/>']:
   with self.assertRaises(ValueError):parse_svg('<svg xmlns="http://www.w3.org/2000/svg">'+content+'</svg>')
 def test_rerun_has_no_result_cache(self):
  p=self.payload('ring','star');a=compute(p);b=compute(p);self.assertNotEqual(a['id'],b['id'])
 def test_concentric_gradient_centroids_can_be_matched(self):
  p=self.payload('ring','star');p['svg']='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><radialGradient id="g"><stop stop-color="red"/><stop offset="1" stop-color="blue"/></radialGradient></defs><circle cx="50" cy="50" r="40" fill="url(#g)"/></svg>'
  d=compute(p);leaves=d['scene']['leaves']
  self.assertEqual(len(leaves),48);self.assertEqual(len({leaf['node'] for leaf in leaves}),48)
if __name__=='__main__':unittest.main()
