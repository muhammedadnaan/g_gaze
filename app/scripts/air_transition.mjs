import assert from 'node:assert/strict';
import {AirPen} from '../static/air-draw.js';
const ctx={clearRect(){}};
const pen=new AirPen({}, {getContext:()=>ctx},()=>{},()=>{});
pen.active=true;
let checks=0;
pen.onPoint=(p,down)=>{assert.equal(p,null);assert.equal(down,false);assert.equal(pen.mode,null);checks++;};
const keys=['draw','erase',null];
for(const initial of keys)for(const key of keys){
  pen.mode=initial;
  const rev=pen.toolRevision;
  if(key===null)pen.setMode(null);else pen.toggle(key);
  assert.equal(pen.mode,key===initial?null:key);
  assert.equal(pen.toolRevision,rev+1);
}
assert.equal(checks,9);
pen.mode='draw';
pen.onPoint=()=>{pen.onPoint=()=>{};pen.setMode(null);};
pen.toggle('erase');assert.equal(pen.mode,null);
pen.active=false;pen.toggle('draw');assert.equal(pen.mode,null);
console.log('PASS nine state transitions, reset during transition, inactive guard');
