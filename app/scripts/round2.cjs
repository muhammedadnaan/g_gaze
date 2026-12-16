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
 const assert=require('node:assert/strict');
 await s.locator('#settings').click();
 for(const value of ['0','3','auto']){
   await s.selectOption('#quality',value);
   const fps=value==='0'?15:value==='3'?30:24;
   await s.waitForFunction(fps=>document.querySelector('#localVideo').srcObject.getVideoTracks()[0].getConstraints().frameRate.max===fps,fps,{timeout:7000});
 }
 await s.locator('#closeSettings').click();
 console.log('PASS camera quality controls');
 await s.locator('#cam').click();
 await s.waitForTimeout(6200);
 const result=await t.evaluate(async()=>await (await fetch(location.pathname+'state/')).json());
 assert.ok(result.identity[0].seconds>=5);
 console.log('PASS connected time with camera off');
 t.on('dialog',d=>d.accept());
 await t.locator('#end').click();
 await s.locator('#finished').waitFor({state:'visible'});
 const report='/class-report/'+meeting.split('/')[2]+'/';
 await t.goto(BASE+report);
 await t.locator('summary').click();
 await t.locator('[name=reason]').fill('Verified in person after device failure');
 await t.getByRole('button',{name:'Mark present'}).click();
 await t.getByText('Present',{exact:false}).first().waitFor();
 await s.goto(BASE+'/');
 await s.getByText('Present',{exact:true}).waitFor();
 assert.equal(await s.getByText('Verified in person',{exact:false}).count(),0);
 assert.equal((await s.goto(BASE+report)).status(),403);
 assert.deepEqual(errors,[]);
 console.log('PASS audited approval and personal-only student result');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
