import {PhysicalTree,clamp,ease,mix,paint,pathD,polygonArea,hasCrossing} from './physical-engine.js';
export class LiveMorph extends PhysicalTree{
 reset(){this.t=0;this.active=false;this.bodies=this.data.roots.map(id=>this.makeBody(id));this.merged=[];this.splits=0;this.mergeCount=0;this.cutMs=0;this.maxCutMs=0;this.mergeCheck=0;this.pairs=0;this.contacts=0;this.pointer=null;this.events=[];this.complete=false;this.cutBudget=undefined;}
 makeBody(id,parent=null){const n=this.data.nodes[id],leaf=n.leaf===undefined?null:this.data.leaves[n.leaf],b={id,node:n,leaf,cx:n.center[0],cy:n.center[1],x:n.center[0],y:n.center[1],vx:0,vy:0,angle:0,omega:0,born:this.t,p:0,pv:0,mass:n.area,geom:n.region,alpha:n.alpha,sourceColor:n.color,targetArea:leaf?polygonArea(leaf.target):0};
  if(parent){const dx=b.cx-parent.cx,dy=b.cy-parent.cy,c=Math.cos(parent.angle),s=Math.sin(parent.angle);b.x=parent.x+c*dx-s*dy;b.y=parent.y+s*dx+c*dy;b.vx=parent.vx-parent.omega*dy;b.vy=parent.vy+parent.omega*dx;b.angle=parent.angle;b.omega=parent.omega;}return b;}
 split(b){const tick=performance.now(),kids=b.node.children.map(id=>this.makeBody(id,b));for(const k of kids)k.geom=this.clip.intersection(b.geom,k.node.region);this.bodies.splice(this.bodies.indexOf(b),1,...kids);this.splits++;const ms=performance.now()-tick;this.cutMs+=ms;this.maxCutMs=Math.max(this.maxCutMs,ms);this.events.push({type:'split',time:this.t,parent:b.id,children:kids.map(k=>k.id),massError:kids.reduce((s,k)=>s+k.mass,0)-b.mass});}
 get pathCount(){return this.active?this.bodies.length+this.merged.length:this.data.metadata.sourceShapes;}
 get stage(){if(this.complete)return '演化完成 · 可导出 SVG';if(!this.active)return '保留完整原始 SVG';if(this.bodies.some(b=>!b.leaf))return '正在切分原路径';if(this.merged.length)return '轮廓归位与合并';return '实时变形与运动';}
 step(h=1/120){if(this.complete)return;this.t+=h;if(this.t<.85)return;this.active=true;const {wind,stiffness,fracture}=this.settings,gravity=this.settings.gravity??.1;
  const candidate=this.bodies.find(b=>b.node.children&&this.t-b.born>.28&&this.t>.9+b.node.depth*.3&&((this.t-b.born)*b.node.strain*fracture>12||this.t>2.8+b.node.depth*.35));
  if(candidate&&(this.cutBudget===undefined||this.cutBudget>0)){this.split(candidate);if(this.cutBudget!==undefined)this.cutBudget--;}
  const old=new Map();
  for(const b of this.bodies){old.set(b.id,[b.x,b.y]);const age=Math.max(0,this.t-Math.max(.85,b.born)),l=b.leaf,capture=l?ease((age-.35)/5):0,free=1-capture;
   const goal=l?ease(age/4.8):0;b.pv+=(22*(goal-b.p)-9*b.pv)*h;b.p=clamp(b.p+b.pv*h);b.alpha=l?mix(b.node.alpha,l.alpha,b.p):b.node.alpha;
   const gx=l?l.targetCenter[0]:mix(b.cx,b.node.goal[0],.12),gy=l?l.targetCenter[1]:mix(b.cy,b.node.goal[1],.12),k=(l?3+capture*14:2.5)*stiffness;
   let ax=k*(gx-b.x)+wind*free*(22*Math.sin(this.t*1.8+b.id*2.17)+9*Math.cos(this.t*.7+b.y*.025)),ay=k*(gy-b.y)+(l?gravity*90*free:0);
   if(l&&capture>.35&&capture<.85){const f=this.data.nearestField,i=clamp(Math.floor(b.y/8),0,63)*64+clamp(Math.floor(b.x/8),0,63);ax+=(f.x[i]-b.x)*.16;ay+=(f.y[i]-b.y)*.16;}
   if(this.pointer){const dx=b.x-this.pointer.x,dy=b.y-this.pointer.y,d=Math.hypot(dx,dy);if(d<90){const force=230*(1-d/90);ax+=dx/(d||1)*force+this.pointer.dx*5;ay+=dy/(d||1)*force+this.pointer.dy*5;}}
   const damping=l?2.6+capture*3.8:4;b.vx=(b.vx+ax*h)*Math.exp(-damping*h);b.vy=(b.vy+ay*h)*Math.exp(-damping*h);b.x+=b.vx*h;b.y+=b.vy*h;
   const flutter=wind*free*.22*Math.sin(this.t*3.2+b.id*1.7);b.omega+=((flutter-b.angle)*16-b.omega*(3+capture*4))*h;b.angle+=b.omega*h;
   b.capture=capture;b.radius=l?mix(Math.sqrt(b.mass/Math.PI)*.55,Math.sqrt(b.targetArea/Math.PI)*.45,b.p):0;
  }
  this.resolveContacts(h);for(const b of this.bodies){const [x,y]=old.get(b.id);b.vx=clamp((b.x-x)/h,-350,350);b.vy=clamp((b.y-y)/h,-350,350);}
  if(this.t-this.mergeCheck>.35){this.mergeCheck=this.t;this.tryMerge();}this.complete=this.bodies.length===0;
 }
 tryMerge(){const groups=new Map();for(const b of this.bodies)if(b.leaf){const id=b.leaf.component;if(!groups.has(id))groups.set(id,[]);groups.get(id).push(b);}
  for(const [id,bs] of groups){if(bs.length!==this.data.leaves.filter(l=>l.component===id).length)continue;if(!bs.every(b=>b.p>.997&&Math.hypot(b.x-b.leaf.targetCenter[0],b.y-b.leaf.targetCenter[1])<.65&&Math.hypot(b.vx,b.vy)<1.7&&Math.abs(b.angle)<.01))continue;
   const tick=performance.now(),geom=this.clip.union(...bs.map(b=>b.leaf.target));this.cutMs+=performance.now()-tick;this.merged.push({id,geom,color:bs[0].leaf.color,alpha:bs[0].leaf.alpha});this.mergeCount+=bs.length-geom.length;this.bodies=this.bodies.filter(b=>!bs.includes(b));this.events.push({type:'merge',time:this.t,count:bs.length,components:geom.length});}
 }
 geometry(b){if(!b.leaf||b.p<.001)return b.geom;if(b._p===b.p)return b._geometry;const l=b.leaf,interpolate=(a,bb)=>a.map((v,i)=>[mix(v[0]-b.cx,bb[i][0]-l.targetCenter[0],b.p)+b.cx,mix(v[1]-b.cy,bb[i][1]-l.targetCenter[1],b.p)+b.cy]),ring=interpolate(l.a,l.b);
  let result=hasCrossing(ring)?this.clip.union([[ring]]):[[ring]];const holes=l.holes.map(h=>interpolate(h.a,h.b)).filter(r=>polygonArea([[r]])>.015);
  if(holes.length)result=this.clip.difference(result,...holes.map(h=>[[h]]));b._p=b.p;b._geometry=result;return result;
 }
 bodyPaint(b){return b.leaf?paint(b.sourceColor,b.leaf.color,ease(Math.max(0,this.t-Math.max(.85,b.born))/5)): `rgb(${b.sourceColor.join(',')})`;}
 svg(){if(!this.active)return this.data.sourceMarkup;let contents='';for(const b of this.bodies)contents+=`<path data-origin="${b.id}" d="${pathD(this.geometry(b))}" transform="${this.transform(b)}" fill="${this.bodyPaint(b)}" opacity="${b.alpha.toFixed(4)}"/>`;for(const m of this.merged)contents+=`<path d="${pathD(m.geom)}" fill="rgb(${m.color.join(',')})" opacity="${m.alpha}"/>`;return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" fill-rule="evenodd"><metadata>Generated from supplied SVG and target image; live time ${this.t.toFixed(3)}</metadata>${contents}</svg>`;}
}
