import {Room, RoomEvent as E, Track} from './vendor/livekit/livekit-client.esm.mjs';

export class ClassroomHub {
  constructor(peers,stream,host,notice,presence=()=>{}){
    this.presence=presence;
    this.peers=peers;
    this.stream=stream;
    this.notice=notice;
    this.grid=true;
    this.button=document.getElementById('hubLayout');
    this.pill=document.getElementById('modePill');
    this.button.onclick=()=>{this.grid=!this.grid;this.render();};
    this.render();
  }
  render(){
    this.button.textContent=this.grid?'Speaker view':'Show grid';
    const videos=document.getElementById('videos');
    videos.classList.toggle('hub-focus',!this.grid);
    for(const [id,p] of this.peers){
      const speaker=this.speaker===id;
      const visible=this.grid||p.info.host||speaker;
      p.tile.classList.toggle('hub-hidden',!visible);
      p.tile.classList.toggle('hub-speaker',speaker);
      p.tile.classList.toggle('hub-teacher',p.info.host);
      const remote=this.room?.remoteParticipants.get(id);
      // Signalling and media arrive independently. Never hide a subscribed
      // camera behind an avatar because of a late signalling message.
      const camera=remote?.getTrackPublication(Track.Source.Camera);
      const active=!!camera && !camera.isMuted;
      const attached=!!camera?.track && camera.track.attachedElements.includes(p.video);
      p.tile.classList.toggle('off',!active || !attached || !p.video.videoWidth || p.video.paused || this.room?.state!=='connected');
      if(!active){p.video.hidden=true;p.image.hidden=true;}
      if(!remote)continue;
      for(const pub of remote.trackPublications.values()){
        const audio=pub.kind===Track.Kind.Audio;
        const wanted=true;
        if(pub.isDesired!==wanted)pub.setSubscribed(wanted);
        if(!pub.track||!wanted||(!audio&&pub.source!==Track.Source.Camera)||pub.isMuted)continue;
        const el=audio?p.audio:p.video;
        if(!audio){el.hidden=false;el.muted=true;p.image.hidden=true;}
        if(!pub.track.attachedElements.includes(el)){
          if(!audio){
            el.hidden=false;
            el.muted=true; // Remote sound has a separate audio element.
            p.image.hidden=true;
          }
          pub.track.attach(el);
          if(!audio){p.lastMediaTime=undefined;p.lastMediaFrame=undefined;p.frameLive=false;}
        }
        if(el.paused)el.play().catch(error=>{
          if(error.name==='NotAllowedError')document.getElementById('enableAudio').classList.remove('hidden');
        });
      }
    }
  }
  async connect(config){
    this.presence(false);
    const localHosts=['127.0.0.1','localhost','[::1]'];
    if(localHosts.includes(new URL(config.url).hostname)&&!localHosts.includes(location.hostname)){
      this.onFailure?.();
      this.pill.textContent='Local media hub';
      this.notice('This hub only works on the server computer. For other devices configure an accessible LiveKit WSS address and HTTPS classroom.');
      return;
    }
    this.pill.textContent='Connecting to hub…';
    const room=this.room=new Room({adaptiveStream:false,dynacast:true,
      stopLocalTrackOnUnpublish:false,publishDefaults:{simulcast:true,videoCodec:'vp8',dtx:true}});
    this.queue=Promise.resolve();
    this.watch=()=>{clearTimeout(this.timeout);this.timeout=setTimeout(()=>{
      if(this.room===room&&room.state!=='connected')this.failed();
    },12000);};
    this.watch();
    const refresh=()=>{if(this.room===room)this.render();};
    room.on(E.TrackSubscribed,refresh).on(E.TrackPublished,refresh)
      .on(E.ParticipantConnected,refresh).on(E.ParticipantDisconnected,refresh)
      .on(E.TrackMuted,refresh).on(E.TrackUnmuted,refresh).on(E.TrackUnpublished,refresh)
      .on(E.TrackUnsubscribed,track=>{track.detach();refresh();})
      .on(E.ActiveSpeakersChanged,list=>{
        if(this.room!==room)return;
        const speaker=list.find(p=>!p.isLocal);
        this.speaker=speaker?.identity;
        refresh();
      })
      .on(E.AudioPlaybackStatusChanged,()=>{
        if(this.room===room)document.getElementById('enableAudio').classList.toggle('hidden',room.canPlaybackAudio);
      })
      .on(E.Reconnecting,()=>{if(this.room===room){this.presence(false);this.watch();this.pill.textContent='Reconnecting media…';refresh();}})
      .on(E.Reconnected,()=>{if(this.room===room){this.pill.textContent='Media hub';this.presence(true);this.sync();refresh();}})
      .on(E.Disconnected,()=>{if(this.room===room)this.failed();});
    try{
      await room.connect(config.url,config.token,{autoSubscribe:true});
      if(room!==this.room){await room.disconnect(false);return;}
      this.pill.textContent='Media hub';
      this.presence(true);
      this.render();
      this.sync();
    }catch{
      if(this.room===room)this.failed();
    }
  }
  failed(){
    this.presence(false);
    this.pill.textContent='Media offline';
    this.render();
    this.notice('Media connection lost. Open Settings and choose Reconnect meeting.');
    this.onFailure?.();
  }
  sync(){
    const room=this.room;
    if(!room||room.state!=='connected')return;
    this.queue=this.queue.then(async()=>{
      const local=room.localParticipant;
      for(const [kind,source] of [['video',Track.Source.Camera],['audio',Track.Source.Microphone]]){
        try{
        if(this.room!==room)return;
        const track=this.stream.getTracks().find(t=>t.kind===kind&&t.readyState==='live');
        const prev=local.getTrackPublication(source)?.track;
        if(prev&&prev.mediaStreamTrack!==track)await local.unpublishTrack(prev,false);
        if(!track||this.room!==room)continue;
        if(prev?.mediaStreamTrack!==track){
          if(track.enabled)await local.publishTrack(track,{source});
        }else if(track.enabled&&prev.isMuted)await prev.unmute();
        else if(!track.enabled&&!prev.isMuted)await prev.mute();
        }catch(error){
          if(this.room===room)this.notice('Could not publish '+kind+'. Retry in Settings.');
        }
      }
    }).catch(()=>{if(this.room===room)this.notice('Could not publish a device. Retry in Settings.');});
  }
  stop(){
    clearTimeout(this.timeout);
    const old=this.room;
    this.room=null;
    this.speaker=null;
    old?.disconnect(false).catch(()=>{});
  }
}
