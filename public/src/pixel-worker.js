import '../vendor/polygon-clipping.umd.min.js';
import {PixelOptimizer} from './pixel-optimizer.js';
import {stopReason} from './stop-rule.js';
let solver=null,running=false,timer=null,limit=Infinity,tolerance=.001,last=0,pausedAt=0;
function status(){return stopReason(solver.iteration,solver.loss,limit,tolerance);}
function tick(){if(!running||!solver)return;try{const until=performance.now()+30;while(performance.now()<until&&!status())solver.step();const now=performance.now(),reason=status();if(now-last>120||reason){postMessage({...solver.snapshot(),done:!!reason,stopReason:reason});last=now;}if(reason)running=false;else timer=setTimeout(tick,0);}catch(e){running=false;postMessage({error:e.message});}}
onmessage=({data:d})=>{try{if(d.type==='start'){clearTimeout(timer);solver=new PixelOptimizer(d.shapes,new Uint8ClampedArray(d.target),d.size,globalThis.polygonClipping,d.budget);limit=Number.isFinite(d.limit)?d.limit:Infinity;tolerance=d.tolerance??.001;last=0;pausedAt=0;postMessage({...solver.snapshot(),done:!!status(),stopReason:status()});running=true;tick();}else if(d.type==='pause'){running=false;pausedAt=performance.now();clearTimeout(timer);}else if(d.type==='resume'&&solver){if(pausedAt)solver.started+=performance.now()-pausedAt;pausedAt=0;running=true;tick();}}catch(e){postMessage({error:e.message});}};
