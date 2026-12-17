// Low-bandwidth, authenticated WebSocket transport for small classrooms.
export class Relay {
  constructor(send, video, onVideo,canSend=()=>true) { this.pending=new Map();this.sequence=0;this.canSend=canSend;this.playing=new Set(); this.send=send;this.video=video;this.onVideo=onVideo;this.times=new Map();this.stats={videoReceived:0,audioReceived:0,audioSent:0}; }
  // bufferedAmount only covers the browser socket. Bound the packets still
  // queued at the server as well, keeping separate capacity for speech.
  available(kind,now=performance.now()){
    let count=0;
    for(const [id,item] of this.pending){
      if(now-item.time>1200)this.pending.delete(id);
      else if(item.kind===kind)count++;
    }
    return count<(kind==='relay_video'?1:3)&&this.canSend(kind);
  }
  transmit(kind,data){
    if(!this.available(kind))return false;
    const seq=++this.sequence;
    if(!this.send({kind,data,seq}))return false;
    this.pending.set(seq,{kind,time:performance.now()});
    return true;
  }
  async unlock() { if(!this.ctx)this.ctx=new AudioContext();await this.ctx.resume(); }
  async start(stream) {
    this.stop();const generation=this.generation;this.running=true;
    // Video must start even if audio permission or playback is blocked.
    this.startAudio(stream,generation).catch(()=>{
      if(generation===this.generation)this.onAudioError?.();
    });
    const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
    let encoding=false,lastFrame=-1;
    const live=()=>this.running&&generation===this.generation&&
      stream.getVideoTracks().some(t=>t.enabled&&t.readyState==='live')&&
      this.available('relay_video');
    this.timer=setInterval(()=>{
      if(encoding||!live()||this.video.readyState<2||!this.video.videoWidth||
         lastFrame===this.video.currentTime)return;
      lastFrame=this.video.currentTime;
      const width=Math.min(this.targetWidth||480,this.video.videoWidth);
      const height=Math.round(width*this.video.videoHeight/this.video.videoWidth);
      if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height;}
      ctx.drawImage(this.video,0,0,width,height);
      encoding=true;
      canvas.toBlob(blob=>{
        if(!blob||!live()||blob.size>97500){encoding=false;return;}
        const reader=new FileReader();
        reader.onloadend=()=>{
          encoding=false;
          if(reader.result&&live())this.transmit('relay_video',reader.result.split(',')[1]);
        };
        reader.readAsDataURL(blob);
      },'image/jpeg',.5);
    },180);
  }
  async startAudio(stream,generation){
    await this.unlock();if(generation!==this.generation)return;
    if(stream.getAudioTracks().length){
      await this.ctx.audioWorklet.addModule('/static/pcm-worklet.js');
      if(!this.running||generation!==this.generation)return;
      this.source=this.ctx.createMediaStreamSource(stream);
      this.node=new AudioWorkletNode(this.ctx,'pcm-capture');
      this.node.port.onmessage=e=>{if(!this.running||!stream.getAudioTracks().some(t=>t.enabled&&t.readyState==='live'))return;const bytes=new Uint8Array(e.data);let str='';for(const b of bytes)str+=String.fromCharCode(b);if(this.transmit('relay_audio',btoa(str)))this.stats.audioSent++;};
      this.source.connect(this.node);this.silent=this.ctx.createGain();this.silent.gain.value=0;this.node.connect(this.silent).connect(this.ctx.destination);
    }
  }
  receive(m) {
    if(m.kind==='relay_ack'){this.pending.delete(m.seq);return;}
    if(!this.running)return;
    if(m.kind==='relay_video'){this.onVideo(m.peer,'data:image/jpeg;base64,'+m.data);this.stats.videoReceived++;return;}
    if(!this.ctx||this.ctx.state!=='running')return;
    const now=this.ctx.currentTime;
    const next=this.times.get(m.peer)??0;
    // Never rewind over queued speech when delayed packets arrive together.
    if(next>now+.25)return;
    const when=next<=now?now+.06:next;
    const bytes=Uint8Array.from(atob(m.data),c=>c.charCodeAt(0));const view=new DataView(bytes.buffer);const buffer=this.ctx.createBuffer(1,bytes.length/2,16000),out=buffer.getChannelData(0);
    for(let i=0;i<out.length;i++)out[i]=view.getInt16(i*2,true)/32768;
    const src=this.ctx.createBufferSource();
    this.playing.add(src);
    src.onended=()=>this.playing.delete(src);
    src.buffer=buffer;src.connect(this.ctx.destination);src.start(when);this.times.set(m.peer,when+buffer.duration);this.stats.audioReceived++;
  }
  stop(){this.generation=(this.generation||0)+1;this.running=false;clearInterval(this.timer);this.source?.disconnect();this.node?.disconnect();if(this.node)this.node.port.onmessage=null;this.silent?.disconnect();this.pending.clear();this.times.clear();for(const src of this.playing)src.stop();this.playing.clear();}
}
