
import {pose,Tracker} from './gesture.mjs?v=round15';
export class AirPen {
  constructor(video,overlay,onPoint,onState){this.video=video;this.overlay=overlay;this.onPoint=onPoint;this.onState=onState;this.active=false;this.mode=null;this.tracker=new Tracker();this.toolRevision=0;this.generation=0;}
  start(){
    if(this.active)return;
    this.active=true;
    const generation=++this.generation;
    this.slowFrames=0;this.captureWidth=480;this.fastFrames=0;this.tracker.maxGap=.20;
    this.mode=null;
    this.frame=null;
    this.pinched=false;this.missed=false;this.tracker.reset();
    this.onState('Loading hand tracking…');
    let worker;
    const failed=error=>{
      if(this.worker!==worker)return;
      console.error('Hand tracking',error);
      this.direct(generation);
    };
    try{
      worker=this.worker=new Worker(new URL('./hand-worker.js?v=round15',import.meta.url));
      worker.onerror=failed;
      this.watchdog=setTimeout(()=>failed('Worker startup timed out'),15000);
      worker.onmessage=({data})=>{
        if(worker!==this.worker)return;
        clearTimeout(this.watchdog);
        if(data.error)return failed(data.error);
        if(data.ready){clearTimeout(this.watchdog);this.onState('Show your hand');}
        else if(this.captureRevision!==this.toolRevision){/* Discard obsolete frame without touching the new tool. */}
        else if(performance.now()-this.captured>200){
          this.captureWidth=320;this.fastFrames=0;
          this.process(null,null);
          if(++this.slowFrames>=6){this.direct(generation);return;}
        }else{
          const elapsed=performance.now()-this.captured;
          if(elapsed>110){this.captureWidth=320;this.fastFrames=0;}
          else if(elapsed<45 && ++this.fastFrames>=30){this.captureWidth=480;this.fastFrames=0;}
          else if(elapsed>=45)this.fastFrames=0;
          this.slowFrames=0;this.process(data.hand,data.world);
        }
        this.timer=setTimeout(tick,0);
      };
    }catch(error){this.direct(generation);return;}
    const tick=async()=>{
      if(worker!==this.worker)return;
      if(this.video.readyState<2 || this.frame===this.video.currentTime){
        this.timer=setTimeout(tick,10);
        return;
      }
      this.frame=this.video.currentTime;
      try{
        this.captureRevision=this.toolRevision;this.captured=performance.now();
        const frame=await createImageBitmap(this.video,{resizeWidth:Math.min(this.captureWidth,this.video.videoWidth),
          resizeHeight:Math.round(Math.min(this.captureWidth,this.video.videoWidth)*this.video.videoHeight/this.video.videoWidth)});
        if(worker!==this.worker){frame.close();return;}
        this.watchdog=setTimeout(()=>failed("Frame timeout"),2500);
        worker.postMessage({frame,time:performance.now()},[frame]);
      }catch(error){failed(error);}
    };
  }
  async direct(generation){
    this.worker?.terminate();this.worker=null;clearTimeout(this.timer);clearTimeout(this.watchdog);
    this.process(null,null);
    this.tracker.maxGap=.35;
    this.onState('Loading direct hand tracking…');
    const current=()=>this.active&&this.generation===generation;
    try{
      if(!this.model){
        this.modelPromise??=(async()=>{
          const {FilesetResolver,HandLandmarker}=await import('./vendor/mediapipe/vision_bundle.mjs');
          const files=await FilesetResolver.forVisionTasks('/static/vendor/mediapipe/wasm');
          return HandLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'/static/models/hand_landmarker.task',delegate:'CPU'},runningMode:'VIDEO',numHands:1,minHandDetectionConfidence:.6,minHandPresenceConfidence:.6,minTrackingConfidence:.6});
        })();
        try{this.model=await this.modelPromise;}catch(error){this.modelPromise=null;throw error;}
      }
      if(!current())return;
      this.frame=null;
      const tick=()=>{
        if(!current())return;
        try{
          if(this.video.readyState>=2&&this.video.videoWidth&&this.frame!==this.video.currentTime){
            this.frame=this.video.currentTime;
            const result=this.model.detectForVideo(this.video,performance.now());
            this.process(result.landmarks[0],result.worldLandmarks[0]);
          }
          this.timer=setTimeout(tick,12);
        }catch(error){console.error('Direct hand tracking',error);this.onFailure?.();}
      };
      this.onState('Show your hand');tick();
    }catch(error){if(current()){console.error('Direct hand tracking',error);this.onFailure?.();}}
  }
  process(hand,world){
    const canvas=this.overlay;
    const w=this.video.videoWidth||640,h=this.video.videoHeight||480;
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
    const ctx=canvas.getContext('2d');ctx.clearRect(0,0,canvas.width,canvas.height);
    const now=performance.now()/1000;
    if(!Number.isFinite(hand?.[8]?.x)||!Number.isFinite(hand?.[8]?.y)){
      // Tolerate a missed detection, but never join across a long occlusion.
      if(this.tracker.action && now-this.tracker.time<.18){this.missed=true;return;}
      this.missed=false;this.tracker.reset();this.onPoint(null,false);this.onState('Show your hand');return;
    }
    const tip=hand[8];
    const mapped=[1-tip.x,tip.y].map(v=>Math.max(0,Math.min(1,v)));
    // The demo's fixed pixel threshold varies with distance. Scale it by
    // palm width and use separate release and contact thresholds.
    const distance=(a,b)=>Math.hypot((a.x-b.x)*w,(a.y-b.y)*h);
    const palm=hand[5]&&hand[17]?distance(hand[5],hand[17]):0;
    if(palm>1 && hand[4])this.pinched=distance(tip,hand[4])/palm<(this.pinched ? .38 : .25);
    const landmarks=world?.length===21?world:hand.map(p=>({x:p.x*w,y:p.y*h,z:(p.z||0)*w}));
    const detected=pose(landmarks);
    const gesture=this.pinched?null:this.mode==='draw'?'draw':detected;
    if(this.missed && this.tracker.raw){
      const gap=now-this.tracker.time;
      const jump=Math.hypot(...mapped.map((v,i)=>v-this.tracker.raw[i]));
      if(gap>.20 || jump>Math.min(.12,.025+gap*.65))this.tracker.reset();
    }
    this.missed=false;
    const {point,action,start}=this.tracker.update(mapped,gesture,this.mode,now);
    if(start)this.onPoint(null,false);
    ctx.strokeStyle=action?'#8ab4f8':'#81c995';ctx.lineWidth=3;ctx.beginPath();
    ctx.arc((1-point[0])*canvas.width,point[1]*canvas.height,10,0,Math.PI*2);ctx.stroke();
    this.onState(this.pinched?'Pen lifted':action || (this.mode ? this.mode+' ready' : 'D to draw · E to erase'));
    this.onPoint(point,!!action,action);
  }
  toggle(tool){
    if(!this.active || !['draw','erase'].includes(tool))return;
    const next=this.mode===tool?null:tool;
    this.setMode(next);
  }
  setMode(next){
    if(!this.active || ![null,'draw','erase'].includes(next))return;
    // Break before make: invalidate in-flight work and disable the old tool
    // before flushing its stroke. The next tool starts with fresh tracking.
    const revision=++this.toolRevision;
    this.mode=null;
    this.onPoint(null,false);
    this.pinched=false;this.missed=false;this.tracker.reset();
    this.overlay.getContext('2d').clearRect(0,0,this.overlay.width,this.overlay.height);
    if(!this.active || revision!==this.toolRevision)return;
    this.mode=next;
    this.onState(next ? next+' ready' : 'D to draw · E to erase');
  }
  stop(){clearTimeout(this.watchdog);this.generation++;this.toolRevision++;this.worker?.terminate();this.worker=null;this.mode=null;this.pinched=false;this.missed=false;this.tracker.reset();this.active=false;clearTimeout(this.timer);this.down=false;this.last=null;this.onPoint(null,false);this.overlay.getContext('2d').clearRect(0,0,this.overlay.width,this.overlay.height);}
}
