"""Future financial-text and economic-graph admission; disabled in v0.1 training."""
from datetime import datetime

def timestamp(v):
    d=datetime.fromisoformat(v.replace('Z','+00:00'))
    if d.tzinfo is None:raise ValueError('timezone required')
    return d

def validate_event(e,decision_at):
    required={'event_id','entity_id','document_sha256','source_span','available_at','teacher_model','teacher_prompt_sha256','review_status','event_type','economic_quantity','gold_split'}
    if not required.issubset(e):raise ValueError('missing evidence contract fields')
    if e['review_status']!='HUMAN_VERIFIED':raise ValueError('unreviewed teacher label')
    if len(e['document_sha256'])!=64 or not e['source_span'].strip():raise ValueError('missing source evidence')
    if timestamp(e['available_at'])>timestamp(decision_at):raise ValueError('future event')
    if e['gold_split'] not in ['train','development','test']:raise ValueError('unassigned gold split')
    return True

def validate_graph_edge(e,decision_at):
    required={'source_entity','target_entity','relation_type','source_document_sha256','available_at','valid_from','valid_to','economic_weight','weight_units','review_status'}
    if not required.issubset(e):raise ValueError('incomplete economic edge')
    if e['review_status']!='HUMAN_VERIFIED' or e['economic_weight'] is None or not e['weight_units']:raise ValueError('unverified economics')
    if timestamp(e['available_at'])>timestamp(decision_at) or timestamp(e['valid_from'])>timestamp(decision_at):raise ValueError('future graph')
    if e['valid_to'] is not None and timestamp(decision_at)>=timestamp(e['valid_to']):raise ValueError('expired graph')
    return True

MODULES={'market_encoder':'TRAINED_V0.1','financial_slm':'NOT_TRAINED','llm_teacher':'CONTRACT_ONLY','distillation':'NOT_RUN','event_extractor':'CONTRACT_ONLY','economic_graph':'QUARANTINED','fusion':'MARKET_ONLY','market_feedback':'OFFLINE_MATURED_LABELS_ONLY','rl_policy':'BLOCKED_NO_TRAJECTORIES'}

def admit_modalities(text=None,graph=None):
    if text is not None or graph is not None:raise ValueError('SUN v0.1 is market-only; separate preregistered ablation required')
    return True
