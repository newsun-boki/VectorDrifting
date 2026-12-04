import unittest
from backend.simplify import cleanup
def rectangle(x0,y0,x1,y1,color=(40,80,120),alpha=1):
 points=[[x0,y0],[x1,y0],[x1,y1],[x0,y1],[x0,y0]];p=points[0][:]
 for a,b in zip(points,points[1:]):p.extend([*a,*b,*b])
 return {'id':'rect','contours':[p],'color':list(color),'alpha':alpha,'fillRule':'nonzero'}
class CleanupTest(unittest.TestCase):
 def test_adjacent_equal_paint_regions_union(self):
  d=cleanup([rectangle(0,0,10,10),rectangle(10,0,20,10)])
  self.assertTrue(any(c['paths']==1 and c['anchors']==4 for c in d['candidates']))
 def test_overlapping_transparency_is_not_unioned(self):
  d=cleanup([rectangle(0,0,10,10,alpha=.5),rectangle(5,0,15,10,alpha=.5)])
  self.assertTrue(all(c['paths']==2 for c in d['candidates']))
 def test_intervening_occluder_prevents_layer_reordering(self):
  d=cleanup([rectangle(0,0,10,10),rectangle(4,0,16,10,(200,0,0)),rectangle(10,0,20,10)])
  self.assertTrue(all(c['paths']==3 for c in d['candidates']))
 def test_hole_survives(self):
  outer=rectangle(0,0,20,20);outer['fillRule']='evenodd';outer['contours']+=rectangle(5,5,15,15)['contours']
  d=cleanup([outer,rectangle(20,0,25,20)])
  self.assertTrue(any(c['paths']==1 and len(c['shapes'][0]['contours'])==2 for c in d['candidates']))
 def test_nonfinite_rejected(self):
  a=rectangle(0,0,10,10);a['contours'][0][0]=float('nan')
  with self.assertRaises(ValueError):cleanup([a])
