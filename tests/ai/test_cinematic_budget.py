import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.ledger import Ceilings, Ledger
from experiments.creative_direction import offline


def authorization(i):
    return SpendAuthorization(scope="cinematic_upgrade",approval_id=f"cinema_{i}",
                              request_digest="a"*64,max_request_nanos=30_000_000)


def test_cinematic_cap_is_cumulative_and_keeps_uncertain_holds(tmp_path):
    ledger = Ledger(tmp_path/"ledger.db")
    def reserve(i):
        try:
            return ledger.reserve(30_000_000,"gpt-6-luna",authorization(i))
        except AIError as exc:
            assert exc.code == "budget_exhausted"
            return None
    with ThreadPoolExecutor(max_workers=8) as pool:
        tokens = [t for t in pool.map(reserve,range(8)) if t]
    assert len(tokens) == 3
    ledger.uncertain(tokens[0])
    with pytest.raises(AIError,match="budget_exhausted"):
        ledger.reserve(30_000_000,"gpt-6-luna",authorization(20))
    with pytest.raises(ValueError):
        Ceilings(cinematic_upgrade=100_000_001)


def test_offline_advice_is_typed_and_preserves_motion():
    result = asyncio.run(offline())
    assert result["mode"] == "synthetic_fixture_not_live_ai"
    assert result["same_verified_motion"] and result["object_ids_preserved"]
    assert result["camera_changed"]
