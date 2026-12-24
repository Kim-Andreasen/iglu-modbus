/* IGLU Mono 8 WT: transparent effect layer drawn over the 1670 x 942 artwork. No dependencies.
   Adapted from the owner's graphics pack: flow is split in three groups so every pipe follows its own signal.
   source  = water between outdoor unit and tank   heating = tank -> valve -> manifold and the six loops
   dhw     = domestic hot water pipes and the tap  (shown while the hot-water valve charges the tank) */
(function(root){
  'use strict';
  const W=1670,H=942;
  const HOT='#ff6c48', COLD='#48bfff';
  // Paths in flow direction; the manifold loops and the domestic circuit are illustrative.
  const paths=[
    {g:'source',color:HOT,points:[[537,660],[674,660]]},
    {g:'source',color:COLD,points:[[674,726],[537,726]]},
    {g:'heating',color:HOT,points:[[987,608],[1109,608]]},
    {g:'heating',color:HOT,points:[[1227,608],[1279,608]]},
    {g:'heating',color:COLD,points:[[1280,706],[987,706]]},
    {g:'heating',color:HOT,points:[[1301,605],[1614,605]]},
    {g:'heating',color:COLD,points:[[1614,704],[1301,704]]},
    {g:'dhw',color:HOT,points:[[952,177],[952,160],[956,151],[965,144],[978,141],[1359,141],[1372,145],[1380,153],[1384,164],[1385,195]]},
    {g:'dhw',color:COLD,points:[[922,176],[922,139],[926,121],[934,108],[947,100],[962,97],[1466,97],[1479,101],[1488,109],[1492,123],[1492,195]]}
  ];
  // Six red/blue underfloor loops; each leg has its own travel direction.
  for(let i=0;i<6;i++){
    const x=1315+i*51.5, b=x+16;
    paths.push({g:'heating',color:HOT,points:[[x,739],[x,850],[x+2,863],[x+6,869],[x+8,870]]});
    paths.push({g:'heating',color:COLD,points:[[x+8,870],[b-2,865],[b,852],[b,739]]});
  }
  function trace(ctx,pts){ctx.beginPath();ctx.moveTo(...pts[0]);for(let i=1;i<pts.length;i++)ctx.lineTo(...pts[i]);}
  function polygon(ctx,pts){trace(ctx,pts);ctx.closePath();}
  function flow(ctx,time,on,ph){
    ctx.save();ctx.lineJoin='round';ctx.lineCap='round';
    for(let i=0;i<paths.length;i++){
      const p=paths[i];if(!on[p.g])continue;
      const hot=p.color===HOT, bright=hot?'#ff9a7a':'#6fd0ff';
      trace(ctx,p.points);
      // colour band along the whole pipe
      ctx.setLineDash([]);ctx.strokeStyle=p.color;ctx.globalAlpha=.42;ctx.lineWidth=11;ctx.stroke();
      // moving dots: thick, bright, with glow
      ctx.globalAlpha=1;ctx.strokeStyle=bright;ctx.lineWidth=9;ctx.shadowColor=p.color;ctx.shadowBlur=14;ctx.setLineDash([13,24]);ctx.lineDashOffset=-(ph[p.g]||0)+i*4;ctx.stroke();
      // white core so the dots stand out on the copper and steel
      ctx.shadowBlur=0;ctx.setLineDash([5,32]);ctx.strokeStyle='#ffffff';ctx.globalAlpha=.95;ctx.lineWidth=3.5;ctx.lineDashOffset=-(ph[p.g]||0)+i*4-4;ctx.stroke();
    }
    ctx.restore();
  }
  function pump(ctx,time,angle){
    ctx.save();ctx.translate(1173,611);
    const pulse=.5+.5*Math.sin(time*.006);
    ctx.strokeStyle='#75edaa';ctx.shadowColor='#69ffa8';ctx.shadowBlur=8;
    ctx.globalAlpha=.55+.3*pulse;ctx.lineWidth=3;
    ctx.beginPath();ctx.arc(0,0,24,0,Math.PI*2);ctx.stroke();
    ctx.rotate(angle);ctx.strokeStyle='#e1ffed';ctx.lineWidth=4;ctx.lineCap='round';
    for(let i=0;i<3;i++){ctx.beginPath();let a=i*Math.PI*2/3;ctx.arc(0,0,19,a,a+.53);ctx.stroke();}
    ctx.restore();
  }
  function droplet(ctx,x,y,r,alpha,shine=true){
    ctx.save();ctx.globalAlpha=alpha;ctx.translate(x,y);
    ctx.beginPath();ctx.moveTo(0,-r*1.65);ctx.bezierCurveTo(-r*.25,-r*.55,-r,r*.1,-r,r*.65);ctx.bezierCurveTo(-r,r*1.65,r,r*1.65,r,r*.65);ctx.bezierCurveTo(r,r*.1,r*.25,-r*.55,0,-r*1.65);ctx.closePath();
    const g=ctx.createLinearGradient(-r,0,r,0);g.addColorStop(0,'rgba(49,153,227,.45)');g.addColorStop(.4,'rgba(197,240,255,.92)');g.addColorStop(1,'rgba(65,177,244,.65)');
    ctx.fillStyle=g;ctx.fill();if(shine){ctx.fillStyle='rgba(235,253,255,.9)';ctx.beginPath();ctx.ellipse(-r*.26,r*.28,r*.18,r*.42,0,0,Math.PI*2);ctx.fill();}
    ctx.restore();
  }
  function tap(ctx,time){
    ctx.save();
    // Hanging brass outlet at x≈1473; visible suspended stream ends before manifold.
    const bottom=489, top=344;
    const g=ctx.createLinearGradient(0,top,0,bottom);
    g.addColorStop(0,'rgba(200,242,255,.85)');g.addColorStop(.22,'rgba(77,186,249,.7)');g.addColorStop(.8,'rgba(115,210,255,.45)');g.addColorStop(1,'rgba(115,210,255,0)');
    ctx.strokeStyle=g;ctx.lineWidth=7;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(1473,top);ctx.bezierCurveTo(1474,390,1477,446,1474,bottom);ctx.stroke();
    ctx.strokeStyle='rgba(225,252,255,.42)';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(1471,top);ctx.quadraticCurveTo(1473,417,1473,465);ctx.stroke();
    for(let i=0;i<11;i++){let p=((time/510+i/11)%1);let y=top+(bottom-top)*p;droplet(ctx,1473+Math.sin(i*2.7+time*.008)*(1+p*2.3),y,1.9+p*1.2,.72*(1-p*p));}
    ctx.restore();
  }
  const silhouette=[[50,501],[100,475],[501,475],[526,484],[542,501],[542,837],[507,853],[50,853]];
  function defrost(ctx,time){
    ctx.save();
    const p=.5+.5*Math.sin(time*.003);
    // Warm orange/amber overlay clipped to the outdoor unit, not an actual temperature map.
    polygon(ctx,silhouette);ctx.clip();
    const heat=ctx.createLinearGradient(75,470,500,860);heat.addColorStop(0,'rgba(255,172,78,.32)');heat.addColorStop(.45,'rgba(255,102,38,.22)');heat.addColorStop(1,'rgba(255,176,77,.12)');
    ctx.globalAlpha=.75+.2*p;ctx.fillStyle=heat;ctx.fillRect(45,470,500,390);
    ctx.globalAlpha=.25+.2*p;ctx.strokeStyle='#ffae56';ctx.lineWidth=5;ctx.shadowColor='#ff8640';ctx.shadowBlur=13;polygon(ctx,silhouette);ctx.stroke();
    ctx.restore();
    // Meltwater descends independently of fan rotation, then fades before image edge.
    const dripSites=[84,151,226,307,390,468,513];
    dripSites.forEach((x,i)=>{
      const cycle=760+(i%3)*160,p=((time+137*i)%cycle)/cycle;
      const start=850+(i%2)*5;let y=start+80*p*p;
      droplet(ctx,x+Math.sin(i*1.6+p*3)*1.5,y,3.5+(i%3)*.65,Math.min(1,p*9)*(1-Math.pow(p,4)));
    });
  }
  const OFF={source:false,heating:false,dhw:false,pump:false,defrost:false};
  class IgluEffects{
    constructor(canvas){
      this.canvas=canvas;canvas.width=W;canvas.height=H;
      this.ctx=canvas.getContext('2d');this.state=Object.assign({},OFF);this.raf=0;this.epoch=null;this.last=-1e9;this.speed={source:1,heating:1,dhw:1};this.ph={source:0,heating:0,dhw:0};this.ang=0;
      this.tick=(time)=>{this.raf=0;if(this.epoch===null)this.epoch=time;if(time-this.last>=33){const dt=Math.min(100,time-this.last);this.last=time;const sp=this.speed;for(const g of ['source','heating','dhw'])this.ph[g]+=dt*0.09*(this.state[g]?sp[g]:0);this.ang+=dt*0.006*(this.state.pump?sp.heating:0);this.draw(time-this.epoch);}if(this.active())this.raf=requestAnimationFrame(this.tick);};
    }
    /* Travel speed of the flow dots per group, 0..1 (1 = full speed). Below 10 % a running flow still moves slowly. */
    setSpeed(next){for(const k of ['source','heating','dhw'])if(next&&typeof next[k]==='number')this.speed[k]=Math.max(0.1,Math.min(1,next[k]));}
    active(){return Object.values(this.state).some(Boolean);}
    setState(next){for(const k of Object.keys(this.state))if(Object.prototype.hasOwnProperty.call(next,k))this.state[k]=Boolean(next[k]);
      if(this.active()){if(!this.raf){this.epoch=null;this.raf=requestAnimationFrame(this.tick);}}
      else {if(this.raf)cancelAnimationFrame(this.raf);this.raf=0;this.epoch=null;this.draw(0);}
    }
    draw(time){const c=this.ctx;c.clearRect(0,0,W,H);if(this.state.defrost)defrost(c,time);if(this.state.source||this.state.heating||this.state.dhw)flow(c,time,this.state,this.ph);if(this.state.pump)pump(c,time,this.ang);if(this.state.dhw)tap(c,time);}
    destroy(){if(this.raf)cancelAnimationFrame(this.raf);this.raf=0;this.state=Object.assign({},OFF);this.draw(0);}
  }
  IgluEffects.paths=paths;
  root.IgluEffects=IgluEffects;
  if(typeof module!=='undefined'&&module.exports)module.exports=IgluEffects;
})(typeof globalThis!=='undefined'?globalThis:this);
