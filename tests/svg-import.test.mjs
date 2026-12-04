import test from 'node:test';
import assert from 'node:assert/strict';
import {stripDoctype} from '../public/src/svg-import.js';
test('legacy SVG external declaration is removed without fetching it',()=>{
 const doc='<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg/>';
 assert.equal(stripDoctype(doc),'<svg/>');
});
test('internal subsets and entity declarations remain rejected',()=>{
 for(const text of ['<!DOCTYPE svg [ ]><svg/>','<!DOCTYPE svg [<!ENTITY x "value">]><svg/>','<!ENTITY x SYSTEM "file:///etc/passwd"><svg/>'])assert.throws(()=>stripDoctype(text));
});
