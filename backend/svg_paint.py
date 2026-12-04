"""Approximate supported SVG gradients by clipped, editable vector bands."""
import math
import numpy as np
from PIL import ImageColor
from shapely.geometry import Point, box
from shapely.affinity import affine_transform
from svgpathtools.parser import parse_transform
from .svg_input import declarations

def transformed(geom,matrix):
    return affine_transform(geom,[matrix[0,0],matrix[0,1],matrix[1,0],matrix[1,1],matrix[0,2],matrix[1,2]])

def gradient_bands(geom,el,matrix,bounds,viewport):
    a={**el.attrib,**declarations(el)}
    if a.get('spreadMethod','pad')!='pad': raise ValueError('渐变暂支持 pad；请先展开 repeat / reflect 渐变。')
    units=a.get('gradientUnits','objectBoundingBox')
    if units not in {'objectBoundingBox','userSpaceOnUse'}: raise ValueError('无效的 gradientUnits。')
    x0,y0,x1,y1=bounds
    base=np.array([[x1-x0,0,x0],[0,y1-y0,y0],[0,0,1.]]) if units=='objectBoundingBox' else np.eye(3)
    m=matrix@base@parse_transform(a.get('gradientTransform',''),strict=True)
    def val(k,default,axis):
        v=a.get(k,default);pct=str(v).endswith('%');n=float(str(v).strip('%'))/(100 if pct else 1)
        if pct and units=='userSpaceOnUse':n*=viewport[2] if axis==0 else viewport[3] if axis==1 else math.hypot(viewport[2],viewport[3])/math.sqrt(2)
        if not math.isfinite(n): raise ValueError('渐变坐标无效。')
        return n
    stops=[]
    for child in el:
        if child.tag.split('}')[-1]!='stop':continue
        st={**child.attrib,**declarations(child)};v=st.get('offset','0');offset=float(v.strip('%'))/(100 if v.endswith('%') else 1)
        offset=max(stops[-1][0] if stops else 0,min(1,offset))
        rgba=list(ImageColor.getcolor(st.get('stop-color','#000'),'RGBA'))
        op=st.get('stop-opacity','1');rgba[3]*=min(1,max(0,float(op.strip('%'))/(100 if op.endswith('%') else 1)))
        stops.append((offset,np.array(rgba,float)))
    if not stops:return []
    def paint(t):
        if t<stops[0][0]:return stops[0][1]
        for (l,c),(r,d) in zip(stops,stops[1:]):
            if t<r:return c+(d-c)*(t-l)/max(r-l,1e-12)
        return stops[-1][1]
    radial=el.tag.split('}')[-1]=='radialGradient'
    if radial:
        cx,cy,r=val('cx','50%',0),val('cy','50%',1),val('r','50%',2)
        if abs(val('fx',a.get('cx','50%'),0)-cx)>1e-8 or abs(val('fy',a.get('cy','50%'),1)-cy)>1e-8 or val('fr','0',2)!=0:
            raise ValueError('暂支持同心径向渐变；请先展开偏心渐变。')
        if r<=0:return [(geom,paint(1))]
        m=m@np.array([[r,0,cx],[0,r,cy],[0,0,1.]])
    else:
        x,y=val('x1','0%',0),val('y1','0%',1);dx,dy=val('x2','100%',0)-x,val('y2','0%',1)-y
        if dx*dx+dy*dy<1e-16:return [(geom,paint(1))]
        m=m@np.array([[dx,-dy,x],[dy,dx,y],[0,0,1.]])
    try:g=transformed(geom,np.linalg.inv(m))
    except np.linalg.LinAlgError:return []
    if g.is_empty:return []
    gx,gy,ex,ey=g.bounds
    edges=sorted(set([*np.linspace(0,1,13),*(s[0] for s in stops)]))
    intervals=list(zip(edges,edges[1:]));out=[]
    if not radial:intervals=[(min(gx-1,0),0),*intervals]
    intervals.append((1,max(2,math.hypot(max(abs(gx),abs(ex)),max(abs(gy),abs(ey)))+1)))
    for lo,hi in intervals:
        if hi<=lo:continue
        if radial:
            outer=Point(0,0).buffer(hi,quad_segs=48)
            band=outer.difference(Point(0,0).buffer(lo,quad_segs=48)) if lo>0 else outer
        else:band=box(lo,gy-1,hi,ey+1)
        part=g.intersection(band)
        rgba=paint((lo+hi)/2)
        if not part.is_empty and rgba[3]>.25:out.append((transformed(part,m),rgba))
    return out
