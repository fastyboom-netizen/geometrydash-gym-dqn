// Tabular Q-learning, trained only from step() rewards. No planner or demonstration.
import fs from 'node:fs';
import {Simulator} from './sim.mjs';
const output=new URL('../results/',import.meta.url);fs.mkdirSync(output,{recursive:true});
const budget=Number(process.argv[2]??12000);
const resume=process.argv.includes('--resume');
let seed=42;
function random(){seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;}
const sim=new Simulator(), table=new Map(resume?JSON.parse(fs.readFileSync(new URL('final_policy.json',output))).table:[]);
const alpha=.7,gamma=.9996,optimistic=2;
function values(key){let q=table.get(key);if(!q){q=[optimistic,optimistic];table.set(key,q);}return q;}
function evaluate(){sim.reset();const actions=[],trace=[];
 while(true){const q=table.get(sim.key());const a=sim.player.p.canJump&&q&&q[1]>q[0]?1:0;
  actions.push(a);const r=sim.step(a);trace.push(r.observation);
  if(r.terminated||r.truncated)return {actions,trace,progress:r.info.progress,success:r.info.is_success};
 }
}
let metrics=resume?JSON.parse(fs.readFileSync(new URL('metrics.json',output))):[];
let milestones=resume?JSON.parse(fs.readFileSync(new URL('stages.json',output))):[];
let best=milestones.length?Math.max(...milestones.map(s=>s.progress)):0;
let totalSteps=resume?JSON.parse(fs.readFileSync(new URL('summary.json',output))).total_steps:0,streak=0;
const previousSeconds=resume?JSON.parse(fs.readFileSync(new URL('summary.json',output))).seconds:0;
const baseEpisode=resume?metrics.at(-1).episode:0;
function record(episode,trainingProgress){const run=evaluate();metrics.push({episode,steps:totalSteps,greedy_progress:run.progress,success:run.success,training_progress:trainingProgress});
 if(episode===0||run.progress>best+.08||run.success&&!milestones.some(m=>m.success)){
  const item={episode,progress:run.progress,success:run.success,actions:run.actions,trace:run.trace};milestones.push(item);
  fs.writeFileSync(new URL(`stage_${episode}.json`,output),JSON.stringify(item));best=Math.max(best,run.progress);
 }
 if(episode%2000===0||run.success)console.log(JSON.stringify({episode,steps:totalSteps,greedy_progress:run.progress,states:table.size,success:run.success}));
 return run;
}
if(!resume)record(0,0);
const started=Date.now();
for(let episode=baseEpisode+1;episode<=baseEpisode+budget;episode++){
 sim.reset();let progress=0;
 const epsilon=resume?.002:Math.max(.005,.05*(1-episode/budget));
 while(true){const key=sim.key(),q=values(key),canJump=sim.player.p.canJump;let action=0;
  if(canJump) action=random()<epsilon?Number(random()<.5):q[1]>q[0]?1:0;
  const r=sim.step(action);totalSteps++;progress=r.info.progress;
  const terminal=r.terminated||r.truncated;
  const nextQ=terminal?null:values(sim.key());
  const future=terminal?0:sim.player.p.canJump?Math.max(...nextQ):nextQ[0];
  const target=r.reward+gamma*future;
  q[action]+=alpha*(target-q[action]);
  if(!canJump)q[1]=q[0];
  if(terminal)break;
 }
 if(episode%50===0){const r=record(episode,progress);streak=r.success?streak+1:0;
  if(streak>=(resume?1:3))break;
 }
}
const final=evaluate();
fs.writeFileSync(new URL('final_policy.json',output),JSON.stringify({method:'tabular Q-learning',seed:42,alpha,gamma,table:[...table]}));
fs.writeFileSync(new URL('final_replay.json',output),JSON.stringify(final));
fs.writeFileSync(new URL('metrics.json',output),JSON.stringify(metrics));
fs.writeFileSync(new URL('stages.json',output),JSON.stringify(milestones));
fs.writeFileSync(new URL('summary.json',output),JSON.stringify({method:'tabular Q-learning',seed:42,alpha,gamma,optimistic_initial_value:optimistic,episodes:metrics.at(-1).episode,total_steps:totalSteps,states:table.size,seconds:previousSeconds+(Date.now()-started)/1000,greedy_progress:final.progress,success:final.success,independent_seeds:1},null,2));
console.log('FINAL',JSON.stringify({success:final.success,progress:final.progress,seconds:(Date.now()-started)/1000}));
