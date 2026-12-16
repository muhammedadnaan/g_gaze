// Test-only clock strip inside student JPEGs. Browser contexts share one host clock.
module.exports=async function probe(teacher,student){
  await teacher.locator('#modeSelect').evaluate(select=>{
    if(select.value!=='relay'){
      select.value='relay';
      select.dispatchEvent(new Event('change'));
    }
  });
  await student.waitForFunction(()=>document.querySelector('#modePill').textContent==='Compatibility');
  await student.evaluate(()=>{
    const proto=CanvasRenderingContext2D.prototype;
    const original=proto.drawImage;
    proto.drawImage=function(source,...args){
      const now=Date.now();
      original.call(this,source,...args);
      if(source!==document.querySelector('#localVideo')||this.canvas.width>480)return;
      this.save();
      const stamp=0xab0000|(now&65535);
      for(let i=0;i<24;i++){
        this.fillStyle=(stamp>>i)&1?'white':'black';
        this.fillRect(i*8,0,8,16);
      }
      this.restore();
    };
  });
  await teacher.evaluate(()=>{
    const canvas=document.createElement('canvas');
    canvas.width=192;canvas.height=16;
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    window.delays=[];
    document.addEventListener('load',event=>{
      const img=event.target;
      if(!img.matches?.('#videos img')||!img.naturalWidth)return;
      const loaded=Date.now();
      ctx.drawImage(img,0,0);
      const pixels=ctx.getImageData(0,8,192,1).data;
      let stamp=0;
      for(let i=0;i<24;i++)if(pixels[4*(8*i+4)]>127)stamp|=1<<i;
      if((stamp>>>16)===0xab)window.delays.push({loaded,ms:(loaded-stamp)&65535});
    },true);
  });
  return async label=>{
    await teacher.waitForTimeout(1000);
    const sample=await teacher.evaluate(async()=>{
      window.delays=[];
      const start=Date.now();
      await new Promise(resolve=>setTimeout(resolve,8000));
      const times=window.delays.filter(x=>x.loaded-x.ms>=start).map(x=>x.ms).sort((a,b)=>a-b);
      const percentile=p=>times[Math.ceil(times.length*p)-1];
      return {frames:times.length,elapsedMs:Date.now()-start,medianMs:percentile(.5),p95Ms:percentile(.95)};
    });
    console.log('Relay capture to remote image load',label,sample);
    if(sample.frames<5)throw Error('Insufficient timestamped frames');
  };
};
