from app.services.cost_service import CostEstimator

def test_cost_estimator_full_ai():
    e=CostEstimator().estimate("gemini-omni-flash-preview",164,"full_ai")
    assert e.generated_seconds==164
    assert e.usd==16.4

def test_local_video_api_cost_is_zero():
    e = CostEstimator().estimate_scenes("wan21_t2v_1_3b", [2.0] * 30, "local_economy")
    assert e.usd == 0.0
    assert e.generated_seconds == 40.0  # 20 selected local Wan generations × ~2 seconds


def test_local_free_remains_local_and_zero_api_cost():
    e = CostEstimator().estimate_scenes("wan21_t2v_1_3b", [2.0] * 12, "local_free")
    assert e.usd == 0.0
    assert 0 < e.generated_seconds <= 24
