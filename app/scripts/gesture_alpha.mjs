import assert from 'node:assert/strict';
import {Tracker,pose} from '../static/gesture.mjs';
const hand=Array.from({length:21},()=>({x:0,y:0,z:0}));
function finger(base,extended){for(let i=0;i<4;i++)hand[base+i]={x:base,y:extended?i:(i<2?i:0),z:0};}
finger(5,true);finger(9,false);assert.equal(pose(hand),'draw');
finger(9,true);assert.equal(pose(hand),'erase');
const t=new Tracker();assert.equal(t.update([.5,.5],'erase','draw',1).action,null);
assert.equal(t.update([.5,.5],'erase','erase',2).action,null);
assert.equal(t.update([.5,.5],'erase','erase',2.11).action,'erase');
assert.equal(t.update([.9,.9],'draw','draw',3).start,true);
const first=t.update([.9,.9],'draw','draw',3.05).point;
assert.deepEqual(t.update([.901,.899],'draw','draw',3.1).point,first);
console.log('PASS gestures, tool exclusion, erase dwell and jitter suppression');
