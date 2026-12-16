// Inject predictable poses only after receiving an actual worker inference result.
module.exports=async function controlledAir(teacher,student){
 const assert=require('node:assert/strict');
 await teacher.locator('#clear').click();
 await student.waitForFunction(()=>!document.getElementById('board').getContext('2d').getImageData(0,0,1280,720).data.some(v=>v));
 await student.evaluate(()=>{
   const original=MessageEvent.prototype;
   const descriptor=Object.getOwnPropertyDescriptor(original,'data');
   window.restoreHands=()=>Object.defineProperty(original,'data',descriptor);
   Object.defineProperty(original,'data',{...descriptor,get(){
     const data=descriptor.get.call(this);
     if(!(this.target instanceof Worker)||!data||!('world' in data))return data;
     const world=Array.from({length:21},()=>({x:0,y:0,z:0}));
     for(const base of [5,9])for(let i=0;i<4;i++)world[base+i]={x:base,y:base===5||window.twoFingers?i:(i<2?i:0),z:0};
     window.processed=true;
     return {world,hand:world.map(()=>({x:.5,y:.5,z:0}))};
   }});
 });
 await student.waitForFunction(()=>window.processed);
 const center=()=>document.getElementById('board').getContext('2d').getImageData(640,360,1,1).data[3];
 assert.equal(await student.evaluate(center),0);
 assert.equal(await student.locator('#drawTool').getAttribute('aria-pressed'),'false');
 await student.keyboard.press('d');
 await teacher.waitForFunction(center);
 await student.evaluate(()=>window.twoFingers=true);
 await student.keyboard.press('e');
 await teacher.waitForFunction(()=>document.getElementById('board').getContext('2d').getImageData(640,360,1,1).data[3]===0);
 await student.evaluate(()=>window.restoreHands());
 await student.keyboard.press('e');
 console.log('PASS worker frames, tracking-only start and synchronized controlled draw/erase');
};
