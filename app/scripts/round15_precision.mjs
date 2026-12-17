import assert from 'node:assert/strict';
import {AirPen} from '../static/air-draw.js';
let ms=1000;
globalThis.performance={now:()=>ms};
const events=[];
const ctx={clearRect(){},arc(){},beginPath(){},stroke(){}};
const pen=new AirPen({videoWidth:640,videoHeight:480},{getContext:()=>ctx},(p,down)=>events.push({p,down}),()=>{});
pen.active=true;pen.setMode('draw');
function frame(x){
 const hand=Array.from({length:21},()=>({x:.5,y:.5}));
 hand[5].x=.4;hand[17].x=.6;hand[8]={x,y:.25};hand[4]={x:x+.15,y:.25};
 pen.process(hand);
}
frame(.3);events.length=0;
ms+=100;pen.process();ms+=60;frame(.32);
assert.equal(events.length,1);assert.ok(events[0].down);
events.length=0;ms+=80;pen.process();ms+=40;frame(.50);
assert.deepEqual(events[0],{p:null,down:false});
assert.ok(events.at(-1).down);
ms+=190;pen.process();assert.deepEqual(events.at(-1),{p:null,down:false});
pen.setMode(null);ms+=10;frame(.51);assert.equal(events.at(-1).down,false);
console.log('PASS short recovery, discontinuity rejection, prolonged loss and stop');
