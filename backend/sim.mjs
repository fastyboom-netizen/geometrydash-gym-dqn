import fs from 'node:fs';
import {parseLevel, getObjectDefinition} from './level_loader.mjs';
import {CubePlayer} from './cube_player.mjs';

export class Level {
 constructor(){
  const data=parseLevel(fs.readFileSync(new URL('../game/assets/1.txt',import.meta.url),'utf8'));
  this.objects=[];this.sections=[];this.finish=Infinity;
  for(const o of data.objects){
   const def=getObjectDefinition(o.id); if(!def)continue;
   const x=2*o.x,y=2*o.y;let type,w,h;
   if(def.type==='solid'){type='solid';w=60*def.gridW;h=60*def.gridH;}
   else if(def.type==='hazard'){type='hazard';w=def.spriteW*def.hitboxScaleX*2;h=def.spriteH*def.hitboxScaleY*2;}
   else if(o.id===13){type='portal_fly';w=90;h=60*def.gridH;this.finish=Math.min(this.finish,x-75);}
   else continue;
   if(w>0&&h>0)this.objects.push({id:this.objects.length,type,x,y,w,h,activated:false});
  }
  this.objects=this.objects.filter(o=>o.x<=this.finish+75);
  this.objects.forEach((o,i)=>{o.id=i;const index=Math.max(0,Math.floor(o.x/400));(this.sections[index]??=[]).push(o);});
  this.buffer=[];
 }
 near(x){const sec=Math.max(0,Math.floor(x/400));this.buffer.length=0;
  for(let i=Math.max(0,sec-1);i<=sec+1;i++)for(const o of this.sections[i]??[])this.buffer.push(o);
  return this.buffer;
 }
}

export class Simulator {
 constructor(){this.level=new Level();this.player=new CubePlayer(this.level);this.reset();}
 reset(){this.player.reset();for(const o of this.level.objects)o.activated=false;this.ticks=0;return this.obs();}
 obs(){const c=this.player,p=c.p;return [c._scene._playerWorldX/60,(p.y-30)/60,p.yVelocity,Number(p.onGround),Number(p.canJump),Number(p.isJumping),this.ticks,c._lastLandObject?.id??-1,c._lastXOffset/60,p.isDead?1:c.success?2:0];}
 step(action){const c=this.player,p=c.p;if(p.isDead||c.success)throw new Error('Episode ended');
  const oldX=c._scene._playerWorldX;p.upKeyDown=Boolean(action);
  for(let k=0;k<4;k++){
   p.lastY=p.y;c.updateJump(.25*.9);p.y+=p.yVelocity*.25*.9;
   c.checkCollisions(c._scene._playerWorldX-419);
   c._scene._playerWorldX+=.25*11.540004*.9;
   if(p.isDead||c.success)break;
  }
  this.ticks++;const terminated=p.isDead||c.success;
  const truncated=!terminated&&this.ticks>=1800;
  const reward=(c._scene._playerWorldX-oldX)/this.level.finish+(p.isDead?-1:c.success?1:0);
  return {observation:this.obs(),reward,terminated,truncated,info:{progress:Math.min(1,c._scene._playerWorldX/this.level.finish),is_success:c.success,outcome:p.isDead?'death':c.success?'success':'playing'}};
 }
 key(){const c=this.player,p=c.p;return [this.ticks,Math.round(c._scene._playerWorldX*10),Math.round(p.y*10),Math.round(p.yVelocity*100),Number(p.onGround),Number(p.canJump),Number(p.isJumping),c._lastLandObject?.id??-1,Math.round(c._lastXOffset*10)].join(',');}
}
