"""RIFT-135 Stage38: conservative, dependency-free offline policy admission checks.

No simulated execution may count as verified market evidence.
"""
import json
import math
from collections import Counter
from datetime import datetime

ACTIONS = {-1, 0, 1}
REQUIRED = {'episode_id', 'step', 'decision_at', 'observation_cutoff', 'action',
            'behavior_prob', 'reward_net', 'terminated', 'data_origin', 'split'}


def _timestamp(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None or d.utcoffset() is None:
        raise ValueError('timezone_required')
    return d


def validate_trajectories(records):
    """Admission gate; values must be immutable capture data, not derived hindsight."""
    if not records:
        raise ValueError('empty_dataset')
    grouped = {}
    for r in records:
        missing = REQUIRED - r.keys()
        if missing:
            raise ValueError('missing:' + ','.join(sorted(missing)))
        if r['data_origin'] not in ('verified_forward_capture', 'synthetic_test'):
            raise ValueError('unsupported_origin')
        if r['split'] not in ('train', 'validation', 'test'):
            raise ValueError('split')
        if type(r['step']) is not int or r['step'] < 0 or r['action'] not in ACTIONS:
            raise ValueError('invalid_step_or_action')
        if not math.isfinite(float(r['reward_net'])):
            raise ValueError('nonfinite_reward')
        if not 0 < float(r['behavior_prob']) <= 1:
            raise ValueError('invalid_propensity')
        if type(r['terminated']) is not bool:
            raise ValueError('terminated_bool')
        if _timestamp(r['observation_cutoff']) > _timestamp(r['decision_at']):
            raise ValueError('lookahead')
        grouped.setdefault(r['episode_id'], []).append(r)
    for k, rows in grouped.items():
        rows.sort(key=lambda x: x['step'])
        if [x['step'] for x in rows] != list(range(len(rows))):
            raise ValueError('noncontiguous_steps:' + str(k))
        if sum(bool(x['terminated']) for x in rows) != 1 or not rows[-1]['terminated']:
            raise ValueError('episode_termination:' + str(k))
        if len({x['split'] for x in rows}) != 1:
            raise ValueError('split_contamination')
        if len({x['data_origin'] for x in rows}) != 1:
            raise ValueError('mixed_origin')
        if any(_timestamp(rows[i]['decision_at']) >= _timestamp(rows[i+1]['decision_at'])
               for i in range(len(rows)-1)):
            raise ValueError('nonmonotonic_time')
    return {'episodes': len(grouped), 'transitions': len(records),
            'origins': dict(Counter(r['data_origin'] for r in records)),
            'splits': dict(Counter(r['split'] for r in records))}


def assess_policy(records, target_action_fn, min_ess=30, min_coverage=0.95):
    """Conservative diagnostic only. Never interprets estimates as tradable alpha.

    Target is a deterministic mapping from an observation's non-outcome fields to action.
    Logged data contain only chosen-action propensity, so no doubly robust estimator
    or reliable counterfactual price impact estimate is possible from this schema.
    """
    summary = validate_trajectories(records)
    if any(r['data_origin'] != 'verified_forward_capture' for r in records):
        return dict(summary, status='BLOCKED_SYNTHETIC_OR_UNVERIFIED', evidence='none')
    if any(r['split'] != 'test' for r in records):
        return dict(summary, status='BLOCKED_NOT_SEALED_TEST', evidence='none')
    weights, rewards = [], []
    for r in records:
        forbidden = {'reward_net', 'terminated', 'behavior_prob'}
        observation = {k: v for k, v in r.items() if k not in forbidden}
        target = target_action_fn(observation)
        if target not in ACTIONS:
            raise ValueError('target_action')
        w = (1 / float(r['behavior_prob'])) if target == r['action'] else 0.0
        weights.append(w)
        rewards.append(float(r['reward_net']))
    positive = sum(w > 0 for w in weights)
    coverage = positive / len(records)
    ess = sum(weights)**2 / sum(w*w for w in weights) if any(weights) else 0.0
    if coverage < min_coverage or ess < min_ess:
        return dict(summary, status='BLOCKED_LACK_OF_SUPPORT', coverage=coverage,
                    ess=ess, evidence='insufficient')
    # Not a valid sequential-trajectory OPE: explicitly return no policy-value estimate.
    return dict(summary, status='OPE_REQUIRES_SEQUENTIAL_ESTIMATOR_AND_VALID_BEHAVIOR_POLICY',
                coverage=coverage, ess=ess, evidence='insufficient')


def load_jsonl(path):
    with open(path, encoding='utf8') as f:
        return [json.loads(line) for line in f if line.strip()]
