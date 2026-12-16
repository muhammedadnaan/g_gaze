import assert from 'node:assert/strict';
import {Tracker} from '../static/gesture.mjs';
import {constraints} from '../static/quality.mjs';
import {Relay} from '../static/relay.js';
for(const fps of [15,30,60]){
  const t=new Tracker();
  const sample=(x,i)=>t.update([x,.5],'draw','draw',i/fps);
  let errors=[];
  for(let i=0;i<=fps;i++){
    const x=.15+.7*i/fps;
    errors.push(Math.abs(x-sample(x,i).point[0])*1280);
  }
  const mean=errors.reduce((a,b)=>a+b)/errors.length;
  console.log(fps,'fps mean horizontal error (1280px board)',mean.toFixed(2));
  assert.ok(mean<45);
  assert.ok(sample(.86,2*fps).start);
  assert.ok(sample(.4,2*fps+1).start);
  for(let i=2;i<fps;i++)assert.equal(sample(.4+.002*Math.sin(i),2*fps+i).point[0],.4);
}
assert.equal(constraints(0,true).height.ideal,480);
assert.equal(constraints(0,true).frameRate.max,15);
assert.equal(constraints(0,false).height.ideal,240);
const relay=new Relay();
const starts=[];
let stopped=0;
relay.running=true;
relay.ctx={state:'running',currentTime:0,
  createBuffer:()=>({getChannelData:()=>new Float32Array(1600),duration:.1}),
  createBufferSource:()=>({connect(){},start(t){starts.push(t)},stop(){stopped++}})};
const packet={kind:'relay_audio',data:btoa('\0'.repeat(3200)),peer:1};
for(let i=0;i<12;i++)relay.receive(packet);
assert.ok(starts.length>=2&&starts.length<=3);
for(let i=1;i<starts.length;i++)assert.ok(starts[i]>=starts[i-1]+.1);
relay.ctx.currentTime=1;
relay.receive(packet);
assert.equal(starts.at(-1),1.06);
relay.stop();
assert.equal(stopped,starts.length);
console.log('PASS tracker, capture resolution and burst audio scheduling');
const sent=[];
const bounded=new Relay(packet=>{sent.push(packet);return true;});
assert.ok(bounded.transmit('relay_video','a'));
assert.equal(bounded.transmit('relay_video','b'),false);
for(let i=0;i<3;i++)assert.ok(bounded.transmit('relay_audio','c'));
assert.equal(bounded.transmit('relay_audio','d'),false);
bounded.receive({kind:'relay_ack',seq:sent[0].seq});
assert.ok(bounded.transmit('relay_video','e'));
bounded.receive({kind:'relay_ack',seq:sent[0].seq});
assert.equal(bounded.transmit('relay_video','f'),false);
assert.ok(bounded.available('relay_video',performance.now()+1300));
bounded.stop();
assert.equal(bounded.pending.size,0);
console.log('PASS bounded relay, audio capacity, duplicate ack, expiry and cleanup');
