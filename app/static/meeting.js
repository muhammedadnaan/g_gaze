import {choose,profiles,constraints as qualityConstraints} from './quality.mjs?v=r6';
let qualityIndex=2, adjusting=false, faceComplete=false;
import {Relay} from './relay.js?v=round17';
import {AirPen} from './air-draw.js?v=round17';
const $=id=>document.getElementById(id),cfg=JSON.parse($('meeting-config').textContent),base=`/meet/${cfg.room}/`,csrf=document.querySelector('[name=csrfmiddlewaretoken]').value;
let socket,peer,joined=false,wanted=false,closed=false,mode=cfg.mode,drawing=cfg.drawing,version=cfg.boardVersion,mediaBusy=false,faceBusy=false,monitor,analyser,meterSource,reconnectTimer;
const stream=new MediaStream(),peers=new Map(),seen=new Set();let mediaErrors=[];
const local=$('localVideo');local.srcObject=stream;const notice=text=>{$('status').textContent=text;$('status').classList.toggle('hidden',!text);};
let hub=cfg.mode==='hub'?new (await import('./hub.js?v=round17')).ClassroomHub(peers,stream,cfg.host,notice,online=>{if(joined&&!cfg.host)send({kind:online?'presence':'presence_pause'});}):null;
if(hub){
  $('modePill').textContent='Media hub';
  hub.onFailure=requestRelay;
}
function requestRelay(){
  if(!joined||!hub||!cfg.relayEnabled)return;
  send({kind:'hub_failure'});
  notice('Media interrupted. Requesting compatibility mode…');
}
function leaveHub(){
  if(!hub)return;
  hub.grid=true;
  hub.render();
  hub.stop();
  hub=null;
  $('hubLayout').classList.add('hidden');
  $('videos').classList.remove('hub-focus');
  for(const p of peers.values()){
    p.tile.classList.remove('hub-speaker','hub-teacher','hub-hidden');
    p.tile.classList.toggle('off',!p.info.media?.video);
  }
}

const canSend=kind=>socket?.readyState===1 &&
  socket.bufferedAmount<(kind==='relay_video'?16384:kind==='relay_audio'?65536:350000);
