import unittest
from backend.prepare import parse_svg
from backend.parameters import source_parameters
from backend.svg_input import validated_root

def svg(body,attrs=''):
 return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" {attrs}>{body}</svg>'

class SVGImportTest(unittest.TestCase):
 def test_export_metadata_and_clip_rule_are_inert(self):
  text=svg('<path d="M10 10H90V90H10Z" fill="red" clip-rule="evenodd"/>','aria-hidden="true" role="img" class="iconify" data-name="icon"')
  regions,markup,count=parse_svg(text)
  self.assertEqual(count,1);self.assertEqual(len(regions),1)
  self.assertNotIn('aria-hidden',markup);self.assertNotIn('class=',markup)
 def test_legacy_doctype_removed_but_entities_rejected(self):
  text='<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'+svg('<circle cx="50" cy="50" r="30"/>')
  self.assertNotIn('DOCTYPE',parse_svg(text)[1])
  for decl in ['<!DOCTYPE svg [<!ENTITY x "test">]>','<!DOCTYPE svg [ ]>','<!ENTITY x SYSTEM "file:///etc/passwd">']:
   with self.assertRaises(ValueError):validated_root(decl+svg('<rect width="20" height="20"/>'))
 def test_group_clip_changes_geometry_and_keeps_original_preview(self):
  text=svg('<defs><clipPath id="c"><rect x="20" y="20" width="30" height="40"/></clipPath></defs><g clip-path="url(#c)"><rect width="100" height="100" fill="red"/></g>')
  regions,markup,_=parse_svg(text,raw=True)
  self.assertAlmostEqual(regions[0]['geom'].area,30*40*4.8**2)
  self.assertNotIn('curve',regions[0]);self.assertIn('clipPath',markup)
  shape=source_parameters(text)['shapes'][0]
  self.assertEqual(shape['fillRule'],'evenodd')
 def test_object_bounding_box_clip_and_evenodd_hole(self):
  text=svg('<defs><clipPath id="c" clipPathUnits="objectBoundingBox"><path clip-rule="evenodd" d="M0 0H1V1H0Z M.25 .25H.75V.75H.25Z"/></clipPath></defs><rect x="10" y="10" width="80" height="80" clip-path="url(#c)"/>')
  regions,_,_=parse_svg(text,raw=True)
  self.assertEqual(len(regions[0]['geom'].interiors),1)
  self.assertAlmostEqual(regions[0]['geom'].area,(80*4.8)**2*.75,places=5)
 def test_gradient_bands_preserve_outline_and_vary_paint(self):
  text=svg('<defs><linearGradient id="g"><stop stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient></defs><rect x="10" y="10" width="80" height="80" fill="url(#g)"/>')
  regions,markup,_=parse_svg(text,raw=True)
  self.assertGreater(len(regions),3)
  bands=[r for r in regions if not r.get('gradientBase')]
  self.assertAlmostEqual(sum(r['geom'].area for r in bands),(80*4.8)**2,places=5)
  self.assertGreater(bands[0]['color'][0],bands[-1]['color'][0])
  self.assertIn('linearGradient',markup)
 def test_radial_gradient_transform_and_stop_opacity(self):
  text=svg('<defs><radialGradient id="g" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(50 50) scale(40)"><stop stop-color="red"/><stop offset="1" stop-color="red" stop-opacity="0"/></radialGradient></defs><circle cx="50" cy="50" r="40" fill="url(#g)"/>')
  regions,_,_=parse_svg(text,raw=True)
  self.assertGreater(regions[0]['alpha'],regions[-1]['alpha'])
  self.assertTrue(all(r['geom'].bounds[0]>=63.9 for r in regions))
 def test_external_references_and_effects_stay_rejected(self):
  for body in ['<script/>','<image href="https://example.com/x.png"/>','<use href="#x"/>','<rect width="20" height="20" fill="url(https://example.com/x.svg#g)"/>','<defs><filter id="f"/></defs>','<rect width="20" height="20" onclick="alert(1)"/>']:
   with self.assertRaises(ValueError):parse_svg(svg(body))
 def test_current_color_resolved(self):
  regions,_,_=parse_svg(svg('<g color="#123456"><rect width="20" height="20" fill="currentColor"/></g>'))
  self.assertEqual(regions[0]['color'],[18,52,86])

if __name__=='__main__':unittest.main()
