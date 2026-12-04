"""On-demand SVG + image analysis. No sample-specific geometry or prerecorded frames."""
from pathlib import Path
import argparse,base64,io,json,math,re,time,xml.etree.ElementTree as ET
import numpy as np
from PIL import Image,ImageColor
import cv2
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Polygon,LineString,box
from shapely.ops import unary_union,polygonize
from shapely.affinity import affine_transform
from svgpathtools import parse_path
from svgpathtools.parser import parse_transform
from .vector_geometry import clean,polygons,multi,contour,align,roundarr,outline
from .svg_input import validated_root,declarations,reference,STYLE
from .svg_paint import gradient_bands,transformed
NS='http://www.w3.org/2000/svg'
ET.register_namespace('',NS)
SHAPES={'path','rect','circle','ellipse','polygon','polyline','line'}
def color(value):
 if value=='none':return None
 if re.search(r'url\(|var\(|currentcolor',value,re.I):raise ValueError('请先把渐变、引用颜色或 currentColor 展开为纯色。')
 try:return ImageColor.getcolor(value,'RGBA')
 except ValueError:raise ValueError('无法读取颜色：'+value[:70])
def number(value):
 value=str(value).strip()
 if value.endswith('%'):raise ValueError('暂不支持百分比坐标，请导出为绝对坐标 SVG。')
 if value.endswith('px'):value=value[:-2]
 v=float(value)
 if not math.isfinite(v) or abs(v)>1e7:raise ValueError('SVG 坐标超出支持范围。')
 return v