const send=data=>{
  if(!canSend(data.kind))return false;
  socket.send(JSON.stringify(data));
  return true;
};
const checking=()=>!cfg.host&&!cfg.observer&&!faceComplete;
async function post(path,data){const options={method:'POST',headers:{'X-CSRFToken':csrf}};if(data)options.body=new URLSearchParams(data);const r=await fetch(base+path,options);const body=await r.json().catch(()=>({error:'Request could not be completed.'}));if(!r.ok)throw Error(body.error||'Request could not be completed.');return body;}
const enabled=kind=>stream.getTracks().some(t=>t.kind===kind&&t.enabled&&t.readyState==='live');
const relay=new Relay(send,local,(id,url)=>{const p=peers.get(id);if(p&&mode==='relay'&&p.info.media?.video!==false){p.tile.classList.remove('off');p.image.src=url;p.image.hidden=false;p.video.hidden=true;}},canSend);
relay.onAudioError=()=>{notice('Compatibility audio unavailable. Check your microphone or enable sound.');$('enableAudio').classList.remove('hidden');};
function updateMedia(){hub?.sync();const audio=enabled('audio'),video=enabled('video');for(const id of ['mic','preMic']){$(id).classList.toggle('off',!audio);$(id).setAttribute('aria-pressed',String(audio));$(id).title=audio?'Turn microphone off':'Turn microphone on';}for(const id of ['cam','preCam']){$(id).classList.toggle('off',!video);$(id).setAttribute('aria-pressed',String(video));$(id).title=video?'Turn camera off':'Turn camera on';}$('selfTile').classList.toggle('off',!video);$('selfMedia').textContent=audio?'':'· Muted';if(joined)send({kind:'media_state',audio,video});}
async function capture(kind,device){
  const constraints=kind==='video'?{video:{...qualityConstraints(qualityIndex,checking()),...(device?{deviceId:{exact:device}}:{})},audio:false}:{audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,...(device?{deviceId:{exact:device}}:{})},video:false};
  const acquired=await navigator.mediaDevices.getUserMedia(constraints),track=acquired.getTracks()[0];
  if(closed){track.stop();return;}
  if(kind==='video' && stream.getVideoTracks().length)stopAir();
  for(const old of stream.getTracks().filter(t=>t.kind===kind)){stream.removeTrack(old);old.stop();}stream.addTrack(track);
  track.onended=()=>{if(kind==='video')stopAir();updateMedia();notice(`${kind==='video'?'Camera':'Microphone'} disconnected. Open Settings to reconnect it.`);};
  for(const p of peers.values())if(p.pc){const sender=p.pc.getSenders().find(s=>s.track?.kind===kind);if(sender)await sender.replaceTrack(track);else p.pc.addTrack(track,stream);}
  local.srcObject=stream;await local.play().catch(()=>{});if(kind==='audio')await startMeter();updateMedia();
}
async function startMeter(){try{if(!monitor)monitor=new AudioContext();await monitor.resume();meterSource?.disconnect();meterSource=monitor.createMediaStreamSource(stream);analyser=monitor.createAnalyser();analyser.fftSize=256;meterSource.connect(analyser);}catch(e){console.debug(e);}}
setInterval(()=>{let level=0;if(analyser&&enabled('audio')){const b=new Uint8Array(analyser.fftSize);analyser.getByteTimeDomainData(b);level=Math.min(1,Math.sqrt(b.reduce((s,n)=>s+((n-128)/128)**2,0)/b.length)*4);} $('preMeter').value=level;$('settingsMeter').value=level;},100);
async function listDevices(){if(!navigator.mediaDevices)return;const devices=await navigator.mediaDevices.enumerateDevices();for(const [id,kind,trackKind] of [['cameraSelect','videoinput','video'],['micSelect','audioinput','audio']]){const select=$(id),current=stream.getTracks().find(t=>t.kind===trackKind)?.getSettings().deviceId;select.replaceChildren();for(const d of devices.filter(d=>d.kind===kind)){const o=new Option(d.label||`${trackKind==='video'?'Camera':'Microphone'} ${select.length+1}`,d.deviceId);select.add(o);}if(current)select.value=current;}}
async function initMedia(){if(mediaBusy)return;mediaBusy=true;mediaErrors=[];if(!navigator.mediaDevices?.getUserMedia){mediaErrors.push('Open this meeting on localhost or HTTPS to use your camera and microphone.');}else{await Promise.all(['video','audio'].map(async kind=>{try{await capture(kind);}catch(e){mediaErrors.push(`${kind==='video'?'Camera':'Microphone'}: ${e.name==='NotAllowedError'?'allow access in your browser, then retry':e.name==='NotFoundError'?'no device found':'device unavailable; close other apps and retry'}.`);}}));await listDevices();} $('deviceMessage').textContent=mediaErrors.join(' ');$('settingsStatus').textContent=mediaErrors.join(' ');updateMedia();mediaBusy=false;if(joined&&mode==='relay')await startRelay();}
async function toggle(kind){try{monitor?.resume().catch(()=>{});relay.unlock().catch(relay.onAudioError);let track=stream.getTracks().find(t=>t.kind===kind&&t.readyState==='live');if(!track){await capture(kind);if(mode==='relay'&&joined)await startRelay();}else if(kind==='video'){
  stopAir();
  stream.removeTrack(track);
  track.stop();
}else track.enabled=!track.enabled;updateMedia();}catch(e){notice(e.name==='NotReadableError'?'Device busy. Close other camera apps or choose another device in Settings.':'Allow device access in your browser, then retry in Settings.');}}
for(const id of ['mic','preMic'])$(id).onclick=()=>toggle('audio');for(const id of ['cam','preCam'])$(id).onclick=()=>toggle('video');
for(const id of ['settings','preSettings'])$(id).onclick=async()=>{await listDevices();$('deviceDialog').showModal();};$('closeSettings').onclick=()=>$('deviceDialog').close();$('retryMedia').onclick=initMedia;
for(const [id,kind] of [['cameraSelect','video'],['micSelect','audio']])$(id).onchange=async e=>{try{await capture(kind,e.target.value);if(joined&&mode==='relay')await startRelay();$('settingsStatus').textContent='Device connected.';}catch(e){$('settingsStatus').textContent='Could not open this device. Choose another or retry.';}};
$('testSpeaker').onclick=async()=>{await relay.unlock();const osc=relay.ctx.createOscillator(),gain=relay.ctx.createGain();osc.frequency.value=440;gain.gain.value=.08;osc.connect(gain).connect(relay.ctx.destination);osc.start();osc.stop(relay.ctx.currentTime+.3);};
function addPeer(m){if(m.peer===peer)return null;let p=peers.get(m.peer);if(p){Object.assign(p.info,m);renderPeople();return p;}const tile=document.createElement('div');tile.className='video-tile off';tile.dataset.peer=m.peer;const video=document.createElement('video');video.autoplay=true;video.playsInline=true;if(hub)video.muted=true;const image=document.createElement('img');image.hidden=true;image.alt='Participant video';const avatar=document.createElement('div');avatar.className='avatar';avatar.textContent=m.name.slice(0,1).toUpperCase();avatar.style.setProperty('--avatar-hue',String([...m.name].reduce((a,c)=>a+c.charCodeAt(0),0)%360));const name=document.createElement('span');name.className='tile-name';name.textContent=m.name+(m.host?' · Host':'');const audio=document.createElement('audio');audio.autoplay=true;
tile.append(video,image,avatar,name,audio);$('videos').append(tile);p={info:m,tile,video,image,audio,remote:new MediaStream(),making:false,ignore:false,setting:false};peers.set(m.peer,p);video.srcObject=p.remote;video.onloadedmetadata=()=>video.play().catch(e=>{if(e.name==='NotAllowedError')$('enableAudio').classList.remove('hidden');});if(mode==='webrtc')createPC(p);renderPeople();return p;}
function mediaLabel(info,p){
  const camera=info.media?.video, mic=info.media?.audio;
  let status=camera===false?'Camera off':camera===true?'Camera on':'Camera unknown';
  if(p&&hub){
    const pub=hub.room?.remoteParticipants.get(info.peer)?.getTrackPublication('camera');
    if(hub.room?.state!=='connected')status='Media reconnecting';
    else if(pub&&!pub.isMuted)status=p.frameLive?'Camera on · Live':'Camera on · Waiting for video';
    else if(camera===true)status='Camera on · Waiting for video';
    else if(pub?.isMuted)status='Camera off';
  }
  return `${status} · ${mic===true?'Mic on':mic===false?'Mic off':'Mic unknown'}`;
}
function tileStatus(tile,label){
  let el=tile.querySelector('.media-indicator');
  if(!el){el=document.createElement('span');el.className='media-indicator';tile.append(el);}
  if(el.dataset.label===label)return;
  el.dataset.label=label;el.replaceChildren();
  const ns='http://www.w3.org/2000/svg';
  for(const [kind,off] of [['camera',label.includes('Camera off')],['mic',label.includes('Mic off')]]){
    const svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
    const path=document.createElementNS(ns,'path');path.setAttribute('d',kind==='camera'?'M3 5h12v14H3zM15 10l6-4v12l-6-4':'M12 15a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v7a3 3 0 0 0 3 3Zm-7-3a7 7 0 0 0 14 0M12 19v3m-4 0h8');svg.append(path);
    if(off){const slash=document.createElementNS(ns,'path');slash.setAttribute('d','M3 3l18 18');svg.append(slash);svg.classList.add('media-off');}
    el.append(svg);
  }
  el.append(document.createTextNode(label));
}
function refreshMediaIndicators(){
  if(!joined)return;
  hub?.render();
  tileStatus($('selfTile'),mediaLabel({media:{video:enabled('video'),audio:enabled('audio')}}));
  for(const p of peers.values()){
    const now=performance.now(),time=p.video.currentTime;
    if(time!==p.lastMediaTime){p.lastMediaTime=time;p.lastMediaFrame=now;}
    p.frameLive=!!p.video.videoWidth&&!p.video.paused&&now-(p.lastMediaFrame??-Infinity)<3000;
    tileStatus(p.tile,mediaLabel(p.info,p));
    if(hub&&!p.frameLive)p.tile.classList.add('off');
    if(hub && p.info.media?.video && !p.frameLive && !p.tile.classList.contains('hub-hidden')){
      p.waitSince??=now;
      if(now-p.waitSince>12000){requestRelay();p.waitSince=now;}
    }else p.waitSince=null;
  }
  for(const row of $('people').children){
    const p=peers.get(row.dataset.peer);
    const info=p?.info||{media:{video:enabled('video'),audio:enabled('audio')}};
    const el=row.querySelector('.person-media');if(el)el.textContent=mediaLabel(info,p);
  }
}
setInterval(refreshMediaIndicators,500);
function renderPeople(){hub?.render();const list=$('people');list.replaceChildren();for(const info of [{name:cfg.name+' (You)',host:cfg.host,media:{audio:enabled('audio'),video:enabled('video')}},...[...peers.values()].map(p=>p.info)]){const row=document.createElement('div');row.className='person';row.textContent=info.name+(info.host?' · Host':'');row.dataset.peer=info.peer||'';const status=document.createElement('small');status.className='person-media';status.textContent=mediaLabel(info,peers.get(info.peer));row.append(status);list.append(row);}if(!hub)for(const p of peers.values())p.tile.classList.toggle('off',!p.info.media?.video);$('peopleCount').textContent=peers.size+1;refreshMediaIndicators();}
function createPC(p){
  if(p.pc||!joined||mode!=='webrtc')return;
  if(!window.RTCPeerConnection){requestFallback();return;}
  const pc=p.pc=new RTCPeerConnection({iceServers:cfg.iceServers});p.pending=[];
  // One initial offer per pair. Request both receive slots even when
  // camera or mic access was denied on the offering device.
  const initiator=peer<p.info.peer;
  for(const kind of ['audio','video']){
    const track=stream.getTracks().find(t=>t.kind===kind);
    if(track)pc.addTrack(track,stream);
    else if(initiator)pc.addTransceiver(kind,{direction:'recvonly'});
  }
  let foundCandidate=false;
  pc.onicecandidate=e=>{
    if(pc!==p.pc||mode!=='webrtc')return;
    if(e.candidate){
      foundCandidate=true;
      send({kind:'signal',to:p.info.peer,signal:{candidate:e.candidate}});
    }else if(!foundCandidate&&pc.remoteDescription&&pc.signalingState==='stable'&&pc.iceGatheringState==='complete'&&
             pc.connectionState!=='connected'&&stream.getTracks().length){
      // Gathering ended without a route. Do not wait for the 16s watchdog.
      requestFallback();
    }
  };
  pc.ontrack=({track})=>{
    if(pc!==p.pc)return;
    const video=track.kind==='video';
    const el=video?p.video:p.audio;
    if(video){
      el.muted=true;
      el.hidden=false;
      p.image.hidden=true;
    }
    el.srcObject=new MediaStream([track]);
    el.play().catch(error=>{
      if(error.name==='NotAllowedError')$('enableAudio').classList.remove('hidden');
    });
  };
  pc.onnegotiationneeded=async()=>{
    if(pc!==p.pc || (!initiator&&!pc.remoteDescription))return;
    try{p.making=true;await pc.setLocalDescription();send({kind:'signal',to:p.info.peer,signal:{description:pc.localDescription}});}catch(e){if(pc.signalingState!=='closed')console.error(e);}finally{p.making=false;}};
  pc.onconnectionstatechange=()=>{if(pc.connectionState==='failed')requestFallback();if(pc.connectionState==='connected')clearTimeout(p.failureTimer);};
  p.failureTimer=setTimeout(()=>{if(pc.connectionState!=='connected'&&mode==='webrtc')requestFallback();},16000);
}
function requestFallback(){if(!cfg.relayEnabled){notice('Connection failed. Check the server TURN configuration.');return;}if(cfg.host){notice('A participant could not connect. Switching to Compatibility mode.');send({kind:'mode',mode:'relay'});}else{send({kind:'relay_request'});notice('Connection interrupted. Asking the teacher to use Compatibility mode.');}}
async function signal(m){const p=addPeer(m);if(!p||mode!=='webrtc')return;createPC(p);const pc=p.pc;if(!pc)return;try{const {description,candidate}=m.signal;if(description){const collision=description.type==='offer'&&(p.making||!(pc.signalingState==='stable'||p.setting));p.ignore=peer>m.peer&&collision;if(p.ignore)return;p.setting=description.type==='answer';await pc.setRemoteDescription(description);p.setting=false;for(const c of p.pending.splice(0))await pc.addIceCandidate(c);if(description.type==='offer'){await pc.setLocalDescription();send({kind:'signal',to:m.peer,signal:{description:pc.localDescription}});}}else if(candidate){if(p.ignore)return;if(pc.remoteDescription)await pc.addIceCandidate(candidate);else p.pending.push(candidate);}}catch(e){if(!p.ignore)console.error('Connection negotiation',e);}}
function closePC(p){clearTimeout(p.failureTimer);if(p.pc){p.pc.onnegotiationneeded=null;p.pc.onconnectionstatechange=null;p.pc.close();p.pc=null;}p.audio.srcObject=null;p.video.srcObject=null;}
async function startRelay(){try{await relay.start(stream);}catch(e){notice('Compatibility sound needs a click. Select Enable sound.');$('enableAudio').classList.remove('hidden');}}
async function setMode(next){if(next===mode&&joined&&((next==='relay'&&relay.running)||(next==='webrtc'&&[...peers.values()].every(p=>p.pc))))return;mode=next;cfg.mode=next;notice('');$('modePill').textContent=next==='relay'?'Compatibility':'Standard';if($('modeSelect'))$('modeSelect').value=next;relay.stop();for(const p of peers.values()){closePC(p);p.image.hidden=true;p.video.hidden=false;}if(joined){if(next==='relay')await startRelay();else for(const p of peers.values())createPC(p);}}
if($('modeSelect'))$('modeSelect').onchange=e=>send({kind:'mode',mode:e.target.value});
$('enableAudio').onclick=async()=>{await hub?.room?.startAudio();await relay.unlock();await monitor?.resume();for(const p of peers.values())for(const el of [p.video,p.audio])if(el.srcObject)await el.play().catch(()=>{});$('enableAudio').classList.add('hidden');};
function enter(m){joined=true;peer=m.peer;drawing=false;version=m.boardVersion;seen.clear();boardCtx.clearRect(0,0,board.width,board.height);for(const s of m.strokes){draw(s);if(s.client_id)seen.add(s.client_id);}$('prejoin').classList.add('hidden');$('live').classList.remove('hidden');$('toolbar').classList.remove('hidden');$('videos').prepend($('selfTile'));local.play().catch(()=>notice('Resume your camera in Settings.'));$('connectionPill').textContent='Connected';setDrawing(m.drawing,m.exceptions);if(m.mode==="relay")leaveHub();if(hub)hub.connect(m.hub);else setMode(m.mode);updateMedia();renderPeople();if(cfg.host)post('heartbeat/').catch(()=>{});}
function connect(){if(closed)return;clearTimeout(reconnectTimer);socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/ws/meet/${cfg.room}/`);socket.onmessage=async e=>{const m=JSON.parse(e.data);switch(m.kind){case 'connected':peer=m.peer;$('connectionPill').textContent='Ready';$('join').disabled=false;if(wanted)poll();break;case 'ready':enter(m);break;case 'peer':if(m.peer!==peer){addPeer(m);send({kind:'present',to:m.peer});send({kind:'media_state',audio:enabled('audio'),video:enabled('video')});}break;case 'present':addPeer(m);break;case 'signal':await signal(m);break;case 'media_state':if(m.peer!==peer){addPeer(m);renderPeople();}break;case 'left':{const p=peers.get(m.peer);if(p){closePC(p);p.tile.remove();peers.delete(m.peer);renderPeople();}break;}case 'status':cfg.status=m.status;if(m.status==='ended')finish('The class has ended');else poll();break;case 'requests':case 'admission':poll();break;case 'mode':if(m.mode==='relay')leaveHub();if(!hub)await setMode(m.mode);break;case 'relay_request':if(cfg.host&&mode!=='relay'){if(hub)requestRelay();else requestFallback();}break;case 'relay_ack':case 'relay_audio':case 'relay_video':relay.receive(m);break;case 'drawing':setDrawing(m.enabled,m.exceptions);break;case 'clear':pendingInk.length=0;version=m.boardVersion;strokePoints=[];lastPoint=null;seen.clear();boardCtx.clearRect(0,0,board.width,board.height);break;case 'stroke':if(m.boardVersion===version&&!seen.has(m.id)){seen.add(m.id);draw(m);}break;case 'error':notice(m.message);break;case 'blocked':if(joined)finish('You no longer have access to this meeting');break;}};socket.onclose=()=>{if(closed)return;joined=false;hub?.stop();stopAir();relay.stop();for(const p of peers.values()){closePC(p);p.tile.remove();}peers.clear();$('connectionPill').textContent='Reconnecting';$('join').disabled=true;reconnectTimer=setTimeout(connect,1500);};socket.onerror=()=>notice('The meeting connection is unavailable. Reconnecting…');}
async function poll(){if(closed)return;try{const r=await fetch(base+'state/');if(!r.ok)throw Error();const state=await r.json();cfg.status=state.status;cfg.observer=!!state.observer;if(state.status==='cancelled'){finish('Class cancelled');return;}if(state.status==='ended'){finish('The class has ended');return;}if(wanted&&!joined&&socket?.readyState===1&&state.status==='started'&&(cfg.host||state.state==='admitted'))send({kind:'hello'});if(!cfg.host){if(state.state==='denied'){wanted=false;$('join').disabled=true;$('joinState').textContent='Your request was declined.';}else if(wanted&&!joined)$('joinState').textContent='Waiting for your teacher to admit you…';if(!joined&&!wanted)$('joinState').textContent=state.status==='started'?'Your teacher will let you in.':'Waiting for the teacher to start.';}else{renderRequests(state.requests||[]);fillStudents(state.identity||[]);const box=$('identityList');box.replaceChildren();for(const item of state.identity||[]){const row=document.createElement('div');row.className='identity-row';const name=document.createElement('strong'),status=document.createElement('span');name.textContent=item.name;status.textContent=item.message+' · '+Math.floor(item.seconds/60)+' min';row.append(name,status);box.append(row);}}}catch(e){console.debug('Meeting status unavailable');}}
function renderRequests(requests){const box=$('requests');box.replaceChildren();$('requestSection').classList.toggle('hidden',!requests.length);for(const req of requests){const row=document.createElement('div');row.className='request';const name=document.createElement('span');name.textContent=req.name;row.append(name);for(const [state,label] of [['admitted','Admit'],['denied','Decline']]){const b=document.createElement('button');b.className='text-button';b.textContent=label;b.onclick=async()=>{try{await post(`decision/${req.id}/`,{state});await poll();}catch(e){notice(e.message);}};row.append(b);}box.append(row);}}
$('join').onclick=async()=>{try{$('join').disabled=true;relay.unlock().catch(relay.onAudioError);monitor?.resume().catch(()=>{});if(cfg.host&&cfg.status==='scheduled')await post('start/');else if(!cfg.host)await post('request/');wanted=true;await poll();}catch(e){notice(e.message);$('join').disabled=false;}};
function finish(title){if(closed)return;$('exitDialog')?.close();closed=true;wanted=false;joined=false;clearTimeout(reconnectTimer);socket?.close();hub?.stop();relay.stop();air.stop();for(const p of peers.values())closePC(p);stream.getTracks().forEach(t=>t.stop());monitor?.close();relay.ctx?.close();for(const id of ['prejoin','live','toolbar'])$(id).classList.add('hidden');$('deviceDialog').close();$('finished').classList.remove('hidden');$('finishTitle').textContent=title;$('connectionPill').textContent='Disconnected';}
$('leave').onclick=()=>cfg.host?$('exitDialog').showModal():finish('You left the meeting');
if(cfg.host){
  $('cancelExit').onclick=()=>$('exitDialog').close();
  $('temporary').onclick=async()=>{
    $('exitDialog').close();
    try{await post('leave/');}catch(error){console.warn('Could not confirm leave time');}
    finish('You left the meeting');
  };
  $('endEveryone').onclick=()=>{$('exitDialog').close();$('end').click();};
}
if($('end'))$('end').onclick=async()=>{if(confirm('End this class for everyone?'))try{await post('end/');finish('The class has ended');}catch(e){notice(e.message);}};
$('reconnect').onclick=()=>{socket?.close();$('deviceDialog').close();};window.addEventListener('pagehide',()=>finish('You left the meeting'));
let nextSample=0,lastSampleFrame=-1;
const sampleCanvas=document.createElement('canvas');
async function verifyFace(){
  if(cfg.host||!joined||faceComplete||faceBusy||performance.now()<nextSample)return;
  if(cfg.observer){$('faceState').textContent='Attendance starts next class';return;}
  $('faceState').textContent=enabled('video')?'Checking identity':'Camera off';
  if(!enabled('video')||local.readyState<2||!local.videoWidth||
     local.currentTime===lastSampleFrame)return;
  lastSampleFrame=local.currentTime;
  nextSample=performance.now()+500;
  faceBusy=true;
  try{
    const c=sampleCanvas;
    const w=Math.min(960,local.videoWidth),h=Math.round(w*local.videoHeight/local.videoWidth);
    if(c.width!==w||c.height!==h){c.width=w;c.height=h;}
    c.getContext('2d').drawImage(local,0,0,w,h);
    const track=stream.getVideoTracks()[0];
    const blob=await new Promise(resolve=>c.toBlob(resolve,'image/jpeg',.88));
    if(!blob)return;
    const frame=await new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onerror=reject;
      reader.onload=()=>resolve(reader.result.split(',')[1]);
      reader.readAsDataURL(blob);
    });
    if(!joined||closed||!enabled('video')||track!==stream.getVideoTracks()[0])return;
    const response=await fetch(base+'verify-face/',{
      method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},
      body:JSON.stringify({frame}),signal:AbortSignal.timeout(10000)
    });
    if(response.ok && (await response.json()).complete){
      faceComplete=true;
      $('faceState').textContent='Identity verified';
    }
  }catch(e){console.debug('Camera check temporarily unavailable');}finally{
    // Respect the server's 350 ms cooldown even after slow network delivery.
    nextSample=Math.max(nextSample,performance.now()+360);
    faceBusy=false;
  }
}
setInterval(()=>{if(cfg.host&&joined&&!closed)post('heartbeat/').catch(()=>{});},20000);
setInterval(verifyFace,100);
setInterval(()=>{if(joined&&!cfg.host)send({kind:!hub||hub.room?.state==='connected'?'presence':'presence_pause'});},5000);
setInterval(poll,3000);
const board=$('board'),boardCtx=board.getContext('2d');let strokePoints=[],lastPoint=null,pointer=false;
function draw(s){if(s.points.length<2)return;boardCtx.globalCompositeOperation=s.color==='erase'?'destination-out':'source-over';boardCtx.strokeStyle=s.color==='erase'?'#000':s.color;boardCtx.lineWidth=s.width;boardCtx.lineCap='round';boardCtx.lineJoin='round';boardCtx.fillStyle=boardCtx.strokeStyle;
  const [x,y]=s.points[0];
  boardCtx.beginPath();boardCtx.arc(x*board.width,y*board.height,s.width/2,0,2*Math.PI);boardCtx.fill();
  boardCtx.beginPath();s.points.forEach((p,i)=>boardCtx[i?'lineTo':'moveTo'](p[0]*board.width,p[1]*board.height));boardCtx.stroke();}
// Keep the previous endpoint across batches. Retry temporary backpressure
// in order, but never replay old strokes after reconnect, clear or revocation.
const pendingInk=[];
let style=null;
function drainInk(){
  while(pendingInk.length){
    if(!send(pendingInk[0]))return;
    pendingInk.shift();
  }
}
function flush(){
  if(strokePoints.length>1 && joined && (drawing||cfg.host)){
    const id=crypto.randomUUID();
    const packet={kind:'stroke',id,points:strokePoints,...style,boardVersion:version};
    if(pendingInk.length<120){
      pendingInk.push(packet);
      seen.add(id);
    }else notice('Board connection congested. Some ink could not be shared.');
  }
  strokePoints=lastPoint?[lastPoint]:[];
  if(joined && (drawing||cfg.host))drainInk();
  else pendingInk.length=0;
}
function endStroke(){
  flush();
  lastPoint=null;
  strokePoints=[];
}
function ink(point,down,tool='draw'){
  const cursor=$('fingerCursor');
  cursor.classList.toggle('down',!!down);
  cursor.classList.toggle('hidden',!point||!air.active);
  if(point){
    cursor.style.left=point[0]*100+'%';
    cursor.style.top=point[1]*100+'%';
  }
  if(!point||!down||(!drawing&&!cfg.host)||!joined)return endStroke();
  const color=tool==='erase'?'erase':$('color').value;
  const width=tool==='erase'?36:Number($('width').value);
  if(lastPoint && (style.color!==color || style.width!==width))endStroke();
  style={color,width};
  point=point.map(n=>Math.max(0,Math.min(1,n)));
  if(lastPoint && lastPoint.every((n,i)=>n===point[i]))return;
  draw({points:[lastPoint||point,point],...style});
  if(!lastPoint)strokePoints=[point];
  strokePoints.push(point);
  lastPoint=point;
  if(strokePoints.length>=20)flush();
}
setInterval(flush,50);
let exceptions=[];
function selectedAllowed(){
  return drawing!==exceptions.includes(Number($('studentChoice').value));
}
function renderPermission(){
  const button=$('individualDrawing');
  if(!button)return;
  button.disabled=!$('studentChoice').value;
  button.textContent=!button.disabled&&selectedAllowed()?'Disable student':'Allow student';
  $('drawingState').textContent=exceptions.length?
    (drawing?'Everyone except '+exceptions.length:exceptions.length+' allowed'):
    (drawing?'All students allowed':'Teacher only');
}
function fillStudents(items){
  const select=$('studentChoice');
  const key=JSON.stringify(items.map(({id,name})=>[id,name]));
  if(key===select.dataset.roster)return;
  select.dataset.roster=key;
  const previous=select.value;
  select.replaceChildren(...items.map(item=>new Option(item.name+' (#'+item.id+')',item.id)));
  if(!items.length)select.add(new Option('No admitted students',''));
  if(items.some(item=>String(item.id)===previous))select.value=previous;
  renderPermission();
}
function stopAir(){
  air.stop();
  displayTools();
  $('selfTile').classList.remove('tracking');
  $('air').textContent='Air pen';
  $('airStatus').textContent='';
  $('airHelp').classList.add('hidden');
}
function setDrawing(value,excluded=[]){
  const revoked=drawing&&!value;
  const granted=value&&!drawing;
  drawing=value;
  if(cfg.host){exceptions=excluded;renderPermission();return;}
  $('air').disabled=!value;
  $('quickAir').disabled=!value;
  $('drawingState').textContent=value?'Student drawing enabled':'Student drawing disabled';
  if(!value){
    if(revoked)notice('Your teacher disabled drawing. You can still view the board.');
    pointer=false;
    stopAir();
  }else if(granted){
    showBoard(true);
    notice('Your teacher enabled drawing. Select Air pen, then press D to draw.');
  }
}
function showBoard(show){
  $('boardPanel').classList.toggle('hidden',!show);
  $('stage').classList.toggle('with-board',show);
  if(!show){pointer=false;stopAir();}
}
$('openBoard').onclick=()=>showBoard($('boardPanel').classList.contains('hidden'));
$('closeBoard').onclick=()=>showBoard(false);
if(cfg.host){
  $('toggleDrawing').onclick=()=>send({kind:'drawing',enabled:true});
  $('disableDrawing').onclick=()=>send({kind:'drawing',enabled:false});
  $('studentChoice').onchange=renderPermission;
  $('individualDrawing').onclick=()=>send({kind:'drawing',student:Number($('studentChoice').value),enabled:!selectedAllowed()});
  $('clear').onclick=()=>send({kind:'clear'});
}
const air=new AirPen(local,$('handOverlay'),(...args)=>{if(!pointer)ink(...args);},s=>$('airStatus').textContent=s);
function displayTools(){
  for(const tool of ['draw','erase']){
    const button=$(tool+'Tool');
    button.classList.toggle('hidden',!air.active);
    button.setAttribute('aria-pressed',String(air.active && air.mode===tool));
  }
}
function toggleTool(tool){
  if(!air.active || (!cfg.host && !drawing))return;
  air.toggle(tool);
  displayTools();
}
$('drawTool').onclick=()=>toggleTool('draw');
$('eraseTool').onclick=()=>toggleTool('erase');
window.addEventListener('keydown',e=>{
  if(!joined||e.repeat||e.ctrlKey||e.metaKey||e.altKey||e.target?.closest?.('input,textarea,select,[contenteditable]:not([contenteditable=false])'))return;
  const key=e.key.toLowerCase();
  if(key==='k'&&air.active){e.preventDefault();air.setMode(null);displayTools();return;}
  const tool={d:'draw',e:'erase'}[key];
  if(!tool||(!cfg.host&&!drawing))return;
  e.preventDefault();
  if(!air.active){showBoard(true);if(!startAir())return;}
  toggleTool(tool);
});
air.onFailure=()=>{stopAir();notice('Hand tracking failed. Retry Air pen.');};
function startAir(){
  if(!joined||(!drawing&&!cfg.host)){notice('Drawing requires teacher permission.');return false;}
  if(!enabled('video')){notice('Turn your camera on to use Air pen.');return false;}
  $('selfTile').classList.add('tracking');
  $('air').textContent='Stop air pen';
  $('airHelp').classList.remove('hidden');
  air.start();
  displayTools();
  return air.active;
}
$('air').onclick=()=>{if(air.active)stopAir();else startAir();};
$('quickAir').onclick=()=>{showBoard(true);if(!air.active)startAir();};
const boardPoint=e=>{const r=board.getBoundingClientRect();return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];};board.onpointerdown=e=>{if(!drawing&&!cfg.host)return;endStroke();pointer=true;board.setPointerCapture(e.pointerId);ink(boardPoint(e),true);};board.onpointermove=e=>{if(pointer)ink(boardPoint(e),true);};board.onpointerup=board.onpointercancel=()=>{pointer=false;ink(null,false);};
$('closePeople').onclick=()=>$('peoplePanel').classList.add('hidden');$('showPeople').onclick=()=>$('peoplePanel').classList.toggle('hidden');setInterval(()=>{$('clock').textContent=new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});},1000);
initMedia();connect();poll();

async function adjustQuality(){
  if(adjusting||closed)return;
  adjusting=true;
  try{
    const choice=$('quality').value;
    const automatic=choice==='auto';
    let index=automatic?3:Number(choice);
    const active=[...peers.values()].filter(p=>p.pc?.connectionState==='connected');
    if(automatic && !active.length)index=hub&&cfg.host?3:2;
    for(const p of active){
      if(!automatic)break;
      let budget=profiles[qualityIndex].bps,loss=0,rtt=0,limited=false;
      const stats=await p.pc.getStats();
      stats.forEach(stat=>{
        if(stat.type==='candidate-pair'&&stat.nominated&&stat.state==='succeeded'){
          rtt=stat.currentRoundTripTime||0;
          if(stat.availableOutgoingBitrate!=null)budget=Math.max(0,stat.availableOutgoingBitrate-64000);
        }
        if(stat.type==='remote-inbound-rtp'&&stat.kind==='video')loss=stat.fractionLost||0;
        if(stat.type==='outbound-rtp'&&stat.kind==='video')limited=['cpu','bandwidth'].includes(stat.qualityLimitationReason);
      });
      index=Math.min(index,choose(qualityIndex,budget,loss,rtt,limited));
    }
    const track=stream.getVideoTracks()[0];
    const desired=qualityConstraints(index,checking());
    if(track&&(qualityIndex!==index||track.getConstraints().width?.ideal!==desired.width.ideal))
      await track.applyConstraints(desired);
    qualityIndex=index;
    const profile=profiles[index];
    relay.targetWidth=Math.min(480,profile.width);
    for(const p of active){
      const sender=p.pc?.getSenders().find(s=>s.track?.kind==='video');
      if(!sender||!track)continue;
      const params=sender.getParameters();
      if(!params.encodings?.length)continue;
      const budget=profile.bps;
      const {width,height}=track.getSettings();
      const scale=Math.max(1,(width||0)/profile.width,(height||0)/profile.height);
      if(params.encodings[0].maxBitrate===budget && (params.encodings[0].scaleResolutionDownBy||1)===scale)continue;
      params.encodings[0].scaleResolutionDownBy=scale;
      params.encodings[0].maxBitrate=budget;
      await sender.setParameters(params);
    }
    $('qualityInfo').textContent=mode==='relay'?'Compatibility · up to '+relay.targetWidth+' px wide, about 5 fps':
      'Target '+profile.height+'p · '+profile.fps+' fps. Actual quality depends on your device and connection.';
  }catch(error){$('qualityInfo').textContent='Quality limited by device or connection.';}
  finally{adjusting=false;}
}
$('quality').onchange=adjustQuality;
setInterval(adjustQuality,5000);
