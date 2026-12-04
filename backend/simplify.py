"""Geometry-only cleanup proposals. The browser validates rendered appearance."""
import math
import numpy as np
from shapely import set_precision
from shapely.ops import unary_union
from .prepare import filled_geometry
from .vector_geometry import polygons

def anchors(shapes):
 return sum((len(p)-2)//6 for s in shapes for p in s['contours'])

def validate(shapes):
 if not isinstance(shapes,list) or not 0<len(shapes)<=300:raise ValueError('Invalid cleanup shapes.')
 total=0
 for s in shapes:
  if not isinstance(s,dict) or s.get('fillRule') not in ['evenodd','nonzero']:raise ValueError('Invalid fill rule.')
  if len(s.get('color',[]))!=3 or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=255 for v in s['color']):raise ValueError('Invalid color.')
  if not isinstance(s.get('alpha'),(int,float)) or not 0<=s['alpha']<=1:raise ValueError('Invalid opacity.')
  if not isinstance(s.get('contours'),list) or not s['contours']:raise ValueError('Invalid contours.')
  for p in s['contours']:
   if not isinstance(p,list) or len(p)<8 or (len(p)-2)%6 or not all(isinstance(v,(int,float)) and math.isfinite(v) and -128<=v<=640 for v in p):raise ValueError('Invalid cubic coordinates.')
   total+=len(p)
 if total>180000:raise ValueError('Too many cleanup coordinates.')

def flatten(p):
 out=[p[:2]]
 def recurse(a,b,c,d,depth=0):
  if len(out)>8000:raise ValueError('Cleanup contour is too complex; original result retained.')
  a,b,c,d=map(np.asarray,[a,b,c,d]);v=d-a;norm=np.linalg.norm(v)
  cross=lambda q:abs(v[0]*q[1]-v[1]*q[0])
  dist=max(cross(b-a),cross(c-a))/norm if norm>1e-9 else max(np.linalg.norm(b-a),np.linalg.norm(c-a))
  if dist<=.18 or depth>=10:out.append(d.tolist());return
  ab=(a+b)/2;bc=(b+c)/2;cd=(c+d)/2;abc=(ab+bc)/2;bcd=(bc+cd)/2;mid=(abc+bcd)/2
  recurse(a,ab,abc,mid,depth+1);recurse(mid,bcd,cd,d,depth+1)
 for i in range(2,len(p),6):recurse(out[-1],p[i:i+2],p[i+2:i+4],p[i+4:i+6])
 return np.array(out)

def signature(g):return (len(polygons(g)),sum(len(p.interiors) for p in polygons(g)))

def as_shape(g,paint,id):
 contours=[]
 for poly in polygons(g):
  for ring in [poly.exterior,*poly.interiors]:
   pts=list(ring.coords);p=list(pts[0])
   for a,b in zip(pts,pts[1:]):p.extend([*a,*b,*b])
   contours.append([round(float(v),4) for v in p])
 return {**paint,'id':id,'contours':contours,'fillRule':'evenodd','polygonal':True}

def cleanup(shapes):
 validate(shapes)
 geoms=[filled_geometry([flatten(p) for p in s['contours']],s['fillRule']) for s in shapes]
 proposals=[]
 for tolerance,color_limit,grid in [(.25,0,0),(.5,8,0),(.65,12,.2)]:
  items=[]
  for i,(s,g) in enumerate(zip(shapes,geoms)):
   if s['alpha']==0:continue
   h=g.simplify(tolerance,preserve_topology=True)
   if grid:
    snapped=set_precision(h,grid)
    if signature(snapped)==signature(h):h=snapped
   if h.is_empty:continue
   proposal=as_shape(h,s,f'clean-{i}')
   # Keep already compact cubic paths rather than flattening them into more nodes.
   chosen=proposal if anchors([proposal])<anchors([s]) else s
   items.append({'shape':chosen,'geom':h if chosen is proposal else g})
  merged=0
  for i in range(len(items)):
   if items[i] is None:continue
   for j in range(i+1,len(items)):
    if items[j] is None:continue
    a,b=items[i],items[j];sa,sb=a['shape'],b['shape']
    if abs(sa['alpha']-sb['alpha'])>1e-8:continue
    if sum((x-y)**2 for x,y in zip(sa['color'],sb['color']))>color_limit**2:continue
    # Overlapping translucent fills cannot be unioned without changing compositing.
    if sa['alpha']<1-1e-8 and a['geom'].intersection(b['geom']).area>1e-8:continue
    # Moving the later shape backwards is safe only across disjoint intervening paint.
    if any(k is not None and not k['geom'].disjoint(b['geom']) for k in items[i+1:j]):continue
    union=unary_union([a['geom'],b['geom']]).simplify(tolerance,preserve_topology=True);area=a['geom'].area+b['geom'].area
    paint={**sa,'color':[(x*a['geom'].area+y*b['geom'].area)/max(area,1e-9) for x,y in zip(sa['color'],sb['color'])]}
    merged_shape=as_shape(union,paint,f'clean-merge-{i}')
    if anchors([merged_shape])>anchors([sa,sb])*1.1:continue
    items[i]={'shape':merged_shape,'geom':union};items[j]=None;merged+=1
  result=[x['shape'] for x in items if x]
  if not result:continue
  if len(result)>=len(shapes) and anchors(result)>=anchors(shapes):continue
  proposals.append({'shapes':result,'tolerance':tolerance,'colorDistance':color_limit,'snapGrid':grid,'merged':merged,'paths':len(result),'anchors':anchors(result)})
 return {'before':{'paths':len(shapes),'anchors':anchors(shapes)},'candidates':proposals}
