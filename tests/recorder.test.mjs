import test from 'node:test';
import assert from 'node:assert/strict';
import {MotionRecorder} from '../public/src/gif-export.js';
import {GIFEncoder,quantize,applyPalette} from '../public/vendor/gifenc.esm.js';
import {writeFile,mkdir} from 'node:fs/promises';
test('long recordings retain actual first and final frames with bounded storage and timing',()=>{const r=new MotionRecorder();for(let i=0;i<=3000;i++)r.capture('<svg>'+i+'</svg>',i*.1,i===3000);assert.ok(r.frames.length<=180);assert.equal(r.frames[0].time,0);assert.equal(r.frames.at(-1).time,300);assert.equal(r.frames.at(-1).svg,'<svg>3000</svg>');assert.ok(r.frames.every((f,i)=>!i||f.time>r.frames[i-1].time));});
test('GIF encoder produces an animated two-color file',async()=>{const gif=GIFEncoder();for(const color of [[255,0,0],[0,0,255]]){const rgba=new Uint8Array(16*16*4);for(let i=0;i<rgba.length;i+=4)rgba.set([...color,255],i);const palette=quantize(rgba,128);gif.writeFrame(applyPalette(rgba,palette),16,16,{palette,delay:200});}gif.finish();const bytes=gif.bytes();assert.equal(new TextDecoder().decode(bytes.slice(0,6)),'GIF89a');await mkdir('.qa',{recursive:true});await writeFile('.qa/encoder-test.gif',bytes);});
