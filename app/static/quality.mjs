export const profiles=[
  {width:320,height:240,fps:15,bps:180000},
  {width:640,height:360,fps:20,bps:420000},
  {width:854,height:480,fps:24,bps:850000},
  {width:1280,height:720,fps:30,bps:1700000}
];
export function choose(current,budget,loss,rtt,limited){
  if(limited||loss>.05||rtt>.45||budget<profiles[current].bps)
    return Math.max(0,current-1);
  if(loss<.02 && rtt<.25 && current<3 && budget>profiles[current+1].bps*1.2)
    return current+1;
  return current;
}
export function constraints(index,checking=false){
  const p=profiles[index];
  // Keep detail for recognition even when the sender must transmit fewer pixels.
  const size=checking?profiles[Math.max(index,2)]:p;
  return {width:{ideal:size.width},height:{ideal:size.height},frameRate:{ideal:p.fps,max:p.fps}};
}
