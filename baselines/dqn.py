"""DQN: CNN, uniform replay, epsilon-greedy exploration and a target network.

No ready-made RL algorithms are imported. See DoubleDQN for the only
algorithmic difference between the paired experiments.
"""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

class QNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers=nn.Sequential(
            nn.Conv2d(4,16,8,4),nn.ReLU(),
            nn.Conv2d(16,32,4,2),nn.ReLU(),
            nn.Conv2d(32,32,3,1),nn.ReLU(),nn.Flatten(),
            nn.Linear(32*7*7,256),nn.ReLU(),nn.Linear(256,2))
    def forward(self,pixels):return self.layers(pixels.float()/255.)

class ReplayBuffer:
    """Store uint8 stacks, never normalized float images (bounded RAM)."""
    def __init__(self,capacity,seed):
        self.capacity=capacity;self.size=0;self.position=0
        self.observations=np.empty((capacity,4,84,84),dtype=np.uint8)
        self.next_observations=np.empty_like(self.observations)
        self.actions=np.empty(capacity,dtype=np.int64)
        self.rewards=np.empty(capacity,dtype=np.float32)
        self.terminals=np.empty(capacity,dtype=np.float32)
        self.rng=np.random.default_rng(seed)
    def add(self,obs,action,reward,next_obs,terminated):
        i=self.position
        self.observations[i]=obs;self.next_observations[i]=next_obs
        self.actions[i]=action;self.rewards[i]=reward;self.terminals[i]=terminated
        self.position=(i+1)%self.capacity;self.size=min(self.size+1,self.capacity)
    def sample(self,batch_size,device):
        ids=self.rng.integers(self.size,size=batch_size)
        return tuple(torch.as_tensor(a[ids],device=device) for a in
            (self.observations,self.actions,self.rewards,self.next_observations,self.terminals))

class DQN:
    name='dqn'
    def __init__(self,device='cpu',lr=1e-4,gamma=.99):
        self.device=torch.device(device);self.gamma=gamma
        self.online=QNetwork().to(self.device)
        self.target=QNetwork().to(self.device)
        self.target.load_state_dict(self.online.state_dict());self.target.eval()
        self.optimizer=torch.optim.Adam(self.online.parameters(),lr=lr)
    @torch.no_grad()
    def act(self,pixels):
        return int(self.online(torch.as_tensor(pixels[None],device=self.device)).argmax(1).item())
    @torch.no_grad()
    def next_values(self,next_pixels):
        return self.target(next_pixels).max(1).values
    def update(self,batch):
        obs,actions,rewards,next_obs,terminals=batch
        with torch.no_grad():target=rewards+self.gamma*(1-terminals)*self.next_values(next_obs)
        predicted=self.online(obs).gather(1,actions[:,None]).squeeze(1)
        loss=F.smooth_l1_loss(predicted,target)
        self.optimizer.zero_grad(set_to_none=True);loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(),10.)
        self.optimizer.step()
        return float(loss.detach())
    def sync(self):self.target.load_state_dict(self.online.state_dict())
