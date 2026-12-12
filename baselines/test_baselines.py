"""Focused checks of the Bellman targets and the pixel-only environment."""
import unittest
import numpy as np
import torch
from torch import nn
from gymnasium.utils.env_checker import check_env
from gym_env import StereoMadnessEnv
from .dqn import DQN,QNetwork,ReplayBuffer
from .double_dqn import DoubleDQN
from .pixel_env import PixelStereoMadness

class Fixed(nn.Module):
    def __init__(self,values):super().__init__();self.values=values
    def forward(self,x):return torch.tensor(self.values).expand(len(x),-1)

class Tests(unittest.TestCase):
    def test_selection_and_evaluation_are_separate(self):
        # Online prefers action 1; target prefers action 0. DDQN must use 1.
        pixels=torch.zeros((3,4,84,84),dtype=torch.uint8)
        for cls,expected in [(DQN,10.),(DoubleDQN,1.)]:
            agent=cls();agent.online=Fixed([0.,5.]);agent.target=Fixed([10.,1.])
            torch.testing.assert_close(agent.next_values(pixels),torch.full((3,),expected))

    def test_pixels_and_transition_equivalence(self):
        pixel=PixelStereoMadness();vector=StereoMadnessEnv()
        try:
            check_env(pixel,skip_render_check=True)
            obs,_=pixel.reset(seed=17);vector.reset(seed=17)
            self.assertEqual(obs.shape,(4,84,84));self.assertEqual(obs.dtype,np.uint8)
            rng=np.random.default_rng(17)
            for _ in range(150):
                action=int(rng.integers(2));old=obs.copy()
                obs,reward,term,trunc,info=pixel.step(action);expected_reward=0
                for _ in range(2):
                    state,r,t,u,expected_info=vector.step(action);expected_reward+=r
                    if t or u:break
                np.testing.assert_array_equal(pixel._raw,state)
                np.testing.assert_array_equal(obs[:-1],old[1:])
                self.assertAlmostEqual(reward,expected_reward)
                self.assertEqual((term,trunc),(t,u))
                if term or trunc:break
            self.assertEqual(QNetwork()(torch.as_tensor(obs[None])).shape,(1,2))
        finally:pixel.close();vector.close()

    def test_replay_preserves_terminal_flag(self):
        replay=ReplayBuffer(2,0);obs=np.zeros((4,84,84),dtype=np.uint8)
        replay.add(obs,0,1.,obs,True)
        batch=replay.sample(3,'cpu')
        self.assertEqual(batch[0].dtype,torch.uint8)
        torch.testing.assert_close(batch[-1],torch.ones(3))

if __name__=='__main__':unittest.main()
