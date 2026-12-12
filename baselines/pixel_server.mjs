// Reuse HW1 transitions; expose state only to the renderer, never to the policy.
import readline from 'node:readline';
import {Simulator} from '../backend/sim.mjs';
const sim=new Simulator();
for await (const line of readline.createInterface({input:process.stdin})) {
 try {
  const q=JSON.parse(line); let r;
  if(q.command==='describe')r={objects:sim.level.objects,finish:sim.level.finish};
  else if(q.command==='reset')r={observation:sim.reset(),info:{progress:0,is_success:false}};
  else if(q.command==='step'){
   let reward=0;
   for(let i=0;i<q.repeat;i++){
    r=sim.step(q.action);reward+=r.reward;
    if(r.terminated||r.truncated)break;
   }
   r.reward=reward;
  } else if(q.command==='close')break;
  else throw new Error('Unknown command');
  process.stdout.write(JSON.stringify(r)+'\n');
 }catch(e){process.stdout.write(JSON.stringify({error:e.message})+'\n');}
}
