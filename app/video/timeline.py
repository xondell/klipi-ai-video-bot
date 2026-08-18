from __future__ import annotations
import math

ASPECT_OUTPUTS = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (720, 720),
    "4:5": (720, 900),
}

def native_aspect_ratio(aspect: str) -> str:
    return "9:16" if aspect in {"9:16", "4:5"} else "16:9"

def output_dimensions(aspect: str) -> tuple[int, int]:
    if aspect not in ASPECT_OUTPUTS:
        raise ValueError(f"Unsupported aspect ratio: {aspect}")
    return ASPECT_OUTPUTS[aspect]

def veo_chunks(target: float) -> list[int]:
    if target <= 4:
        return [4]
    if target <= 6:
        return [6]
    if target <= 8:
        return [8]
    chunks: list[int] = []
    remaining = target
    while remaining > 8:
        if remaining - 8 in (1, 2, 3):
            chunks.append(6)
            remaining -= 6
        else:
            chunks.append(8)
            remaining -= 8
    if remaining <= 4:
        chunks.append(4)
    elif remaining <= 6:
        chunks.append(6)
    else:
        chunks.append(8)
    return chunks

def provider_request_durations(model: str, target: float) -> list[float]:
    if model in {"wan21_t2v_1_3b", "wan21_fun_inp_1_3b"}:
        return [min(float(target), 2.0)]
    if model == "gemini-omni-flash-preview":
        if target < 3:
            return [3.0]
        if target <= 10:
            return [float(target)]
        return [10.0] * int(target // 10) + ([target % 10] if target % 10 else [])
    return [float(x) for x in veo_chunks(target)]

def plan_scene_boundaries(duration: float, scene_duration: str | float, beats: list[float] | None = None) -> list[tuple[float, float]]:
    if duration <= 0:
        return []
    if scene_duration == "auto":
        base = 6.0
        boundaries = [0.0]
        t = base
        beat_list = beats or []
        while t < duration:
            if beat_list:
                candidates = [b for b in beat_list if abs(b - t) <= 0.75 and b > boundaries[-1] + 2.0]
                if candidates:
                    t = min(candidates, key=lambda b: abs(b - t))
            boundaries.append(round(t, 3))
            t += base
        boundaries.append(duration)
    else:
        step = float(scene_duration)
        boundaries = [0.0]
        t = step
        while t < duration:
            boundaries.append(round(t, 3)); t += step
        boundaries.append(duration)
    return [(boundaries[i], boundaries[i+1]) for i in range(len(boundaries)-1)]
