import assert from 'node:assert/strict';
import {choose} from '../static/quality.mjs';
assert.equal(choose(2,2500000,0,.1,false),3);
assert.equal(choose(2,300000,0,.1,false),1);
assert.equal(choose(1,2500000,.1,.1,false),0);
assert.equal(choose(3,2500000,0,.6,false),2);
assert.equal(choose(2,2500000,0,.1,true),1);
assert.equal(choose(0,0,.5,.6,true),0);
console.log('PASS adaptive video policy');
