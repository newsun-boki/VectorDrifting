// Live state, not a frame player. Constraint geometry is extracted from the two inputs.
export const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
export const ease=x=>(x=clamp(x))*x*(3-2*x);
export const mix=(a,b,t)=>a+(b-a)*t;
export const pathD=multi=>multi.map(p=>p.map(r=>'M'+r.map(v=>v.map(x=>x.toFixed(4)).join(',')).join('L')+'Z').join('')).join('');
export const ringD=r=>'M'+r.map(v=>v.map(x=>x.toFixed(4)).join(',')).join('L')+'Z';
export function polygonArea(m){let sum=0;for(const p of m)for(let k=0;k<p.length;k++){const r=p[k];let a=0;for(let i=0;i<r.length;i++){const q=r[(i+1)%r.length];a+=r[i][0]*q[1]-q[0]*r[i][1];}sum+=(k?-1:1)*Math.abs(a)/2;}return sum;}
// Sweep along x to detect local contour folds before they enter the SVG output.
export function hasCrossing(r){const n=r.length,edges=r.map((a,i)=>{const b=r[(i+1)%n];return {i,a,b,lo:Math.min(a[0],b[0]),hi:Math.max(a[0],b[0]),ylo:Math.min(a[1],b[1]),yhi:Math.max(a[1],b[1])};}).sort((a,b)=>a.lo-b.lo);
 const orient=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 for(let i=0;i<n;i++){const a=edges[i];for(let j=i+1;j<n&&edges[j].lo<=a.hi;j++){const b=edges[j],d=Math.abs(a.i-b.i);if(d===1||d===n-1||a.yhi<b.ylo||b.yhi<a.ylo)continue;
 const p=orient(a.a,a.b,b.a),q=orient(a.a,a.b,b.b),u=orient(b.a,b.b,a.a),v=orient(b.a,b.b,a.b);if(p*q<=0&&u*v<=0)return true;
 }}return false;}
