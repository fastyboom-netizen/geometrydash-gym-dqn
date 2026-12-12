import readline from 'node:readline';
import {Simulator} from './sim.mjs';
const env=new Simulator();
for await(const line of readline.createInterface({input:process.stdin})){
 try{const input=JSON.parse(line);let result;
  if(input.command==='reset')result={observation:env.reset(),info:{progress:0,is_success:false,outcome:'playing'}};
  else if(input.command==='step')result=env.step(input.action);
  else if(input.command==='close')break;
  else throw new Error('Unknown command');
  process.stdout.write(JSON.stringify(result)+'\n');
 }catch(e){process.stdout.write(JSON.stringify({error:e.message})+'\n');}
}
