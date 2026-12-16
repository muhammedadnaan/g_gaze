import assert from 'node:assert/strict';
import {AirPen} from '../static/air-draw.js';
// Hold one worker reply while the user leaves and returns to the same tool.
let worker, tick;
globalThis.Worker=class {
  constructor(){worker=this;}
  postMessage(){this.sent=true;}
  terminate(){}
};
globalThis.createImageBitmap=async()=>({close(){}});
globalThis.setTimeout=fn=>{tick=fn;};
const ctx={clearRect(){},arc(){},stroke(){},beginPath(){}};
const video={readyState:4,currentTime:0,videoWidth:640,videoHeight:480};
const world=Array.from({length:21},()=>({x:0,y:0,z:0}));
for(let i=0;i<4;i++)world[5+i]={x:5,y:i,z:0};
world[9]={x:9,y:0,z:0};
const result={data:{hand:world.map(()=>({x:.7,y:.5})),world}};
for(const [mode,changes] of [['draw',['erase','draw']],['draw',['draw','draw']],['erase',['draw','erase']],[null,['draw','draw']]]){
  const points=[];
  const pen=new AirPen(video,{getContext:()=>ctx},(p,down)=>{if(p)points.push(down)},()=>{});
  pen.start();
  if(mode)pen.toggle(mode);
  worker.onmessage({data:{ready:true}});
  await tick();
  assert.ok(worker.sent);
  for(const tool of changes)pen.toggle(tool);
  worker.onmessage(result);
  assert.deepEqual(points,[], 'stale worker frame accepted after '+changes);
  video.currentTime+=.05;
  await tick();
  worker.onmessage(result);
  assert.deepEqual(points,[mode==='draw']);
  pen.stop();
  worker.onmessage(result);
  assert.equal(points.length,1);
}
console.log('PASS four rapid switches, fresh replies and late replies after stop');
