// Browser port of the standalone demo's world-landmark pose and One Euro tracker.
const delta = (a,b) => ['x','y','z'].map(k=>a[k]-b[k]);
const length = v => Math.hypot(...v);
function straight(hand, base, scale) {
  const joint=hand[base+1], a=delta(hand[base],joint), b=delta(hand[base+2],joint);
  const cosine=a.reduce((sum,v,i)=>sum+v*b[i],0)/(length(a)*length(b));
  return scale>1e-6 && cosine<-.35 && length(delta(hand[base+3],joint))>.18*scale;
}
export function pose(hand) {
  if(!hand || hand.length<21) return null;
  const scale=length(delta(hand[0],hand[9]));
  return straight(hand,5,scale) ? (straight(hand,9,scale)?'erase':'draw') : null;
}
const alpha=(cutoff,dt)=>1/(1+1/(2*Math.PI*cutoff*dt));
export class Tracker {
  reset(){this.raw=null;this.action=null;this.eraseSince=null;}
  update(raw,gesture,mode,time){
    const dt=Math.max(.001,time-this.time);
    if(!this.raw || dt>(this.maxGap??.20) || Math.hypot(...raw.map((v,i)=>v-this.raw[i]))>.24)this.reset();
    let action=gesture===mode?mode:null;
    if(action==='erase'){this.eraseSince??=time;if(time-this.eraseSince<.1)action=null;}
    else this.eraseSince=null;
    const start=!!action && action!==this.action;
    if(!this.raw || start){this.point=raw;this.velocity=[0,0];}
    else {
      const a=alpha(1,dt);
      this.velocity=raw.map((v,i)=>a*(v-this.raw[i])/dt+(1-a)*this.velocity[i]);
      // Catch up on deliberate motion without amplifying small stationary tremors.
      const lag=length(raw.map((v,i)=>v-this.point[i]));
      const gain=alpha(1.2+8*length(this.velocity)+Math.min(32,480*Math.max(0,lag-.004)),dt);
      if(lag>.0025) this.point=raw.map((v,i)=>gain*v+(1-gain)*this.point[i]);
    }
    this.raw=raw;this.time=time;this.action=action;
    return {point:this.point,action,start};
  }
}
