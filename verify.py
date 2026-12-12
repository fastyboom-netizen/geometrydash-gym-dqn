from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent
fallback=ROOT.parent/'stereo_madness_gym/.deps'
if fallback.exists():sys.path.insert(0,str(fallback))
import gymnasium as gym
import numpy as np
from gymnasium.utils.env_checker import check_env
from gym_env import StereoMadnessEnv

env=gym.make('StereoMadnessReady-v0').unwrapped;check_env(env)
partial=gym.make('StereoMadnessReady-v0',observation_mode='partial').unwrapped;check_env(partial)
partial.close()
policy=json.loads((ROOT/'results/final_policy.json').read_text())
table=dict(policy['table'])

def key(obs):
    # JS Math.round rounds halves toward positive infinity, unlike Python round.
    def rnd(v):return int(np.floor(v+.5))
    x,y,vy,grounded,can_jump,jumping,ticks,last_id,offset,outcome=obs
    return ','.join(map(str,[int(ticks),rnd(x*600),rnd((y*60+30)*10),rnd(vy*100),int(grounded),int(can_jump),int(jumping),int(last_id),rnd(offset*600)]))

obs,_=env.reset(seed=42);steps=0
while True:
    q=table.get(key(obs),[2,2]);action=int(obs[4] and q[1]>q[0])
    obs,reward,term,trunc,info=env.step(action);steps+=1
    assert env.observation_space.contains(obs)
    if term or trunc:break
assert info['is_success'],info
env.close()
result={'gymnasium_checker':'passed','saved_policy_success':info['is_success'],'steps':steps,'progress':info['progress']}
(ROOT/'gym_validation.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
