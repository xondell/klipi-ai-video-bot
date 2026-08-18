from dataclasses import dataclass
from app.config.pricing import PRICING_SNAPSHOT_DATE, VIDEO_PRICE_PER_SECOND_USD
from app.video.timeline import provider_request_durations

@dataclass(slots=True)
class CostEstimate:
    generated_seconds: float
    usd: float
    pricing_snapshot_date: str = PRICING_SNAPSHOT_DATE

class CostEstimator:
    @staticmethod
    def _use_video(idx: int, total: int, mode: str) -> bool:
        if mode == "full_ai": return True
        if mode in {"standard", "local_free"}: return (idx % 6) != 5
        if mode == "local_economy":
            target=min(20,total)
            if total <= target: return True
            if target <= 1: return idx == 0
            selected={round(i*(total-1)/(target-1)) for i in range(target)}
            return idx in selected
        return idx in {0, total - 1} or idx % 2 == 0

    def _price(self, model: str, seconds: float) -> CostEstimate:
        price=VIDEO_PRICE_PER_SECOND_USD.get(model)
        if price is None: raise ValueError(f"No pricing configured for {model}")
        seconds=round(seconds,2)
        return CostEstimate(seconds,round(seconds*price,2))

    def estimate(self, model: str, total_duration: float, mode: str = "standard") -> CostEstimate:
        # Fallback when no storyboard exists yet. The storyboard-aware method below is exact for this app's scene plan.
        ratio={"economy":0.45,"local_economy":0.35,"local_free":0.85,"standard":0.85,"full_ai":1.0}.get(mode,0.85)
        return self._price(model,total_duration*ratio)

    def estimate_scenes(self, model: str, scene_durations: list[float], mode: str="standard") -> CostEstimate:
        total=len(scene_durations); billed=0.0
        for i,duration in enumerate(scene_durations):
            if not self._use_video(i,total,mode): continue
            billed += sum(provider_request_durations(model,duration))
        return self._price(model,billed)
