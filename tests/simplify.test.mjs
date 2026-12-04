import test from 'node:test';
import assert from 'node:assert/strict';
import {deviation} from '../public/src/simplify.js';
import {shapeD} from '../public/src/pixel-optimizer.js';
import {polygonToCubic} from '../public/src/curve.js';
test('appearance comparison catches a vanished foreground feature',()=>{const a=new Uint8ClampedArray([0,0,0,255,255,255,255,255]),b=new Uint8ClampedArray([255,255,255,255,255,255,255,255]);assert.equal(deviation(a,b).changedFraction,1);assert.equal(deviation(a,a).mse,0);});
test('cleaned polygon export retains every endpoint without cubic handles',()=>{const s={contours:[polygonToCubic([[0,0],[10,0],[10,10],[0,10]])],polygonal:true};assert.equal(shapeD(s),'M0,0L10,0L10,10L0,10L0,0Z');});