def opacity(v):return min(1,max(0,float(str(v).strip('%'))/(100 if str(v).endswith('%') else 1)))
def shape_path(el):
 tag=el.tag.split('}')[-1];a=el.attrib;n=lambda k,default=0:number(a.get(k,default))
 if tag=='path':return parse_path(a.get('d',''))
 if tag in {'polygon','polyline'}:
  pts=[float(x) for x in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?',a.get('points',''))]
  if len(pts)<4 or len(pts)%2:raise ValueError('多边形点坐标不完整。')
  return parse_path('M'+' L'.join(f'{pts[i]} {pts[i+1]}' for i in range(0,len(pts),2))+('Z' if tag=='polygon' else ''))
 if tag=='line':return parse_path(f'M{n("x1")} {n("y1")}L{n("x2")} {n("y2")}')
 if tag in {'ellipse','circle'}:
  x,y=n('cx'),n('cy');rx=n('r') if tag=='circle' else n('rx');ry=rx if tag=='circle' else n('ry')
  if rx<=0 or ry<=0:return parse_path('')
  return parse_path(f'M{x-rx} {y}A{rx} {ry} 0 1 0 {x+rx} {y}A{rx} {ry} 0 1 0 {x-rx} {y}Z')
 x,y,w,h=n('x'),n('y'),n('width'),n('height')
 if w<=0 or h<=0:return parse_path('')
 rx=min(w/2,max(0,n('rx',a.get('ry',0))));ry=min(h/2,max(0,n('ry',a.get('rx',0))))
 if not rx or not ry:return parse_path(f'M{x} {y}h{w}v{h}h{-w}Z')
 return parse_path(f'M{x+rx} {y}H{x+w-rx}A{rx} {ry} 0 0 1 {x+w} {y+ry}V{y+h-ry}A{rx} {ry} 0 0 1 {x+w-rx} {y+h}H{x+rx}A{rx} {ry} 0 0 1 {x} {y+h-ry}V{y+ry}A{rx} {ry} 0 0 1 {x+rx} {y}Z')
def filled_geometry(rings,rule):
 # Polygonize the boundary arrangement, then apply SVG's evenodd/nonzero fill semantics.
 boundaries=[LineString(np.vstack([r,r[0]])) for r in rings if len(r)>2]
 if not boundaries:return Polygon()
 faces=list(polygonize(unary_union(boundaries)));kept=[]
 for face in faces:
  p=face.representative_point();x,y=p.x,p.y;wn=0;cross=0
  for r in rings:
   for a,b in zip(r,np.roll(r,-1,axis=0)):
    if (a[1]>y)!=(b[1]>y):
     ix=a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
     if ix>x:cross+=1;wn+=1 if b[1]>a[1] else -1
  if (cross%2 if rule=='evenodd' else wn!=0):kept.append(face)
 return clean(unary_union(kept))
def parse_svg(text, raw=False):
 if len(text)>2_000_000:raise ValueError('SVG 超过 2 MB，请先简化路径。')
 root=validated_root(text)
 vb=[number(x) for x in re.split(r'[\s,]+',root.get('viewBox',f'0 0 {root.get("width",512)} {root.get("height",512)}').strip())]
 if len(vb)!=4 or vb[2]<=0 or vb[3]<=0:raise ValueError('SVG viewBox 无效。')
 scale=480/max(vb[2:]);M=np.array([[scale,0,(512-vb[2]*scale)/2-vb[0]*scale],[0,scale,(512-vb[3]*scale)/2-vb[1]*scale],[0,0,1.]])
 regions=[];shape_count=0;total_samples=0
 definitions={el.get('id'):el for el in root.iter() if el.get('id')}
 def sampled(path,mat):
  nonlocal total_samples
  rings=[];local=[];sv=np.linalg.norm(mat[:2,:2],ord=2)
  if len(path)>8000:raise ValueError('单条路径过于复杂，请先简化。')
  for sub in path.continuous_subpaths():
   pts=[]
   for seg in sub:
    steps=max(1,min(1600,math.ceil(seg.length(error=1e-3)*sv/1.2)))
    total_samples+=steps
    if total_samples>45000:raise ValueError('SVG 轮廓点过多，请先简化到 45000 个采样点以内。')
    pts.extend([[z.real,z.imag] for z in [seg.point(t) for t in np.linspace(0,1,steps,endpoint=False)]])
   if len(sub):pts.append([sub.end.real,sub.end.imag])
   if len(pts)<2:continue
   arr=np.array(pts);local.append((arr,sub.isclosed()));rings.append((np.c_[arr,np.ones(len(arr))]@mat.T)[:,:2])
  return rings,local
 def clipping(value,mat,bounds=None):
  clip=definitions.get(reference(value))
  if clip is None or clip.tag.split('}')[-1]!='clipPath':raise ValueError('找不到 SVG 裁剪路径。')
  units=clip.get('clipPathUnits','userSpaceOnUse')
  if units=='objectBoundingBox':
   if bounds is None:raise ValueError('分组的 objectBoundingBox 裁剪请先展开为路径。')
   x0,y0,x1,y1=bounds;mat=mat@np.array([[x1-x0,0,x0],[0,y1-y0,y0],[0,0,1.]])
  elif units!='userSpaceOnUse':raise ValueError('无效的 clipPathUnits。')
  def clip_visit(el,parent,rule='nonzero'):
   tag=el.tag.split('}')[-1];st={**el.attrib,**declarations(el)}
   if st.get('display')=='none' or st.get('visibility')=='hidden':return Polygon()
   if st.get('clip-path','none')!='none':raise ValueError('嵌套裁剪请先展开为路径。')
   m=parent@parse_transform(el.get('transform',''),strict=True);rule=st.get('clip-rule',rule)
   if tag in {'clipPath','g'}:return clean(unary_union([clip_visit(c,m,rule) for c in el]))
   if tag not in SHAPES:raise ValueError('裁剪仅支持路径和基本形状。')
   return filled_geometry(sampled(shape_path(el),m)[0],rule)
  return clip_visit(clip,mat)
 def visit(el,parent,style,alpha,clip,depth=0):
  nonlocal shape_count,total_samples
  if depth>30:raise ValueError('SVG 分组层级过深。')
  tag=el.tag.split('}')[-1]
  if tag in {'title','desc','metadata','defs','clipPath','linearGradient','radialGradient','stop'}:return
  if tag not in SHAPES|{'g','svg'} or (tag=='svg' and depth):raise ValueError('暂不支持 '+tag+'；请先将文字、引用、裁切、滤镜等展开为路径。')
  own=declarations(el)
  st={**style,**{k:v for k,v in el.attrib.items() if k in STYLE and k not in {'opacity','clip-path'}},**{k:v for k,v in own.items() if k not in {'opacity','clip-path'}}};a=alpha*opacity(own.get('opacity',el.get('opacity',1)))
  if st.get('display')=='none' or st.get('visibility')=='hidden':return
  mat=parent@parse_transform(el.get('transform',''),strict=True)
  clip_value=own.get('clip-path',el.get('clip-path','none'))
  if tag in {'g','svg'}:
   if clip_value!='none':clip=clip.intersection(clipping(clip_value,mat))
   for child in el:visit(child,mat,st,a,clip,depth+1)
   return
  shape_count+=1
  if shape_count>200:raise ValueError('当前实时模式最多读取 200 个形状，请先简化 SVG。')
  path=shape_path(el)
  if not path:return
  bx0,bx1,by0,by1=path.bbox();bounds=(bx0,by0,bx1,by1)
  if clip_value!='none':clip=clip.intersection(clipping(clip_value,mat,bounds))
  rings,local=sampled(path,mat)
  def paint_region(geom,value,paint_alpha,curve=False):
   original=geom;geom=clean(geom.intersection(clip))
   if geom.area<=.1:return
   if value.lower()=='currentcolor':value=st.get('color','#000000')
   if re.match(r'url\(',value,re.I):
    gradient=definitions.get(reference(value))
    if gradient is None or gradient.tag.split('}')[-1] not in {'linearGradient','radialGradient'}:raise ValueError('找不到 SVG 渐变定义。')
    paints=gradient_bands(geom,gradient,mat,bounds,vb)
    # Adjacent opaque bands can expose antialias seams. Keep an opaque underpaint
    # with the original silhouette; never do this for translucent gradient layers.
    if paints and paint_alpha>=1 and all(float(rgba[3])>=255 for _,rgba in paints):
     base={'geom':geom,'color':[float(v) for v in paints[-1][1][:3]],'alpha':1.,'sourceId':shape_count-1,'gradientBase':True}
     if curve and clip.covers(original):base.update(curve=path.d(),matrix=mat.tolist(),rule=st.get('fill-rule','nonzero'))
     regions.append(base)
    curve=False
   else:
    rgba=color(value);paints=[] if rgba is None else [(geom,rgba)]
   for part,rgba in paints:
    op=paint_alpha*float(rgba[3])/255;part=clean(part)
    if part.area<=.1 or op<=.001:continue
    region={'geom':part,'color':[float(v) for v in rgba[:3]],'alpha':op,'sourceId':shape_count-1,'gradient':bool(re.match(r'url\(',value,re.I))}
    if curve and clip.covers(original):region.update(curve=path.d(),matrix=mat.tolist(),rule=st.get('fill-rule','nonzero'))
    regions.append(region)
  fill=st.get('fill','#000000');stroke=st.get('stroke','none')
  if fill!='none' and tag!='line':paint_region(filled_geometry(rings,st.get('fill-rule','nonzero')),fill,a*opacity(st.get('fill-opacity',1)),True)
  if stroke!='none' and number(st.get('stroke-width',1))>0:
   if st.get('stroke-linejoin','miter') not in {'round','miter','bevel'}:raise ValueError('不支持此描边连接方式。')
   cap={'round':1,'butt':2,'square':3}.get(st.get('stroke-linecap','butt'),2);join={'round':1,'miter':2,'bevel':3}[st.get('stroke-linejoin','miter')]
   geoms=[]
   for pts,closed in local:
    if closed:pts=np.vstack([pts,pts[0]])
    geom=LineString(pts).buffer(number(st.get('stroke-width',1))/2,cap_style=cap,join_style=join,mitre_limit=number(st.get('stroke-miterlimit',4)))
    geoms.append(affine_transform(geom,[mat[0,0],mat[0,1],mat[1,0],mat[1,1],mat[0,2],mat[1,2]]))
   paint_region(clean(unary_union(geoms)),stroke,a*opacity(st.get('stroke-opacity',1)))
 # Preserve exact supported SVG paths/attributes in the initial view; strip metadata and inert styles.
 safe=root
 visit(safe,M,{'fill':'#000000','stroke':'none'},1,box(0,0,512,512))
 if not regions:raise ValueError('SVG 没有可见的填充或描边。')
 # Discard only geometry hidden under fully opaque later paths; source appearance remains layered.
 covered=Polygon();visible=[]
 for r in regions[::-1]:
  geom=clean((r['geom'] if r.get('gradientBase') else r['geom'].difference(covered)).intersection(box(0,0,512,512)))
  for p in polygons(geom):
   if p.area>.8:visible.append({**r,'geom':p})
  if r['alpha']>.999:covered=clean(unary_union([covered,r['geom']]))
 visible.reverse()
 if not visible:raise ValueError('SVG 画布内没有可见图形，请检查 viewBox、透明度和位置。')
 if len(visible)>300:raise ValueError('可见轮廓超过 300 个，请先简化 SVG。')
 safe.set('x','16');safe.set('y','16');safe.set('width','480');safe.set('height','480');safe.set('viewBox',' '.join(map(str,vb)));safe.set('preserveAspectRatio','xMidYMid meet')
 outer=ET.Element('{'+NS+'}svg',{'viewBox':'0 0 512 512','width':'512','height':'512'});outer.append(safe)
 return regions if raw else visible,ET.tostring(outer,encoding='unicode'),shape_count

def split_geometry(g,seed=0):
 # Try balanced half-plane cuts. Keep disconnected children as independent contour nodes.
 x0,y0,x1,y1=g.bounds;cx,cy=g.centroid.coords[0];base=0 if x1-x0>=y1-y0 else math.pi/2
 best=None
 for shift in [.19,-.17,0,.6]:
  angle=base+shift+math.sin(seed*2.73)*.08;n=np.array([math.cos(angle),math.sin(angle)]);t=np.array([-n[1],n[0]]);mid=np.array([cx,cy]);L=2200
  half=Polygon([mid+t*L,mid-t*L,mid-t*L+n*L,mid+t*L+n*L]);a=clean(g.intersection(half));b=clean(g.difference(half));ps=polygons(a)+polygons(b)
  if len(ps)<2 or min(p.area for p in ps)<.8:continue
  score=min(a.area,b.area)/g.area-.04*(len(ps)-2)
  if best is None or score>best[0]:best=(score,ps)
 if best is None:return []
 return best[1]

def analyze_target(url,budget,background,palette_size):
 if not url.startswith('data:image/png;base64,'):raise ValueError('目标图片必须经浏览器转换为 PNG。')
 im=Image.open(io.BytesIO(base64.b64decode(url.split(',',1)[1],validate=True)))
 if im.size!=(512,512):raise ValueError('目标图片应为 512×512。')
 rgba=np.array(im.convert('RGBA').resize((256,256),Image.Resampling.LANCZOS));rgb=rgba[:,:,:3];alpha=rgba[:,:,3]/255.;fg=alpha>.08
 mode='保留透明背景' if alpha.min()<.9 else '整图'
 if background=='auto' and alpha.min()>.9:
  border=np.vstack([rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]]).astype(float);bg=np.median(border,axis=0)
  near=np.linalg.norm(rgb.astype(float)-bg,axis=2)<24
  count,lab=cv2.connectedComponents(near.astype(np.uint8),8);ids=np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]]);ids=ids[ids!=0];fg&=~np.isin(lab,ids);mode='移除与边缘相连的近似背景色'
 if fg.sum()<20:raise ValueError('没有检测到目标前景；请切换“保留整张图片”，或换一张有明显图案的图片。')
 labrgb=cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB).astype(np.float32);samples=labrgb[fg];K=min(palette_size,len(np.unique(samples[::max(1,len(samples)//12000)],axis=0)));K=max(1,K)
 cv2.setNumThreads(1);cv2.setRNGSeed(18);sample=samples[::max(1,len(samples)//18000)]
 _,_,centers=cv2.kmeans(sample,K,None,(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_MAX_ITER,35,.3),2,cv2.KMEANS_PP_CENTERS)
 nearest=np.argmin(((labrgb[:,:,None,:]-centers)**2).sum(-1),axis=2).astype(np.uint8)+1;nearest[~fg]=0
 nearest=cv2.medianBlur(nearest,3);nearest[~fg]=0
 palette=[]
 for k in range(1,K+1):
  px=rgb[nearest==k];palette.append(np.median(px,axis=0).tolist() if len(px) else [128,128,128])
 regions=[]
 for k in range(1,K+1):
  mask=nearest==k;geom=outline(mask)
  for p in polygons(geom):
   if p.area<2:continue
   poly=affine_transform(p.buffer(.55,join_style=2),[2,0,0,2,0,0]);regions.append({'geom':poly,'color':palette[k-1],'alpha':float(np.median(alpha[mask])),'group':len(regions)})
 regions.sort(key=lambda r:r['geom'].area,reverse=True)
 if not regions:raise ValueError('目标区域过小或过于零碎，请调整背景选项或增加细节。')
 total=sum(r['geom'].area for r in regions);dropped=0
 if len(regions)>budget:
  dropped=len(regions)-budget;regions=regions[:budget]
 kept=sum(r['geom'].area for r in regions)/max(1,total)
 _,indices=distance_transform_edt(~fg,return_indices=True)
 field={'size':64,'x':(indices[1,2::4,2::4]*2).ravel().tolist(),'y':(indices[0,2::4,2::4]*2).ravel().tolist()}
 return regions,field,{'backgroundMode':mode,'palette':K,'discardedSmallRegions':dropped,'retainedArea':round(kept,4)}

def prepare(payload,progress=lambda *a:None):
 start=time.perf_counter();progress('读取 SVG 的真实路径',.1)
 source,markup,count=parse_svg(payload['svg']);budget=int(payload.get('detail',96))
 if budget not in {48,96,160}:raise ValueError('不支持的细节预算。')
 budget=max(budget,len(source));palette=int(payload.get('colors',10))
 if palette not in {6,10,16}:raise ValueError('不支持的颜色数量。')
 progress('从目标图片提取颜色与轮廓',.3)
 targets,field,target_info=analyze_target(payload['target'],budget,payload.get('background','auto'),palette)
 nodes=[];roots=[]
 def add(r,depth=0):
  i=len(nodes);center=list(r['geom'].centroid.coords[0]);nodes.append({'id':i,'depth':depth,'center':center,'area':r['geom'].area,'color':r['color'],'alpha':r['alpha'],'region':multi(r['geom']),'geom':r['geom']});return i
 for r in source:roots.append(add(r))
 active=roots.copy();blocked=set()
 while len(active)<budget:
  candidates=[i for i in active if i not in blocked]
  if not candidates:break
  i=max(candidates,key=lambda i:nodes[i]['area']);parts=split_geometry(nodes[i]['geom'],i)
  if not parts or len(active)+len(parts)-1>320:blocked.add(i);continue
  n=nodes[i];children=[add({'geom':p,'color':n['color'],'alpha':n['alpha']},n['depth']+1) for p in parts];n['children']=children;active.remove(i);active.extend(children)
 N=len(active)
 if len(targets)>N:targets=targets[:N]
 # Target regions are split to equal count on this request, never from cached correspondences.
 blocked=set()
 while len(targets)<N:
  ids=[i for i in range(len(targets)) if i not in blocked]
  if not ids:raise ValueError('目标轮廓太小，无法分配足够区域。请降低细节。')
  i=max(ids,key=lambda i:targets[i]['geom'].area);r=targets[i];parts=split_geometry(r['geom'],i+91)
  if not parts or len(targets)+len(parts)-1>N:blocked.add(i);continue
  targets[i]={**r,'geom':parts[0]};targets.extend([{**r,'geom':p} for p in parts[1:]])
 progress('现场建立近邻候选与一对一匹配',.6)
 sc=np.array([nodes[i]['center'] for i in active]);tc=np.array([r['geom'].centroid.coords[0] for r in targets]);sn=(sc-sc.min(0))/np.maximum(1,np.ptp(sc,axis=0));tn=(tc-tc.min(0))/np.maximum(1,np.ptp(tc,axis=0))
 color_s=np.array([nodes[i]['color'] for i in active])/255;color_t=np.array([r['color'] for r in targets])/255;tree=cKDTree(tn);ts=time.perf_counter()
 for k in [12,24,48,96,N]:
  k=min(k,N);dd,ii=tree.query(sn,k=k);dd=np.asarray(dd).reshape(N,k);ii=np.asarray(ii).reshape(N,k)
  cost=dd**2+.22*((color_s[:,None,:]-color_t[ii])**2).sum(-1)+1e-6
  # Repeated centroids (e.g. concentric gradient bands) can stall sparse LAPJV.
  # N is bounded to a few hundred: use the dense solver with the same KD candidates.
  mat=np.full((N,N),np.inf);mat[np.arange(N)[:,None],ii]=cost
  try:rows,cols=linear_sum_assignment(mat);break
  except ValueError:continue
 match_ms=(time.perf_counter()-ts)*1000;leaves=[]
 for row,col in zip(rows,cols):
  i=active[row];n=nodes[i];r=targets[col];a=contour(n['geom'],64);b=align(a,contour(r['geom'],64));c=np.array(n['center']);q=tc[col]
  # Hole contours have their own correspondence, unmatched holes collapse/expand locally.
  holes=[];sa=[Polygon(ring) for ring in n['geom'].interiors];tb=[Polygon(ring) for ring in r['geom'].interiors];sa.sort(key=lambda p:p.area,reverse=True);tb.sort(key=lambda p:p.area,reverse=True)
  for j in range(max(len(sa),len(tb))):
   aa=contour(sa[j],32) if j<len(sa) else np.tile(np.array(tb[j].centroid.coords[0])-q+c,(32,1))
   bb=contour(tb[j],32) if j<len(tb) else np.tile(np.array(sa[j].centroid.coords[0])-c+q,(32,1));holes.append({'a':roundarr(aa),'b':roundarr(align(aa-c,bb-q)+q)})
  n['leaf']=len(leaves);leaves.append({'id':len(leaves),'node':i,'center':roundarr(c),'targetCenter':roundarr(q),'a':roundarr(a),'b':roundarr(b),'holes':holes,'target':multi(r['geom']),'color':r['color'],'alpha':r['alpha'],'component':r['group'],'sourceColor':n['color'],'sourceAlpha':n['alpha'],'area':n['area']})
 progress('建立可实时切分的路径结构',.9)
 def finish(i):
  n=nodes[i]
  if 'leaf' in n:ids=[n['leaf']]
  else:ids=[j for child in n['children'] for j in finish(child)]
  n['ids']=ids;goals=np.array([leaves[j]['targetCenter'] for j in ids]);n['goal']=roundarr(np.average(goals,axis=0,weights=[leaves[j]['area'] for j in ids]));offsets=goals-np.array([leaves[j]['center'] for j in ids]);n['strain']=float(np.std(offsets,axis=0).sum()) if len(ids)>1 else 0
  n['center']=roundarr(n['center']);n['area']=round(n['area'],4);del n['geom'];return ids
 for i in roots:finish(i)
 out={'version':1,'sourceMarkup':markup,'roots':roots,'nodes':nodes,'leaves':leaves,'nearestField':field,'metadata':{'sourceShapes':count,'fragments':N,'targetGroups':len(set(r['group'] for r in targets)),'prepareMs':round((time.perf_counter()-start)*1000,2),'matchMs':round(match_ms,2),'candidateK':k,**target_info}}
 return out
