const {chromium}=require('playwright');
const BASE=process.env.GAZE_TEST_BASE_URL||'http://127.0.0.1:8000';
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{}),args:[...(process.env.GAZE_TEST_VIDEO?['--use-file-for-fake-video-capture='+process.env.GAZE_TEST_VIDEO]:[]),'--no-sandbox','--disable-gpu','--enable-unsafe-swiftshader','--allow-loopback-in-peer-connection','--disable-features=WebRtcHideLocalIpsWithMdns','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required']});
 const contexts=await Promise.all([1,2,3].map(()=>browser.newContext({viewport:{width:1440,height:1000},permissions:['camera','microphone']})));
 for(const c of contexts)await c.addInitScript(()=>{const Native=window.RTCPeerConnection;window.__pcs=[];window.RTCPeerConnection=class extends Native{constructor(...args){super(...args);window.__pcs.push(this);}};window.__audioPlays=0;const start=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...args){window.__audioPlays++;return start.apply(this,args);};});
 const [t,s,third]=await Promise.all(contexts.map(c=>c.newPage()));const errors=[];for(const p of [t,s,third]){p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(m.type()==='error')console.log('BROWSER',m.text());});}
 async function login(p,name){await p.goto(BASE+'/login/');await p.locator('[name=username]').fill(name);await p.locator('[name=password]').fill('Classroom!Test42');await p.getByRole('button',{name:'Sign in',exact:true}).click();await p.waitForURL(BASE+'/');}
 await login(t,'teacher');await login(s,'student');await t.goto(BASE+'/subject/1/');const meeting=await t.getByRole('link',{name:'Start class'}).first().getAttribute('href');
 await t.goto(BASE+meeting);await t.waitForFunction(()=>document.getElementById('localVideo').videoWidth>0);await t.locator('#join').click();await t.locator('#live').waitFor({state:'visible'});
 await s.goto(BASE+meeting);await s.waitForFunction(()=>document.getElementById('localVideo').videoWidth>0);await s.locator('#join').click();await t.getByRole('button',{name:'Admit',exact:true}).click();await s.locator('#live').waitFor({state:'visible'});
 async function rtcReady(p,n=1){await p.waitForFunction(n=>window.__pcs.filter(pc=>pc.connectionState==='connected').length===n,n,{timeout:25000});await p.waitForFunction(n=>[...document.querySelectorAll('#videos .video-tile:not(#selfTile) video')].filter(v=>v.videoWidth>0).length===n,n);await p.waitForFunction(async n=>{let count=0;for(const pc of window.__pcs.filter(pc=>pc.connectionState==='connected')){const stats=await pc.getStats();if([...stats.values()].some(x=>x.type==='inbound-rtp'&&x.kind==='audio'&&x.packetsReceived>0))count++;}return count===n;},n);}
 if(!process.env.GAZE_RELAY_ONLY){
 await rtcReady(t);await rtcReady(s);console.log('PASS two-way video frames and audio RTP');
 if(process.env.GAZE_TEST_VIDEO){await t.waitForFunction(()=>document.querySelector('#identityList')?.textContent.includes('Checking natural movement'),null,{timeout:30000});console.log('PASS repeated test photo remains pending');}
 await t.locator('#mic').click();await t.waitForFunction(()=>!document.getElementById('localVideo').srcObject.getAudioTracks()[0].enabled);await t.locator('#mic').click();await t.locator('#cam').click();await s.waitForFunction(()=>document.querySelector('#videos .video-tile:not(#selfTile)').classList.contains('off'));await t.locator('#cam').click();
 }
 await login(third,'student_two');await third.goto(BASE+meeting);await third.locator('#join').click();await t.getByRole('button',{name:'Admit',exact:true}).click();await third.locator('#live').waitFor({state:'visible'});
 if(!process.env.GAZE_RELAY_ONLY){
for(const p of [t,s,third])await rtcReady(p,2);console.log('PASS three participant mesh');
 for(const p of [t,s])await p.locator('#openBoard').click();await t.locator('#toggleDrawing').click();await s.waitForFunction(()=>document.getElementById('drawingState').textContent==='Student drawing enabled');
 const box=await s.locator('#board').boundingBox();await s.mouse.move(box.x+50,box.y+50);await s.mouse.down();await s.mouse.move(box.x+200,box.y+120,{steps:15});await s.mouse.up();await t.waitForFunction(()=>document.getElementById('board').getContext('2d').getImageData(0,0,1280,720).data.some(x=>x>0));console.log('PASS shared board');
 await s.locator('#air').click();await s.waitForFunction(()=>document.getElementById('airStatus').textContent==='Show your hand',null,{timeout:45000});console.log('PASS bundled hand model loads');
 await require('./controlled_air.cjs')(t,s);
 await s.locator('#air').click();
 if(process.env.GAZE_TEST_VIDEO){
   const count=await t.evaluate(async()=>{
     const {FilesetResolver,HandLandmarker}=await import('/static/vendor/mediapipe/vision_bundle.mjs');
     const files=await FilesetResolver.forVisionTasks('/static/vendor/mediapipe/wasm');
     const model=await HandLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'/static/models/hand_landmarker.task'},runningMode:'IMAGE'});
     const img=new Image();img.src='/static/test-hand.jpg';await img.decode();
     const result=model.detect(img);model.close();return result.worldLandmarks[0]?.length;
   });
   if(count!==21)throw Error('Expected 21 world landmarks');
 }
 }
 await third.evaluate(()=>{window.RTCPeerConnection=undefined;});await third.locator('#settings').click();await third.locator('#reconnect').click();for(const p of [t,s,third]){await p.waitForFunction(()=>document.getElementById('modePill').textContent==='Compatibility');await p.waitForFunction(()=>[...document.querySelectorAll('#videos img')].some(i=>i.naturalWidth>0));await p.waitForFunction(()=>window.__audioPlays>4);}console.log('PASS automatic fallback with WebRTC unavailable, JPEG + PCM playback with RTC closed');
 const denied=await browser.newContext({permissions:['camera','microphone']});await denied.addInitScript(()=>{const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=c=>c.video?Promise.reject(new DOMException('Denied','NotAllowedError')):original(c);});const d=await denied.newPage();await login(d,'student_two');await d.goto(BASE+meeting);await d.waitForFunction(()=>document.getElementById('localVideo').srcObject?.getAudioTracks().length===1);await d.waitForFunction(()=>document.getElementById('deviceMessage').textContent.includes('allow access'));await denied.close();console.log('PASS camera denial preserves microphone');
 if(await t.evaluate(()=>window.__pcs.some(pc=>pc.connectionState!=='closed')))throw Error('WebRTC still open during relay');
 await t.screenshot({path:process.env.GAZE_QA_DIR+'/meeting-desktop.png',fullPage:true});await s.setViewportSize({width:390,height:844});await s.locator('#closePeople').click();await s.screenshot({path:process.env.GAZE_QA_DIR+'/meeting-mobile.png',fullPage:true});
 const previous=await s.locator('#videos img').first().elementHandle();
 await s.locator('#settings').click();await s.locator('#reconnect').click();
 await previous.waitForElementState('hidden');
 await s.waitForFunction(()=>document.getElementById('connectionPill').textContent==='Connected');await s.waitForFunction(()=>{
   const imgs=[...document.querySelectorAll('#videos img')];
   return imgs.length===2&&imgs.every(img=>img.naturalWidth>0);
 });
 const counts=await s.evaluate(async()=>{
   const imgs=[...document.querySelectorAll('#videos img')];
   const audio=window.__audioPlays;
   const frames=imgs.map(()=>0);
   imgs.forEach((img,i)=>img.addEventListener('load',()=>frames[i]++));
   await new Promise(resolve=>setTimeout(resolve,3000));
   return {frames,audio:window.__audioPlays-audio};
 });
 console.log('Three seconds after reconnect',counts);
 if(counts.frames.length!==2||counts.frames.some(n=>n<2)||counts.audio<3)throw Error('Missing remote media');
 console.log('PASS reconnection');
 t.on('dialog',d=>d.accept());await t.locator('#end').click();for(const p of [t,s,third])await p.locator('#finished').waitFor({state:'visible'});console.log(JSON.stringify({passed:true,pageErrors:errors}));await browser.close();if(errors.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exit(1)});
