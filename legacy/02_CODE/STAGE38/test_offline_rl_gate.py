import unittest
from offline_rl_gate import validate_trajectories, assess_policy


def example(**overrides):
    r = dict(episode_id='paper1',step=0,decision_at='2026-10-30T13:35:00+00:00',
      observation_cutoff='2026-10-30T13:34:00+00:00',action=0,behavior_prob=1.0,
      reward_net=0.0,terminated=True,data_origin='synthetic_test',split='test')
    r.update(overrides)
    return r


class TestAdmission(unittest.TestCase):
    def test_valid_synthetic(self): self.assertEqual(validate_trajectories([example()])['transitions'],1)
    def test_synthetic_never_score(self): self.assertEqual(assess_policy([example()],lambda o:0)['status'],'BLOCKED_SYNTHETIC_OR_UNVERIFIED')
    def test_lookahead(self):
        with self.assertRaisesRegex(ValueError,'lookahead'): validate_trajectories([example(observation_cutoff='2026-10-30T13:36:00Z')])
    def test_naive_time(self):
        with self.assertRaisesRegex(ValueError,'timezone'): validate_trajectories([example(decision_at='2026-10-30T13:35:00')])
    def test_bad_propensity(self):
        with self.assertRaisesRegex(ValueError,'propensity'): validate_trajectories([example(behavior_prob=0)])
    def test_bad_reward(self):
        with self.assertRaisesRegex(ValueError,'nonfinite'): validate_trajectories([example(reward_net=float('nan'))])
    def test_missing(self):
        d=example();del d['split']
        with self.assertRaisesRegex(ValueError,'missing'): validate_trajectories([d])
    def test_invalid_action(self):
        with self.assertRaisesRegex(ValueError,'action'): validate_trajectories([example(action=2)])
    def test_missing_terminal(self):
        with self.assertRaisesRegex(ValueError,'termination'): validate_trajectories([example(terminated=False)])
    def test_mixed_split(self):
        with self.assertRaisesRegex(ValueError,'split_contamination'): validate_trajectories([example(terminated=False),example(step=1,split='train',terminated=True,decision_at='2026-10-30T13:36:00Z')])
    def test_noncontiguous(self):
        with self.assertRaisesRegex(ValueError,'noncontiguous'): validate_trajectories([example(step=1)])
    def test_unverified(self):
        with self.assertRaisesRegex(ValueError,'origin'): validate_trajectories([example(data_origin='historical_assumed')])
    def test_ess_fail(self):
        r=example(data_origin='verified_forward_capture')
        self.assertEqual(assess_policy([r],lambda o:0)['status'],'BLOCKED_LACK_OF_SUPPORT')
    def test_no_sequential_ope_claim(self):
        rs=[example(episode_id=f'e{i}',data_origin='verified_forward_capture') for i in range(35)]
        self.assertEqual(assess_policy(rs,lambda o:0)['status'],'OPE_REQUIRES_SEQUENTIAL_ESTIMATOR_AND_VALID_BEHAVIOR_POLICY')

if __name__=='__main__': unittest.main()
