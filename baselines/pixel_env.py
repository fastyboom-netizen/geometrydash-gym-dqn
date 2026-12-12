"""HW1 physics with a lightweight raster view, not a vector observation.

The renderer alone reads the engine state. The policy receives four uint8
images, with no HUD, coordinates, progress, velocity, clock or action mask.
The clean geometric view intentionally omits the original game's decorations.
"""
from collections import deque
from pathlib import Path
import json
import shutil
import subprocess
import gymnasium as gym
from gymnasium import spaces
import numpy as np
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]

def find_node():
    node=shutil.which('node')
    if node:return node
    fallback=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
    if fallback.exists():return str(fallback)
    raise RuntimeError('Install Node.js 18+')

class PixelStereoMadness(gym.Env):
    metadata={'render_modes':['rgb_array'],'render_fps':30}
    def __init__(self,repeat=2,render_mode=None):
        self.repeat=repeat;self.render_mode=render_mode
        self.action_space=spaces.Discrete(2)
        self.observation_space=spaces.Box(0,255,(4,84,84),dtype=np.uint8)
        self.process=subprocess.Popen([find_node(),str(ROOT/'baselines/pixel_server.mjs')],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8',
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        level=self._request({'command':'describe'});self.finish=level['finish']
        self.scale=84/600;self.floor=76;self.margin=600
        self.world=Image.new('L',(int((self.finish+1800)*self.scale),84),18)
        draw=ImageDraw.Draw(self.world)
        draw.rectangle((0,self.floor,self.world.width,83),fill=65)
        draw.line((0,self.floor,self.world.width,self.floor),fill=140)
        for obj in level['objects']:
            x=(obj['x']+self.margin)*self.scale;y=self.floor-obj['y']*self.scale
            w=obj['w']*self.scale/2;h=obj['h']*self.scale/2
            box=(x-w,y-h,x+w,y+h)
            if obj['type']=='solid':draw.rectangle(box,fill=135,outline=220)
            elif obj['type']=='hazard':
                # Render the exact collision bounds, so every deadly pixel is visible.
                draw.rectangle(box,fill=240)
            else:draw.ellipse(box,outline=195,width=2)
        self.frames=deque(maxlen=4);self.ended=True;self._raw=None

    def _request(self,q):
        self.process.stdin.write(json.dumps(q)+'\n');self.process.stdin.flush()
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Physics backend exited')
        result=json.loads(line)
        if 'error' in result:raise RuntimeError(result['error'])
        return result

    def _frame(self):
        x=self._raw[0]*60;y=self._raw[1]*60+30
        left=round((x-120+self.margin)*self.scale)
        image=self.world.crop((left,0,left+84,84))
        draw=ImageDraw.Draw(image)
        cx=(x+self.margin)*self.scale-left;cy=self.floor-y*self.scale
        radius=30*self.scale
        draw.rectangle((cx-radius,cy-radius,cx+radius,cy+radius),fill=255,outline=90)
        draw.rectangle((cx-1,cy-1,cx+1,cy+1),fill=30)
        return np.asarray(image,dtype=np.uint8).copy()

    def reset(self,*,seed=None,options=None):
        super().reset(seed=seed)
        r=self._request({'command':'reset'});self._raw=r['observation'];self.ended=False
        frame=self._frame();self.frames.clear();self.frames.extend([frame]*4)
        return np.stack(self.frames),r['info']

    def step(self,action):
        if self.ended:raise RuntimeError('Call reset before step')
        if not self.action_space.contains(action):raise ValueError('Invalid action')
        r=self._request({'command':'step','action':int(action),'repeat':self.repeat})
        self._raw=r['observation'];self.frames.append(self._frame())
        self.ended=r['terminated'] or r['truncated']
        return np.stack(self.frames),r['reward'],r['terminated'],r['truncated'],r['info']

    def render(self):
        gray=self.frames[-1]
        return np.repeat(gray[:,:,None],3,axis=2)

    def close(self):
        if self.process is not None:
            try:
                self.process.stdin.write('{"command":"close"}\n');self.process.stdin.flush()
                self.process.wait(timeout=3)
            except (OSError,subprocess.TimeoutExpired):
                self.process.terminate();self.process.wait(timeout=3)
            finally:
                self.process.stdin.close();self.process.stdout.close();self.process=None

gym.register('StereoMadnessPixels-v0',entry_point='baselines.pixel_env:PixelStereoMadness')
