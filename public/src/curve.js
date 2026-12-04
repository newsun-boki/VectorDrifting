export const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
export function rng(seed=42){return ()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296;};}
export function clone(x){return structuredClone(x);}
// Closed cubic path: [anchor0, control1, control2, anchor1, ...].
export function ellipse(cx,cy,rx,ry,angle=0){
 const k=.5522847498,p=[[rx,0],[rx,k*ry],[k*rx,ry],[0,ry],[-k*rx,ry],[-rx,k*ry],[-rx,0],[-rx,-k*ry],[-k*rx,-ry],[0,-ry],[k*rx,-ry],[rx,-k*ry],[rx,0]];
 const c=Math.cos(angle),s=Math.sin(angle);return p.flatMap(([x,y])=>[cx+c*x-s*y,cy+s*x+c*y]);
}
export function pathD(p){let d=`M${p[0]},${p[1]}`;for(let i=2;i<p.length;i+=6)d+=`C${p.slice(i,i+6).join(',')}`;return d+'Z';}
export function centroid(p){let x=0,y=0,n=0;for(let i=0;i<p.length-2;i+=6){x+=p[i];y+=p[i+1];n++;}return [x/n,y/n];}
export function transform(p,dx,dy,sx=1,sy=1,angle=0,center=centroid(p)){
 const c=Math.cos(angle),s=Math.sin(angle);return p.map((v,i)=>{const j=i-i%2,x=(p[j]-center[0])*sx,y=(p[j+1]-center[1])*sy;return i%2?center[1]+dy+s*x+c*y:center[0]+dx+c*x-s*y;});
}
export function bounds(p){const xs=p.filter((_,i)=>i%2===0),ys=p.filter((_,i)=>i%2===1);return [Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)];}
export function polygonToCubic(points,smooth=.0){
 const n=points.length,out=[...points[0]];for(let j=0;j<n;j++){const prev=points[(j+n-1)%n],a=points[j],b=points[(j+1)%n],next=points[(j+2)%n];out.push(a[0]+(b[0]-prev[0])*smooth/6,a[1]+(b[1]-prev[1])*smooth/6,b[0]-(next[0]-a[0])*smooth/6,b[1]-(next[1]-a[1])*smooth/6,...b);}return out;
}
export function shape(id,p,color,alpha=1,locked=false){return {id,p,color,alpha,locked};}
export function svgString(shapes,{background=true,controls=false}={}){
 let s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">';if(background)s+='<rect width="512" height="512" fill="white"/>';
 for(const x of shapes)s+=`<path id="${x.id.replace(/[^\w-]/g,'_')}" d="${pathD(x.p)}" fill="rgb(${x.color.map(v=>Math.round(clamp(v,0,255))).join(',')})" opacity="${clamp(x.alpha,0,1).toFixed(4)}"/>`;
 if(controls)for(const x of shapes){s+=`<path d="M${x.p.join(' ')}" fill="none" stroke="#426dd5" stroke-width=".5" opacity=".35"/>`;for(let i=0;i<x.p.length-2;i+=2)s+=`<circle cx="${x.p[i]}" cy="${x.p[i+1]}" r="${i%6===0?2:1}" fill="${i%6===0?'#d84f56':'#426dd5'}"/>`;}
 return s+'</svg>';
}
export function render(ctx,shapes,size=128){ctx.setTransform(size/512,0,0,size/512,0,0);ctx.globalAlpha=1;ctx.fillStyle='#fff';ctx.fillRect(0,0,512,512);for(const s of shapes){if(s.alpha<.0001)continue;ctx.globalAlpha=s.alpha;ctx.fillStyle=`rgb(${s.color.join(',')})`;ctx.beginPath();ctx.moveTo(s.p[0],s.p[1]);for(let i=2;i<s.p.length;i+=6)ctx.bezierCurveTo(...s.p.slice(i,i+6));ctx.closePath();ctx.fill();}ctx.globalAlpha=1;ctx.setTransform(1,0,0,1,0,0);}