const rgb=hex=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16));
export const paint=(a,b,t)=>`rgb(${a.map((v,i)=>Math.round(mix(v,b[i],t))).join(',')})`;
export class PhysicalTree {
 constructor(data,clip){this.data=data;this.clip=clip;this.settings={wind:.55,stiffness:1,fracture:1};this.reset();}
 reset(){this.t=0;this.bodies=[];this.merged=[];this.splits=0;this.mergeCount=0;this.cutMs=0;this.maxCutMs=0;this.pairs=0;this.contacts=0;this.woodP=0;this.woodV=0;this.history=[];this.mergeCheck=0;this.pointer=null;this.events=[];this.bodies.push(this.makeBody(0));this.complete=false;}
 makeBody(id,parent=null){const n=this.data.nodes[id],b={id,node:n,leaf:n.leaf===undefined?null:this.data.leaves[n.leaf],cx:n.center[0],cy:n.center[1],x:n.center[0],y:n.center[1],vx:0,vy:0,angle:0,omega:0,born:this.t,p:0,pv:0,alpha:1,settled:0,mass:n.area,geom:id===0?this.data.sourceCanopy:n.region,hi:null};
 if(parent){const dx=b.cx-parent.cx,dy=b.cy-parent.cy,c=Math.cos(parent.angle),s=Math.sin(parent.angle);b.x=parent.x+c*dx-s*dy;b.y=parent.y+s*dx+c*dy;b.vx=parent.vx-parent.omega*dy;b.vy=parent.vy+parent.omega*dx;b.angle=parent.angle;b.omega=parent.omega;}
 b.hi=parent?[]:this.data.sourceHighlight;return b;}
 split(b){const tick=performance.now();const kids=b.node.children.map(id=>this.makeBody(id,b));
 // Materialized contour intersection: parent path is removed; new independent paths are inserted.
 for(const k of kids){k.geom=this.clip.intersection(b.geom,k.node.region);k.hi=b.hi.length?this.clip.intersection(b.hi,k.node.region):[];}
 const idx=this.bodies.indexOf(b);this.bodies.splice(idx,1,...kids);this.splits++;const cutTime=performance.now()-tick;this.cutMs+=cutTime;this.maxCutMs=Math.max(this.maxCutMs,cutTime);
 this.events.push({type:'split',time:this.t,parent:b.id,children:kids.map(k=>k.id),massError:kids.reduce((a,k)=>a+k.mass,0)-b.mass});
 if(this.history.length<150)this.history.push({t:this.t,kind:'split',paths:this.pathCount});
 }
 get pathCount(){if(!this.splits)return 5;return this.data.woods.length+this.merged.length+this.bodies.reduce((n,b)=>n+1+(b.p<.985&&b.hi.length?1:0),0);}
 get pointCount(){if(!this.splits)return 0;return this.bodies.reduce((n,b)=>n+(b.leaf?80:b.geom.reduce((s,p)=>s+p.reduce((s,r)=>s+r.length,0),0)),0)+this.data.woods.reduce((s,w)=>s+w.a.length,0);}
 get error(){const bs=this.bodies.filter(b=>b.leaf);if(!bs.length)return null;return bs.reduce((s,b)=>s+Math.hypot(b.x-b.leaf.targetCenter[0],b.y-b.leaf.targetCenter[1]),0)/bs.length;}
 get stage(){if(this.complete)return '落叶已归位';if(!this.splits)return this.t?'拉力正在积累':'完整的原始 SVG';if(this.bodies.some(b=>!b.leaf))return '树冠逐级裂解';if(this.t<12)return '碎片变形 · 飘落';if(this.merged.length)return '相邻轮廓重新拼合';return '寻找轮廓 · 弹性收敛';}
 step(h=1/120){if(this.complete)return;this.t+=h;const {wind,stiffness,fracture}=this.settings;
 // Event budget avoids doing all Boolean operations in a single frame.
 const candidate=this.bodies.find(b=>b.node.children&&this.t-b.born>.36&&this.t>1.2+b.node.depth*.55&&((this.t-b.born)*b.node.strain*fracture>20||this.t>7+b.node.depth*.32));
 if(candidate&&(this.cutBudget===undefined||this.cutBudget>0)){this.split(candidate);if(this.cutBudget!==undefined)this.cutBudget--;}
 const wp=ease((this.t-1.6)/10.5);this.woodV+=(20*(wp-this.woodP)-8*this.woodV)*h;this.woodP=clamp(this.woodP+this.woodV*h);
 const old=new Map();
 for(const b of this.bodies){old.set(b.id,[b.x,b.y]);const age=this.t-b.born,leaf=b.leaf,fall=leaf?.fall;
  const capture=leaf?ease((age-(fall?1.5:.3))/(fall?7:6)):0;
  const shapeGoal=leaf?ease(age/5.7):0;b.pv+=(22*(shapeGoal-b.p)-9*b.pv)*h;b.p=clamp(b.p+b.pv*h);
  let gx=leaf?leaf.targetCenter[0]:mix(b.cx,b.node.goal[0],.12),gy=leaf?leaf.targetCenter[1]:mix(b.cy,b.node.goal[1],.12);
  const k=(leaf?(fall?1.5+capture*15:3+capture*13):2.5)*stiffness;
  const free=leaf?(1-capture):.1;
  let ax=k*(gx-b.x),ay=k*(gy-b.y)+(fall?115*free:7*free);
  ax+=wind*free*(28*Math.sin(this.t*1.8+b.id*2.17)+12*Math.cos(this.t*.7+b.y*.025));
  if(leaf&&capture>.35&&capture<.85){const f=this.data.nearestField,i=clamp(Math.floor(b.y/8),0,63)*64+clamp(Math.floor(b.x/8),0,63);ax+=(f.x[i]-b.x)*.25;ay+=(f.y[i]-b.y)*.25;}
  if(this.pointer){const dx=b.x-this.pointer.x,dy=b.y-this.pointer.y,d=Math.hypot(dx,dy);if(d<85){const force=220*(1-d/85);ax+=dx/(d||1)*force+this.pointer.dx*5;ay+=dy/(d||1)*force+this.pointer.dy*5;}}
  const damping=leaf?(fall?1.6+capture*4.4:3+capture*3):4;
  b.vx=(b.vx+ax*h)*Math.exp(-damping*h);b.vy=(b.vy+ay*h)*Math.exp(-damping*h);b.x+=b.vx*h;b.y+=b.vy*h;
  const flutter=wind*free*(fall?.6:.12)*Math.sin(this.t*3.2+b.id*1.7);
  b.omega+=((flutter-b.angle)*16-b.omega*(3+capture*4))*h;b.angle+=b.omega*h;
  if(fall&&b.y>465){b.y=465;b.vy=-Math.abs(b.vy)*.24;b.vx*=.92;old.set(b.id,[b.x-b.vx*h,b.y-b.vy*h]);}
  b.capture=capture;b.radius=leaf?mix(Math.sqrt(b.mass/Math.PI)*.68,Math.sqrt(polygonArea(leaf.target)/Math.PI)*.5,b.p):0;
 }
 this.resolveContacts(h);
 // Reconstruct velocities after XPBD projection, preserving external forces.
 for(const b of this.bodies){const [x,y]=old.get(b.id);b.vx=clamp((b.x-x)/h,-300,300);b.vy=clamp((b.y-y)/h,-300,300);}
 if(this.t-this.mergeCheck>.4){this.mergeCheck=this.t;this.tryMerge();}
 this.complete=this.bodies.length===0&&this.woodP>.999;
 }
 resolveContacts(h){const grid=new Map(),pairs=new Map(),cell=34;this.contacts=0;
 const active=this.bodies.filter(b=>b.leaf&&this.t-b.born>.6&&b.capture<.95);
 // Insert each bounding circle AABB into all overlapped cells, not just its centroid.
 for(const b of active){const r=b.radius;for(let x=Math.floor((b.x-r)/cell);x<=Math.floor((b.x+r)/cell);x++)for(let y=Math.floor((b.y-r)/cell);y<=Math.floor((b.y+r)/cell);y++){const key=x+','+y,list=grid.get(key)||[];for(const a of list){const id=a.id<b.id?a.id+':'+b.id:b.id+':'+a.id;if(!pairs.has(id))pairs.set(id,{a,b,lambda:0});}list.push(b);grid.set(key,list);}}
 this.pairs=pairs.size;
 for(let iter=0;iter<2;iter++)for(const q of pairs.values()){const {a,b}=q;let dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy);const rest=(a.radius+b.radius)*.78,C=d-rest;if(C>=0)continue;
  if(d<1e-8){dx=1;dy=0;d=1;}const wa=500/a.mass,wb=500/b.mass,alpha=.0008/(h*h);const dl=(-C-alpha*q.lambda)/(wa+wb+alpha);q.lambda+=dl;a.x-=wa*dx/d*dl;a.y-=wa*dy/d*dl;b.x+=wb*dx/d*dl;b.y+=wb*dy/d*dl;this.contacts++;
 }
 }
 tryMerge(){const groups=new Map();for(const b of this.bodies){if(!b.leaf)continue;const id=b.leaf.component;if(!groups.has(id))groups.set(id,[]);groups.get(id).push(b);}
 for(const [id,bs] of groups){const expected=this.data.leaves.filter(l=>l.component===id).length;if(bs.length!==expected)continue;
  const ready=bs.every(b=>b.p>.997&&Math.hypot(b.x-b.leaf.targetCenter[0],b.y-b.leaf.targetCenter[1])<.6&&Math.hypot(b.vx,b.vy)<1.5&&Math.abs(b.angle)<.01);
  if(!ready)continue;
  // A real polygon union removes shared internal boundaries; final outlines retain target holes.
  const t=performance.now(),geom=this.clip.union(...bs.map(b=>b.leaf.target));this.cutMs+=performance.now()-t;
  this.merged.push({id,geom,color:bs[0].leaf.color,mass:bs.reduce((s,b)=>s+b.mass,0)});this.mergeCount+=bs.length-geom.length;
  this.bodies=this.bodies.filter(b=>!bs.includes(b));this.events.push({type:'merge',time:this.t,inputs:bs.map(b=>b.id),components:geom.length,mass:bs.reduce((s,b)=>s+b.mass,0)});this.history.push({t:this.t,kind:'merge',paths:this.pathCount});
 }
 }
 disturb(x,y,dx=0,dy=0){this.pointer={x,y,dx:clamp(dx,-30,30),dy:clamp(dy,-30,30)};}
 geometry(b){if(!b.leaf||b.p<.002)return b.geom;if(b._p===b.p)return b._geometry;const l=b.leaf,ring=l.a.map((a,i)=>[mix(a[0]-b.cx,l.b[i][0]-l.targetCenter[0],b.p)+b.cx,mix(a[1]-b.cy,l.b[i][1]-l.targetCenter[1],b.p)+b.cy]);
 b._geometry=hasCrossing(ring)?this.clip.union([[ring]]):[[ring]];b._p=b.p;return b._geometry;}
 transform(b){return `translate(${b.x.toFixed(3)} ${b.y.toFixed(3)}) rotate(${(b.angle*180/Math.PI).toFixed(3)}) translate(${-b.cx} ${-b.cy})`;}
 bodyPaint(b){const color=b.leaf?.color||[204,168,43];const t=b.leaf?ease((this.t-b.born)/7):ease(this.t/12)*.35;return paint([91,152,33],color,t);}
 woodGeometry(index){const w=this.data.woods[index];if(w._p===this.woodP)return w._geometry;
 const ring=w.a.map((a,i)=>[mix(a[0],w.b[i][0],this.woodP),mix(a[1],w.b[i][1],this.woodP)]);
 // Unfolding branch tips can form tiny loops near repeated DTW anchors; materialize simple rings.
 w._geometry=this.woodP>.9999?w.target:this.clip.union([[ring]]);w._p=this.woodP;return w._geometry;}
 woodPaint(index){const w=this.data.woods[index];return paint(rgb(w.fill),w.color,this.woodP);}
 svg(){let content='';if(!this.splits)content=`<g transform="${this.data.metadata.sourceTransform}">`+this.data.sourcePaths.map(p=>`<path fill="${p.fill}" d="${p.d}"/>`).join('')+'</g>';
 else{
 for(const b of this.bodies){content+=`<g data-source-node="${b.id}" transform="${this.transform(b)}"><path fill="${this.bodyPaint(b)}" d="${pathD(this.geometry(b))}"/>`;if(b.p<.985&&b.hi.length)content+=`<path fill="#8bc02b" transform="translate(${b.cx} ${b.cy}) scale(${1-b.p*.8}) translate(${-b.cx} ${-b.cy})" opacity="${(1-b.p).toFixed(3)}" d="${pathD(b.hi)}"/>`;content+='</g>';}
 for(const m of this.merged)content+=`<path fill="rgb(${m.color.join(',')})" d="${pathD(m.geom)}"/>`;
 for(let i=0;i<this.data.woods.length;i++)content+=`<path fill="${this.woodPaint(i)}" d="${pathD(this.woodGeometry(i))}"/>`;
 }return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" fill-rule="evenodd"><metadata>Live SVG fracture; t=${this.t.toFixed(3)}; source Noto Apache-2.0; target user-provided</metadata>${content}</svg>`;
 }
}
