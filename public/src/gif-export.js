export class MotionRecorder{
 constructor(){this.reset();}
 reset(){this.frames=[];this.interval=.1;this.last=-Infinity;}
 capture(svg,time,force=false){if(!force&&time-this.last<this.interval)return;const value=typeof svg==='function'?svg():svg;if(this.frames.length&&time<=this.frames.at(-1).time)return;this.frames.push({svg:value,time});this.last=time;if(this.frames.length>180){this.frames=this.frames.filter((_,i)=>i%2===0);this.interval*=2;}}
}
export async function exportGif(frames,onProgress=()=>{}){
 const worker=new Worker(new URL('./gif-worker.js',import.meta.url),{type:'module'}),size=384,canvas=document.createElement('canvas');canvas.width=canvas.height=size;const ctx=canvas.getContext('2d',{willReadFrequently:true});
 let resolve,reject;let ready=new Promise((a,b)=>{resolve=a;reject=b;});worker.onmessage=({data})=>data.error?reject(Error(data.error)):resolve(data);worker.onerror=e=>reject(Error(e.message||'GIF encoding failed.'));
 const request=async data=>{ready=new Promise((a,b)=>{resolve=a;reject=b;});worker.postMessage(data,data.rgba?[data.rgba.buffer]:[]);return ready;};
 try{await request({type:'start',width:size,height:size});for(let i=0;i<frames.length;i++){const frame=frames[i],url=URL.createObjectURL(new Blob([frame.svg],{type:'image/svg+xml'})),img=new Image();try{img.src=url;await img.decode();ctx.fillStyle='#fff';ctx.fillRect(0,0,size,size);ctx.drawImage(img,0,0,size,size);}finally{URL.revokeObjectURL(url);}const duration=i+1<frames.length?Math.max(20,Math.round((frames[i+1].time-frame.time)*1000)):900;await request({type:'frame',rgba:ctx.getImageData(0,0,size,size).data,delay:Math.min(duration,655350)});onProgress(Math.round((i+1)/frames.length*100));}const d=await request({type:'finish'});return new Blob([d.bytes],{type:'image/gif'});}finally{worker.terminate();}
}
