const {chromium}=require('playwright');
const BASE=process.env.GAZE_TEST_BASE_URL||'http://127.0.0.1:8000';
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{}),args:[...(process.env.GAZE_TEST_VIDEO?['--use-file-for-fake-video-capture='+process.env.GAZE_TEST_VIDEO]:[]),'--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--allow-loopback-in-peer-connection','--disable-features=WebRtcHideLocalIpsWithMdns','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required']});
 const contexts=await Promise.all([1,2,3].map(()=>browser.newContext({viewport:{width:1440,height:1000},permissions:['camera','microphone']})));
 for(const c of contexts)await c.addInitScript(()=>{const Native=window.RTCPeerConnection;window.__pcs=[];window.RTCPeerConnection=class extends Native{constructor(...args){super(...args);window.__pcs.push(this);}};window.__audioPlays=0;const start=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...args){window.__audioPlays++;return start.apply(this,args);};});
 const [t,s,third]=await Promise.all(contexts.map(c=>c.newPage()));const errors=[];for(const p of [t,s,third]){p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(m.type()==='error')console.log('BROWSER',m.text());});}
 async function login(p,name){await p.goto(BASE+'/login/');await p.locator('[name=username]').fill(name);await p.locator('[name=password]').fill('Classroom!Test42');await p.getByRole('button',{name:'Sign in',exact:true}).click();await p.waitForURL(BASE+'/');}
 for(const page of [t,s])await page.route('**/vision_bundle.mjs',route=>route.abort());
 await login(t,'teacher');await login(s,'student');await t.goto(BASE+'/subject/1/');const meeting=await t.getByRole('link',{name:'Start class'}).first().getAttribute('href');
 await t.goto(BASE+meeting);await t.waitForFunction(()=>document.getElementById('localVideo').videoWidth>0);await t.locator('#join').click();await t.locator('#live').waitFor({state:'visible'});
 await s.goto(BASE+meeting);await s.waitForFunction(()=>document.getElementById('localVideo').videoWidth>0);await s.locator('#join').click();await t.getByRole('button',{name:'Admit',exact:true}).click();await s.locator('#live').waitFor({state:'visible'});
 await t.locator('#leave').click();
 await t.locator('#cancelExit').click();
 await t.locator('#leave').click();
 await t.locator('#temporary').click();
 await t.locator('#finished').waitFor();
 if(!await s.locator('#live').isVisible())throw Error('Unexpected student exit');
 await t.goto(BASE+'/subject/1/');
 await t.getByRole('link',{name:'Rejoin classroom'}).click();
 await t.locator('#join').click();
 await t.locator('#live').waitFor({state:'visible'});
 console.log('PASS cancel, temporary leave, student stays, teacher returns');
 await t.goto(BASE+'/subject/1/');await t.getByRole('link',{name:'Rejoin classroom'}).waitFor();
 t.on('dialog',d=>d.accept());await t.getByRole('button',{name:'End class',exact:true}).click();
 await s.locator('#finished').waitFor();await t.getByText('Ended',{exact:true}).waitFor();
 if(await t.getByRole('link',{name:'Rejoin classroom'}).count())throw Error('Ended rejoin');
 await t.goto(BASE+meeting);if(!t.url().includes('/subject/'))throw Error('Old link opened classroom');
 console.log('PASS teacher and student entered with hand library blocked; subject End class closed room and removed rejoin');await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
