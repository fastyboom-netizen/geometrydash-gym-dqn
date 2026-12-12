"""Gymnasium wrapper around the ready game's extracted deterministic cube engine."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import gymnasium as gym
from gymnasium import spaces
import numpy as np

ROOT=Path(__file__).resolve().parent


def find_node():
    candidate=shutil.which('node')
    if candidate:return candidate
    bundled=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
    if bundled.exists():return str(bundled)
    raise RuntimeError('Install Node.js 18+ to run the ready-game backend.')


class StereoMadnessEnv(gym.Env):
    metadata={'render_modes':[]}
    def __init__(self, observation_mode='state'):
        if observation_mode not in ('state','partial'):
            raise ValueError('observation_mode must be state or partial')
        self.observation_mode=observation_mode
        self.action_space=spaces.Discrete(2)
        self.observation_space=spaces.Box(
            low=np.array([-10,-10,-35,0,0,0,0,-1,-1000,0],dtype=np.float64),
            high=np.array([300,30,35,1,1,1,1800,1000,1000,2],dtype=np.float64),dtype=np.float64)
        if observation_mode=='partial':
            self.observation_space=spaces.Box(np.array([-10,0],dtype=np.float64),np.array([30,1],dtype=np.float64),dtype=np.float64)
        self.process=None
        self.ended=True

    def _request(self,data):
        if self.process is None:
            self.process=subprocess.Popen([find_node(),str(ROOT/'backend/server.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.process.stdin.write(json.dumps(data)+'\n');self.process.stdin.flush()
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Game backend stopped unexpectedly')
        result=json.loads(line)
        if 'error' in result:raise RuntimeError(result['error'])
        return result

    def _observation(self,raw):
        return np.array(raw if self.observation_mode=='state' else [raw[1],raw[3]],dtype=np.float64)

    def reset(self,*,seed=None,options=None):
        super().reset(seed=seed)
        r=self._request({'command':'reset'});self.ended=False
        return self._observation(r['observation']),r['info']

    def step(self,action):
        if self.ended:raise RuntimeError('Call reset() before step().')
        if not self.action_space.contains(action):raise ValueError('Invalid action')
        r=self._request({'command':'step','action':int(action)})
        self.ended=r['terminated'] or r['truncated']
        return self._observation(r['observation']),float(r['reward']),bool(r['terminated']),bool(r['truncated']),r['info']

    def close(self):
        if self.process is not None:
            self.process.stdin.write('{"command":"close"}\n');self.process.stdin.flush()
            try:self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:self.process.terminate();self.process.wait(timeout=3)
            self.process.stdin.close();self.process.stdout.close();self.process=None


if 'StereoMadnessReady-v0' not in gym.envs.registry:
    gym.register('StereoMadnessReady-v0',entry_point='gym_env:StereoMadnessEnv')
