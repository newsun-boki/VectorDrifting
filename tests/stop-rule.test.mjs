import test from 'node:test';
import assert from 'node:assert/strict';
import {stopReason} from '../public/src/stop-rule.js';
test('default continues past previous finite budgets until the 0.1% target is met',()=>{assert.equal(stopReason(8000,.009),null);assert.equal(stopReason(1000000,.001),null);assert.equal(stopReason(20,.000999),'error-target');});
test('a manual step cap stops without falsely claiming target error',()=>{assert.equal(stopReason(99,.02,100),null);assert.equal(stopReason(100,.02,100),'step-limit');assert.equal(stopReason(100,.0001,100),'error-target');});
