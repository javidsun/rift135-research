"""Run only reviewed data-free tests; never invoke market ingestion or training."""
import os,sys
from pathlib import Path
import pytest
root=Path(__file__).resolve().parents[1]
os.chdir(root)
os.environ['OMP_NUM_THREADS']='1'
os.environ['OPENBLAS_NUM_THREADS']='1'
class NoNetwork:
    def pytest_collection_modifyitems(self, items):
        blocked_stage40 = {'test_future_perturbation_cannot_change_features','test_target_independent_reconstruction','test_purging','test_no_disallowed_data','test_calendar_early_close','test_reproducibility_and_shadow_registry','test_prediction_matrix_and_ensemble','test_calibration_parameters_reproducible'}
        for item in items:
            if 'STAGE40/test_stage40.py' in str(item.path) and item.name.split('[')[0] in blocked_stage40:
                item.add_marker(pytest.mark.skip(reason='BLOCKED: market dataset/checkpoint/registry omitted from source-only migration; not a reproduction claim'))
            if item.path.name == 'test_g2_execution_target.py' and item.name not in {'test_dates_mismatch_fail_closed','test_dividend_missing_or_invalid_is_rejected'} and not (root/'legacy/configs/feature_catalog.yml').exists():
                # Every test except the input alignment and dividend guards requires the missing catalog.
                item.add_marker(pytest.mark.skip(reason='BLOCKED: legacy/configs/feature_catalog.yml absent from attachment; original failed run retained'))
    @pytest.fixture(autouse=True)
    def deny_network(self,monkeypatch):
        import socket
        def blocked(*args,**kwargs):raise RuntimeError('Network disabled in source unit tests')
        monkeypatch.setattr(socket.socket,'connect',blocked)
        monkeypatch.setattr(socket,'create_connection',blocked)
if (root/'legacy/src/nasdaq_ai').exists():
    sys.path[:0]=[str(root/'legacy/src'),str(root/'legacy'),str(root/'legacy/sun_stage40')]
    # Historical test imports architecture_contract, but the exported implementation
    # is named architecture_contract_v19.py. Alias only within this test process.
    from nasdaq_ai import architecture_contract_v19
    sys.modules['architecture_contract']=architecture_contract_v19
    names=['quality','regimes','architecture_contract_v19','g3_metrics','dual_source_backtest','g2_execution_target','real_e2e_ledger','aeft_formula']
    args=['legacy/tests/test_'+n+'.py' for n in names]+['legacy/sun_stage40/test_shadow_bridge.py','tests/test_shadow_safety.py']
else:
    for stage in ['STAGE40','STAGE37','STAGE38']:sys.path.insert(0,str(root/'legacy/02_CODE'/stage))
    args=['legacy/02_CODE/STAGE40/test_stage40.py','legacy/02_CODE/STAGE37/test_forward_gate.py','legacy/02_CODE/STAGE38/test_offline_rl_gate.py']
raise SystemExit(pytest.main(['-q',*args],plugins=[NoNetwork()]))
