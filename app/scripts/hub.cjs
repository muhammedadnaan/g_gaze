const {chromium}=require('playwright');
const BASE=process.env.GAZE_TEST_BASE_URL||'http://127.0.0.1:8000';
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{}),args:[...(process.env.GAZE_TEST_VIDEO?['--use-file-for-fake-video-capture='+process.env.GAZE_TEST_VIDEO]:[]),'--no-sandbox','--disable-gpu','--enable-unsafe-swiftshader','--allow-loopback-in-peer-connection','--disable-features=WebRtcHideLocalIpsWithMdns','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required']});
 const contexts=await Promise.all([1,2,3].map(()=>browser.newContext({viewport:{width:1440,height:1000},permissions:['camera','microphone']})));
 for(const c of contexts)await c.addInitScript(()=>{const Native=window.RTCPeerConnection;window.__pcs=[];window.RTCPeerConnection=class extends Native{constructor(...args){super(...args);window.__pcs.push(this);}};window.__audioPlays=0;const start=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...args){window.__audioPlays++;return start.apply(this,args);};});
 const [t,s,third]=await Promise.all(contexts.map(c=>c.newPage()));const errors=[];for(const p of [t,s,third]){p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(m.type()==='error')console.log('BROWSER',m.text().split('?')[0]);});}
 async function login(p,name){await p.goto(BASE+'/login/');await p.locator('[name=username]').fill(name);await p.locator('[name=password]').fill('Classroom!Test42');await p.getByRole('button',{name:'Sign in',exact:true}).click();await p.waitForURL(BASE+'/');}
 await login(t,'teacher');await login(s,'student');await t.goto(BASE+'/subject/1/');const meeting=await t.getByRole('link',{name:'Start class'}).first().getAttribute('href');
 await t.goto(BASE+meeting);await t.waitForFunction(()=>document.getElementById('localVideo').videoWidth>0);await t.locator('#preCam').click();
 await t.waitForFunction(()=>!document.querySelector('#localVideo').srcObject.getVideoTracks().length);
 await t.locator('#join').click();await t.locator('#live').waitFor({state:'visible'});
 await s.goto(BASE+meeting);await s.waitForFunction(()=>document.getElementById('localVideo').videoWidth>0);await s.locator('#join').click();await t.getByRole('button',{name:'Admit',exact:true}).click();await s.locator('#live').waitFor({state:'visible'});
 await login(third,'student_two');await third.goto(BASE+meeting);await third.locator('#join').click();await t.getByRole('button',{name:'Admit',exact:true}).click();await third.locator('#live').waitFor({state:'visible'});
 const assert=require('node:assert/strict');
 await s.waitForFunction(()=>document.querySelectorAll('#videos video').length===3);
 assert.equal(await s.locator('.hub-hidden').count(),0);
 await s.locator('#hubLayout').click();
 await s.waitForFunction(()=>document.querySelector('.hub-teacher:not(.hub-hidden)'));
 await s.locator('#hubLayout').click();
 await s.waitForFunction(()=>document.querySelector('.hub-teacher.off'));
 await t.locator('#cam').click();
 const checkGrid=async page=>page.waitForFunction(()=>{
   const videos=[...document.querySelectorAll('#videos .video-tile:not(.self) video')];
   return videos.length===2&&videos.every(v=>{
     const bounds=v.getBoundingClientRect();
     if(!v.videoWidth||v.paused||bounds.width<10||getComputedStyle(v).visibility!=='visible')return false;
     const canvas=document.createElement('canvas');
     canvas.width=32;canvas.height=18;
     const ctx=canvas.getContext('2d');
     ctx.drawImage(v,0,0,32,18);
     const pixels=ctx.getImageData(0,0,32,18).data;
     if(!pixels.some((x,i)=>i%4!==3&&x>40))return false;
     const prior=v.dataset.lastFrame;
     v.dataset.lastFrame=v.currentTime;
     return prior!==undefined && v.currentTime>Number(prior);
   });
 });
 await Promise.all([t,s,third].map(checkGrid));
 console.log('PASS all six remote video views visible and advancing');
 console.log('PASS hub admission, teacher focus and grid controls');
 for(const page of [t,s,third]){
   await page.waitForFunction(()=>document.querySelector('#modePill').textContent==='Media hub',null,{timeout:22000});
   await page.waitForFunction(()=>[...document.querySelectorAll('#videos .video-tile:not(.self) video')].some(v=>v.videoWidth>0&&v.currentTime>0));
   await page.waitForFunction(()=>[...document.querySelectorAll('#videos audio')].some(a=>a.srcObject?.getAudioTracks().length&&a.currentTime>0));
 }
 console.log('PASS three clients receiving hub video and audio');
 const timing=await t.evaluate(async()=>{
   const remote=document.querySelector('#videos .video-tile:not(.self) video');
   const samples=[];
   let count=0;
   const frame=(now,meta)=>{
     count++;
     if(Number.isFinite(meta.captureTime))samples.push(meta.expectedDisplayTime-meta.captureTime);
     callback=remote.requestVideoFrameCallback(frame);
   };
   let callback=remote.requestVideoFrameCallback(frame);
   const start=performance.now();
   await new Promise(resolve=>setTimeout(resolve,6000));
   remote.cancelVideoFrameCallback(callback);
   samples.sort((a,b)=>a-b);
   return {frames:count,elapsed:performance.now()-start,samples:samples.length,
     median:samples[Math.floor(samples.length*.5)],p95:samples[Math.floor(samples.length*.95)]};
 });
 console.log('Remote video callback timing (ms)',JSON.stringify(timing));
 assert.ok(timing.frames>1);
 await t.locator('#openBoard').click();
 await t.locator('#toggleDrawing').click();
 await s.locator('#board').waitFor({state:'visible'});
 const box=await s.locator('#board').boundingBox();
 await s.mouse.move(box.x+20,box.y+20);
 await s.mouse.down();await s.mouse.move(box.x+80,box.y+70,{steps:8});await s.mouse.up();
 await t.waitForFunction(()=>document.querySelector('#board').getContext('2d').getImageData(0,0,1280,720).data.some(v=>v));
 await s.locator('#air').click();
 await require('./controlled_air.cjs')(t,s);
 if(process.env.GAZE_TEST_VIDEO){
   await s.keyboard.press('d');
   await s.waitForFunction(()=>document.querySelector('#airStatus').textContent==='draw');
   const wideLine=()=>{
     const pixels=document.querySelector('#board').getContext('2d').getImageData(0,0,1280,720).data;
     const columns=new Set();
     for(let i=3;i<pixels.length;i+=4)if(pixels[i])columns.add((i>>2)%1280);
     const xs=[...columns];
     return xs.length>120 && Math.max(...xs)-Math.min(...xs)+1===xs.length;
   };
   await Promise.all([s,t,third].map(page=>page.waitForFunction(wideLine)));
   await s.keyboard.press('k');
   console.log('PASS moving hand video via real MediaPipe and shared ink on three boards');
 }
 await t.locator('#disableDrawing').click();
 await s.waitForFunction(()=>document.querySelector('#air').disabled);
 console.log('PASS shared drawing and revocation during hub media');
 await s.locator('#cam').click();
 await s.waitForFunction(()=>!document.querySelector('#localVideo').srcObject.getVideoTracks().length);
 await t.waitForFunction(()=>document.querySelector('.video-tile.off:not(.self)'));
 await s.locator('#cam').click();
 await s.waitForFunction(()=>document.querySelector('#localVideo').srcObject.getVideoTracks()[0]?.readyState==='live');
 await t.waitForFunction(()=>[...document.querySelectorAll('#videos .video-tile:not(.self) video')].filter(v=>v.srcObject?.getVideoTracks().some(track=>track.readyState==='live')).length===2);
 await Promise.all([t,third].map(checkGrid));
 if(process.env.TEST_FALLBACK){
   await s.evaluate(async()=>{
     const {ClassroomHub}=await import('/static/hub.js?v=round17');
     const render=ClassroomHub.prototype.render;
     ClassroomHub.prototype.render=function(){
       ClassroomHub.prototype.render=render;
       this.room.disconnect(false);
     };
   });
   for(const page of [t,s,third]){
     await page.waitForFunction(()=>document.querySelector('#modePill').textContent==='Compatibility');
     await page.waitForFunction(()=>[...document.querySelectorAll('#videos img')].filter(i=>i.naturalWidth&&i.getBoundingClientRect().width&&getComputedStyle(i).visibility==='visible').length===2);
   }
   const visibleCount=(page,count)=>page.waitForFunction(n=>[...document.querySelectorAll('#videos img')].filter(i=>i.naturalWidth&&i.getBoundingClientRect().width&&getComputedStyle(i).visibility==='visible').length===n,count);
   await third.locator('#cam').click();
   await s.locator('#cam').click();
   await Promise.all([visibleCount(t,0),visibleCount(s,1),visibleCount(third,1)]);
   await t.locator('#cam').click();
   await visibleCount(s,0);
   await s.locator('#cam').click();
   await Promise.all([visibleCount(t,1),visibleCount(s,0),visibleCount(third,1)]);
   console.log('PASS teacher-only then student-only camera after failure');
   console.log('PASS disconnected hub switched all six remote views to relay');
 }
 t.on('dialog',d=>d.accept());
 await t.locator('#end').click();
 for(const page of [t,s,third])await page.locator('#finished').waitFor({state:'visible'});
 assert.deepEqual(errors,[]);
 console.log('PASS camera restart and class closure');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
