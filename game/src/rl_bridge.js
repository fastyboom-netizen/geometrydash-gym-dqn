// Local learning replay controls. Gameplay artwork and rendering stay in gdweb.
export function installLearningBridge(game){
 window.gdGame=game;
 const url=new URL(location.href),manual=url.searchParams.has('capture');
 let scene,originalUpdate,replay=null,index=0,stopped=false;
 const timer=setInterval(()=>{
  scene=game.scene.getScene('GameScene');
  if(!scene?._player||!scene._level)return;
  clearInterval(timer);originalUpdate=scene.update.bind(scene);
  scene.update=function(time,delta){
   if(window.rl?.mode==='capture')return;
   if(replay){
    if(stopped)return;
    step(replay.actions[index++]??0);
    if(scene._state.isDead||scene._state.isFlying||index>=replay.actions.length)stopped=true;
    document.querySelector('#status').textContent=`Эпизод ${replay.episode??'итог'} · ${Math.min(100,scene._playerWorldX/15915*100).toFixed(1)}% участка${stopped?' · попытка завершена':''}`;
    return;
   }
   originalUpdate(time,delta);
  };
  // Phaser caches the scene callback when booting; replace that callback too.
  scene.sys.sceneUpdate=scene.update;
  function reset(){
   if(scene._menuActive)scene._startGame();
   scene._restartLevel();scene._slideIn=false;scene._playerWorldX=0;scene._deltaBuffer=0;
   scene._state.reset();scene._cameraX=-419;scene._prevCameraX=-419;scene._cameraY=0;
   stopped=false;index=0;
  }
  function step(action){
   scene._state.upKeyDown=Boolean(action);
   originalUpdate(0,1000/60);
   return {x:scene._playerWorldX/60,y:(scene._state.y-30)/60,vy:scene._state.yVelocity,
     onGround:scene._state.onGround,canJump:scene._state.canJump,isJumping:scene._state.isJumping,
     dead:scene._state.isDead,success:scene._state.isFlying};
  }
  window.rl={mode:manual?'capture':'play',reset,step,scene,
   async loadStage(stage){replay=stage;reset();this.mode='play';return stage;},
   async captureStage(stage){replay=null;reset();this.mode='capture';return stage;},
   play(){replay=null;this.mode='play';reset();document.querySelector('#status').textContent='Ручная игра · пробел или мышь';},
   state(){return {x:scene._playerWorldX/60,y:(scene._state.y-30)/60,vy:scene._state.yVelocity,dead:scene._state.isDead};}
  };
  if(manual){reset();return;}
  document.querySelector('#play').onclick=()=>window.rl.play();
  fetch('learning/stages.json').then(r=>r.json()).then(stages=>{
   const select=document.querySelector('#stage');
   for(const [i,s] of stages.entries()){const option=document.createElement('option');option.value=i;option.textContent=`Эпизод ${s.episode} — ${(s.progress*100).toFixed(1)}%`;select.append(option);}
   const load=()=>window.rl.loadStage(stages[Number(select.value)]);
   select.onchange=load;document.querySelector('#watch').onclick=load;
  });
 },100);
}
