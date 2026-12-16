// Solve the four-point perspective map from camera to board coordinates.
export function perspective(points){
  const corners=[[0,0],[1,0],[1,1],[0,1]];
  const crosses=points.map(([x,y],i)=>{
    const [a,b]=points[(i+1)%4], [c,d]=points[(i+2)%4];
    return (a-x)*(d-b)-(b-y)*(c-a);
  });
  if(crosses.some(n=>n<=0)||crosses[0]+crosses[2]<.08)throw Error('Use four widely spaced corners in order.');
  const rows=points.flatMap(([x,y],i)=>{
    const [u,v]=corners[i];
    return [[x,y,1,0,0,0,-u*x,-u*y,u],[0,0,0,x,y,1,-v*x,-v*y,v]];
  });
  for(let col=0;col<8;col++){
    let pivot=col;
    for(let j=col+1;j<8;j++)if(Math.abs(rows[j][col])>Math.abs(rows[pivot][col]))pivot=j;
    [rows[col],rows[pivot]]=[rows[pivot],rows[col]];
    const divisor=rows[col][col];
    if(Math.abs(divisor)<1e-8)throw Error('Corners too close together.');
    rows[col]=rows[col].map(v=>v/divisor);
    for(let j=0;j<8;j++)if(j!==col){
      const factor=rows[j][col];
      rows[j]=rows[j].map((v,k)=>v-factor*rows[col][k]);
    }
  }
  const [a,b,c,d,e,f,g,h]=rows.map(r=>r[8]);
  return ([x,y])=>[(a*x+b*y+c)/(g*x+h*y+1),(d*x+e*y+f)/(g*x+h*y+1)];
}
export class Workspace{
  constructor(){try{this.map=perspective(JSON.parse(localStorage.getItem('airCorners')));}catch{this.map=null;}}
  begin(){this.corners=[];this.samples=[];this.notice='';}
  capture(key){
    if(key==='x'){this.corners=null;return;}
    if(+key!==this.corners.length+1)return;
    if(this.samples.length<12){this.notice='Hold still for a moment. ';return;}
    const mean=[0,1].map(i=>this.samples.reduce((n,p)=>n+p[i],0)/this.samples.length);
    if(mean.some((v,i)=>Math.sqrt(this.samples.reduce((n,p)=>n+(p[i]-v)**2,0)/this.samples.length)>.018)){this.notice='Hold your fingertip still. ';return;}
    this.corners.push(mean);this.samples=[];this.notice='';
    if(this.corners.length===4){
      try{this.map=perspective(this.corners);localStorage.setItem('airCorners',JSON.stringify(this.corners));this.corners=null;}
      catch{this.begin();this.notice='Use widely spaced corners. ';}
    }
  }
  point(raw,w,h){
    if(this.map)return this.map(raw);
    const aw=Math.min(.8*w,.8*h*16/9), ah=aw*9/16;
    return [(raw[0]*w-(w-aw)/2)/aw,(raw[1]*h-(h-ah)/2)/ah];
  }
}
