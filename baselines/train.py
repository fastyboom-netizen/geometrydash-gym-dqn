"""Run matched pixel-only experiments, logging every completed episode."""
from pathlib import Path
import argparse
import csv
import json
import platform
import random
import time
import numpy as np
import torch
from .dqn import DQN,ReplayBuffer
from .double_dqn import DoubleDQN
from .pixel_env import PixelStereoMadness

BASE=Path(__file__).resolve().parent
DEFAULTS=dict(steps=100000,learning_starts=2000,batch_size=32,buffer_size=10000,
              train_frequency=4,target_frequency=1000,eval_frequency=5000,
              lr=1e-4,gamma=.99,epsilon_start=1.,epsilon_end=.05,
              exploration_fraction=.6,action_repeat=2)

def evaluation(agent,env):
    obs,_=env.reset();total=0;length=0
    while True:
        obs,reward,terminated,truncated,info=env.step(agent.act(obs))
        total+=reward;length+=1
        if terminated or truncated:return dict(episode_return=total,length=length,**info)

def run(algorithm,seed,config,out,device):
    out.mkdir(parents=True,exist_ok=True)
    if (out/'summary.json').exists():
        saved=json.loads((out/'config.json').read_text())
        if saved['config']!=config:raise ValueError(f'Config differs: {out}')
        print(f'SKIP completed {algorithm} seed={seed}',flush=True);return
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    if torch.cuda.is_available():torch.cuda.manual_seed_all(seed)
    torch.set_num_threads(2)
    torch.backends.cudnn.benchmark=False
    torch.backends.cudnn.deterministic=True
    agent=(DQN if algorithm=='dqn' else DoubleDQN)(device,config['lr'],config['gamma'])
    rng=np.random.default_rng(seed)
    replay=ReplayBuffer(config['buffer_size'],seed+10000)
    env=PixelStereoMadness(config['action_repeat'])
    eval_env=PixelStereoMadness(config['action_repeat'])
    metadata=dict(algorithm=algorithm,seed=seed,config=config,device=str(device),
                  python=platform.python_version(),torch=torch.__version__,
                  gpu=torch.cuda.get_device_name(0) if device=='cuda' else None,
                  observations='uint8 (4,84,84), rasterized collision geometry, no HUD',
                  environment='HW1 first cube section; unchanged transitions and reward')
    (out/'config.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    train_file=(out/'episodes.csv').open('w',newline='',encoding='utf-8')
    eval_file=(out/'evaluations.csv').open('w',newline='',encoding='utf-8')
    loss_file=(out/'losses.csv').open('w',newline='',encoding='utf-8')
    train_writer=csv.DictWriter(train_file,fieldnames=['step','episode','episode_return','length','progress','success','epsilon'])
    eval_writer=csv.DictWriter(eval_file,fieldnames=['step','episode_return','length','progress','is_success'])
    loss_writer=csv.DictWriter(loss_file,fieldnames=['step','huber_loss'])
    for writer in (train_writer,eval_writer,loss_writer):writer.writeheader()
    started=time.perf_counter();best_return=-float('inf');episode=0;ep_return=0;ep_length=0;updates=0
    def save(name,step):
        torch.save(dict(online=agent.online.state_dict(),algorithm=algorithm,seed=seed,
                        step=step,config=config),out/name)
    def evaluate(step):
        nonlocal best_return
        result=evaluation(agent,eval_env)
        row=dict(step=step,**{k:result[k] for k in ['episode_return','length','progress','is_success']})
        eval_writer.writerow(row);eval_file.flush()
        if result['episode_return']>best_return:
            best_return=result['episode_return'];save('best.pt',step)
        elapsed=time.perf_counter()-started
        print(json.dumps(dict(algorithm=algorithm,seed=seed,step=step,
            return_=round(result['episode_return'],4),progress=round(result['progress'],4),
            elapsed_s=round(elapsed,1),steps_per_second=round(step/max(elapsed,1),1))),flush=True)
        return result
    try:
        evaluate(0);obs,_=env.reset(seed=seed)
        for step in range(1,config['steps']+1):
            fraction=min(1.,step/(config['steps']*config['exploration_fraction']))
            epsilon=config['epsilon_start']+fraction*(config['epsilon_end']-config['epsilon_start'])
            action=int(rng.integers(2)) if rng.random()<epsilon else agent.act(obs)
            next_obs,reward,terminated,truncated,info=env.step(action)
            # Bootstrap across external time limits, but never across actual deaths.
            replay.add(obs,action,reward,next_obs,terminated)
            ep_return+=reward;ep_length+=1;obs=next_obs
            if terminated or truncated:
                episode+=1
                train_writer.writerow(dict(step=step,episode=episode,episode_return=ep_return,
                    length=ep_length,progress=info['progress'],success=info['is_success'],epsilon=epsilon))
                if episode%25==0:train_file.flush()
                obs,_=env.reset();ep_return=0;ep_length=0
            if step>=config['learning_starts'] and step%config['train_frequency']==0:
                loss=agent.update(replay.sample(config['batch_size'],agent.device));updates+=1
                if updates%100==0:loss_writer.writerow(dict(step=step,huber_loss=loss));loss_file.flush()
            if step%config['target_frequency']==0:agent.sync()
            if step%config['eval_frequency']==0:final=evaluate(step)
        if config['steps']%config['eval_frequency']:final=evaluate(config['steps'])
        save('final.pt',config['steps'])
        summary=dict(algorithm=algorithm,seed=seed,steps=config['steps'],episodes=episode,
                     updates=updates,seconds=time.perf_counter()-started,
                     final=final,best_evaluation_return=best_return,
                     unfinished_episode_excluded_from_returns=ep_length>0)
        (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    finally:
        train_file.close();eval_file.close();loss_file.close();env.close();eval_env.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--algorithms',nargs='+',choices=['dqn','double_dqn'],default=['dqn','double_dqn'])
    parser.add_argument('--seeds',nargs='+',type=int,default=[0,1,2])
    parser.add_argument('--steps',type=int,default=DEFAULTS['steps'])
    parser.add_argument('--device',choices=['auto','cuda','cpu'],default='auto')
    parser.add_argument('--output',type=Path,default=BASE/'results')
    args=parser.parse_args();config=dict(DEFAULTS,steps=args.steps)
    device=('cuda' if torch.cuda.is_available() else 'cpu') if args.device=='auto' else args.device
    # Interleave paired seeds rather than completing all runs of one method first.
    for seed in args.seeds:
        for algorithm in args.algorithms:run(algorithm,seed,config,args.output/f'{algorithm}_seed{seed}',device)

if __name__=='__main__':main()
