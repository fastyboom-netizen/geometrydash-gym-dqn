"""Double DQN separates action selection from target evaluation.

van Hasselt et al., https://arxiv.org/abs/1509.06461
"""
import torch
from .dqn import DQN

class DoubleDQN(DQN):
    name='double_dqn'
    @torch.no_grad()
    def next_values(self,next_pixels):
        actions=self.online(next_pixels).argmax(1,keepdim=True)
        return self.target(next_pixels).gather(1,actions).squeeze(1)
