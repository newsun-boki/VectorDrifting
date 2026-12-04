"""Raster-derived constraints for live SVG fracture. No animation frames/trajectories.
Uses exact original SVG paths, planar clipping, EDT, sparse nearest assignment.
"""
from pathlib import Path
import json, time, math, xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
import cv2
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import min_weight_full_bipartite_matching
from shapely.geometry import Polygon, MultiPolygon, box, Point
from shapely.ops import unary_union
from shapely import make_valid
from svgpathtools import parse_path
ROOT=Path(__file__).resolve().parents[1]

rng=np.random.default_rng(14)
def polygons(g):
 if g.is_empty:return []
 if isinstance(g,Polygon):return [g] if g.area>.15 else []
 return [p for x in getattr(g,'geoms',[]) for p in polygons(x)]
def clean(g):return unary_union(polygons(make_valid(g)))
def multi(g):
 return [[[list(map(lambda a:round(float(a),3),v)) for v in ring.coords] for ring in [p.exterior,*p.interiors]] for p in polygons(g)]
def outline(mask):
 # RETR_CCOMP preserves visible holes between twigs/leaf groups.
 cs,hi=cv2.findContours(mask.astype(np.uint8),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
 out=[]
 if hi is None:return Polygon()
 for i,c in enumerate(cs):
  if hi[0,i,3]!=-1 or cv2.contourArea(c)<2:continue
  c=cv2.approxPolyDP(c,.45,True)[:,0,:]
  holes=[];j=hi[0,i,2]
  while j>=0:
   h=cs[j][:,0,:]
   if len(h)>2:holes.append(h.tolist())
   j=hi[0,j,0]
  if len(c)>2:out.append(clean(Polygon(c,holes)))
 return clean(unary_union(out))
def contour(g,n=64):
 ps=polygons(g)
 if not ps:return np.zeros((n,2))
 p=max(ps,key=lambda p:p.area);a=np.array(p.exterior.coords[:-1],float)
 if np.sum(a[:,0]*np.roll(a[:,1],-1)-np.roll(a[:,0],-1)*a[:,1])<0:a=a[::-1]
 seg=np.roll(a,-1,axis=0)-a;length=np.linalg.norm(seg,axis=1);cum=np.r_[0,np.cumsum(length)]
 ts=np.linspace(0,cum[-1],n,endpoint=False);ix=np.clip(np.searchsorted(cum,ts,side='right')-1,0,len(a)-1)
 return a[ix]+seg[ix]*((ts-cum[ix])/np.maximum(length[ix],1e-9))[:,None]
def align(a,b):
 j=np.argmin([np.sum((a-np.roll(b,k,axis=0))**2) for k in range(len(a))]);return np.roll(b,j,axis=0)
def dtw(a,b):
 # Monotone boundary correspondence allows branch tips to unfold from a local edge.
 a=np.roll(a,-np.argmax(a[:,1]),axis=0);b=np.roll(b,-np.argmax(b[:,1]),axis=0)
 n=len(a);m=len(b);cost=np.sum((a[:,None]-b[None])**2,axis=2);D=np.full((n+1,m+1),1e30);D[0,0]=0
 for i in range(n):
  for j in range(m):D[i+1,j+1]=cost[i,j]+min(D[i,j],D[i,j+1],D[i+1,j])
 pairs=[];i=n;j=m
 while i and j:
  pairs.append((i-1,j-1));k=np.argmin([D[i-1,j-1],D[i-1,j],D[i,j-1]])
  if k==0:i-=1;j-=1
  elif k==1:i-=1
  else:j-=1
 pairs=pairs[::-1];return a[[x for x,y in pairs]],b[[y for x,y in pairs]]
def roundarr(a):return np.round(a,3).tolist()
def voronoi(seeds,domain):
 # Convex half-plane clipping; then robust polygon intersection with actual contours.
 cells=[]
 for i,p in enumerate(seeds):
  poly=np.array([[-20,-20],[532,-20],[532,532],[-20,532]],float)
  for j,q in enumerate(seeds):
   if i==j:continue
   normal=q-p;off=(q@q-p@p)/2;out=[]
   for k,A in enumerate(poly):
    B=poly[(k+1)%len(poly)];da=A@normal-off;db=B@normal-off
    if da<=1e-7:out.append(A)
    if (da<0)!=(db<0):out.append(A+(B-A)*(da/(da-db)))
   poly=np.array(out)
   if len(poly)<3:break
  cells.append(clean(domain.intersection(Polygon(poly))) if len(poly)>2 else Polygon())
 return cells
