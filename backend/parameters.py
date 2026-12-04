"""Convert only the SOURCE to cubic parameters; never vectorize the optimization target."""
import math,numpy as np
from svgpathtools import parse_path,Line,QuadraticBezier,CubicBezier,Arc
from .prepare import parse_svg,polygons

def source_parameters(svg):
 regions,markup,count=parse_svg(svg,raw=True);shapes=[]
 for i,r in enumerate(regions):
  contours=[]
  if 'curve' in r:
   matrix=np.array(r['matrix'])
   def point(z):return (matrix@np.array([z.real,z.imag,1.]))[:2].tolist()
   for path in parse_path(r['curve']).continuous_subpaths():
    if not path:continue
    if abs(path.end-path.start)>1e-7:path.append(Line(path.end,path.start))
    coords=point(path.start)
    for segment in path:
     curves=list(segment.as_cubic_curves(curves=max(1,math.ceil(abs(segment.delta)/90)))) if isinstance(segment,Arc) else [segment]
     for seg in curves:
      if isinstance(seg,Line):c1=seg.start+(seg.end-seg.start)/3;c2=seg.start+2*(seg.end-seg.start)/3
      elif isinstance(seg,QuadraticBezier):c1=seg.start+2*(seg.control-seg.start)/3;c2=seg.end+2*(seg.control-seg.end)/3
      else:c1=seg.control1;c2=seg.control2
      coords+=point(c1)+point(c2)+point(seg.end)
    coords[-2:]=coords[:2];contours.append(coords)
  else:
   for poly in polygons(r['geom'].simplify(.4,preserve_topology=True)):
    for ring in [poly.exterior,*poly.interiors]:
     a=np.array(ring.coords);coords=a[0].tolist()
     for p,q in zip(a,a[1:]):coords+=(p+(q-p)/3).tolist()+(p+2*(q-p)/3).tolist()+q.tolist()
     contours.append(coords)
  if contours:shapes.append({'id':f'source-{i}','contours':contours,'color':r['color'],'alpha':r['alpha'],'fillRule':r.get('rule','evenodd')})
 if sum(len(p) for s in shapes for p in s['contours'])>24000:raise ValueError('Too many control points. Simplify the source SVG first.')
 return {'shapes':shapes,'sourceMarkup':markup,'sourceShapes':count}
