"""Re-evaluate saved pixel policies and save real trajectories and GIFs."""
from pathlib import Path
import argparse,json
import numpy as np
from PIL import Image,ImageDraw
import torch
from .dqn import DQN
from .double_dqn import DoubleDQN
from .pixel_env import PixelStereoMadness

BASE=Path(__file__).resolve().parent

def make_storyboard(gif_path):
    gif_path=Path(gif_path)
    with Image.open(gif_path) as source:
        indices=np.linspace(0,source.n_frames-1,4,dtype=int)
        board=Image.new('RGB',(680,170),'white')
        for column,index in enumerate(indices):
            source.seek(int(index))
            frame=source.convert('RGB').resize((168,168),Image.Resampling.NEAREST)
            board.paste(frame,(column*170+1,1))
    board.save(gif_path.with_suffix('.png'))

def random_baseline(destination=None):
    env=PixelStereoMadness();episodes=[]
    try:
        for seed in range(20):
            rng=np.random.default_rng(seed);env.reset();total=0
            while True:
                _,reward,terminated,truncated,info=env.step(int(rng.integers(2)))
                total+=reward
                if terminated or truncated:break
            episodes.append(dict(action_seed=seed,episode_return=total,progress=info['progress']))
    finally:env.close()
    result=dict(policy='uniform random actions',episodes=episodes,
        return_mean=float(np.mean([e['episode_return'] for e in episodes])),
        progress_mean=float(np.mean([e['progress'] for e in episodes])))
    destination=Path(destination or BASE/'results/random_baseline.json')
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def record(checkpoint,destination):
    checkpoint=Path(checkpoint);destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    data=torch.load(checkpoint,map_location='cpu',weights_only=True)
    torch.set_num_threads(2)
    agent=(DQN if data['algorithm']=='dqn' else DoubleDQN)('cpu')
    agent.online.load_state_dict(data['online']);agent.online.eval()
    env=PixelStereoMadness(data['config']['action_repeat'])
    images=[];actions=[];rewards=[]
    try:
        obs,_=env.reset();images.append(Image.fromarray(env.render()).resize((336,336),Image.Resampling.NEAREST))
        while True:
            action=agent.act(obs);actions.append(action)
            obs,reward,terminated,truncated,info=env.step(action);rewards.append(reward)
            if len(actions)%2==0 or terminated or truncated:
                img=Image.fromarray(env.render()).resize((336,336),Image.Resampling.NEAREST)
                ImageDraw.Draw(img).text((8,8),f"{data['algorithm']} seed={data['seed']} | {info['progress']:.1%}",fill='white')
                images.append(img)
            if terminated or truncated:break
    finally:env.close()
    name=f"{data['algorithm']}_seed{data['seed']}_{checkpoint.stem}"
    images[0].save(destination/f'{name}.gif',save_all=True,append_images=images[1:],duration=67,loop=0)
    make_storyboard(destination/f'{name}.gif')
    result=dict(algorithm=data['algorithm'],seed=data['seed'],checkpoint=checkpoint.name,
                checkpoint_training_step=data['step'],episode_return=sum(rewards),steps=len(actions),
                actions=actions,rewards=rewards,**info)
    (destination/f'{name}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(name,round(result['episode_return'],4),round(info['progress'],4))
    return destination/f'{name}.gif',result

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--results',type=Path,default=BASE/'results')
    parser.add_argument('--output',type=Path,default=BASE/'videos')
    args=parser.parse_args()
    random_baseline(args.results/'random_baseline.json')
    for path in sorted(args.results.glob('*/final.pt')):record(path,args.output)
    for algorithm in ['dqn','double_dqn']:
        paths=list(args.results.glob(f'{algorithm}_seed*/best.pt'))
        if paths:
            best=max(paths,key=lambda p:json.loads((p.parent/'summary.json').read_text())['best_evaluation_return'])
            record(best,args.output)

if __name__=='__main__':main()
