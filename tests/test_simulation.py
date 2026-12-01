import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from engineering_simulation import Assumptions,run,queue_waits
import random

def test_zero_wait_under_no_contention():
    assert queue_waits([0,30,60],1,2,random.Random(1))==[0,0,0]

def test_reproducible_simulation():
    a=Assumptions(visitors=30,trials=6,seed=123)
    assert run(a)==run(a)

def test_wait_not_negative():
    for r in run(Assumptions(visitors=30,trials=6)):
        assert r['baseline_avg_wait_min'] >= 0
        assert r['scenario_avg_wait_min'] >= 0

def test_invalid_assumptions_rejected():
    with pytest.raises(ValueError): run(Assumptions(workers=0))
    with pytest.raises(ValueError): run(Assumptions(preorder_share=1.5))
