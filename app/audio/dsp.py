from __future__ import annotations
import asyncio, json, math
from pathlib import Path
import numpy as np
from app.domain.schemas import AudioSection, DSPAnalysis

async def ffprobe_audio(path: Path) -> dict:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration,format_name:stream=codec_type,sample_rate", "-of", "json", str(path),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    if proc.returncode:
        raise RuntimeError(f"ffprobe failed: {err.decode(errors='replace')[:500]}")
    return json.loads(out)

def _contiguous_ranges(mask: np.ndarray, times: np.ndarray, min_len: float = 0.5) -> list[tuple[float,float]]:
    ranges=[]; start=None
    for i, flag in enumerate(mask):
        if flag and start is None: start=float(times[i])
        if start is not None and (not flag or i == len(mask)-1):
            end=float(times[min(i, len(times)-1)])
            if end-start >= min_len: ranges.append((round(start,3), round(end,3)))
            start=None
    return ranges

def _librosa_analysis(path: str, duration: float, sample_rate_hint: int | None, format_name: str | None) -> DSPAnalysis:
    import librosa
    y, sr = librosa.load(path, sr=None, mono=True)
    if len(y) == 0: raise ValueError("Audio file contains no samples")
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    tempo_value = float(np.asarray(tempo).reshape(-1)[0]) if np.asarray(tempo).size else None
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    onset_frames = librosa.onset.onset_detect(y=y, sr=sr, backtrack=False)
    onset_times = librosa.frames_to_time(onset_frames, sr=sr)
    rms = librosa.feature.rms(y=y)[0]
    rms_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
    denom = float(np.max(rms)) or 1.0
    norm = rms / denom
    diff = np.abs(np.diff(norm, prepend=norm[0]))
    if len(diff):
        threshold = max(0.12, float(np.quantile(diff, 0.92)))
        energy_change_times = rms_times[diff >= threshold]
    else: energy_change_times = np.array([])
    silence_threshold = min(0.05, float(np.quantile(norm, 0.12)) if len(norm) else 0.02)
    silent = _contiguous_ranges(norm <= silence_threshold, rms_times)

    cuts = [0.0]
    for t in energy_change_times:
        if 4.0 <= t <= duration-4.0 and t-cuts[-1] >= 8.0:
            cuts.append(float(t))
    while duration - cuts[-1] > 18:
        cuts.append(min(duration, cuts[-1] + 16.0))
    if cuts[-1] != duration: cuts.append(duration)
    sections=[]
    for i,(a,b) in enumerate(zip(cuts, cuts[1:]), 1):
        idx=(rms_times>=a)&(rms_times<b)
        energy=float(np.mean(norm[idx])) if np.any(idx) else 0.5
        sections.append(AudioSection(start=round(a,3), end=round(b,3), type=f"dsp_section_{i}", energy=max(0,min(1,energy)), description="DSP-derived energy segment"))
    return DSPAnalysis(
        duration=duration, sample_rate=sr or sample_rate_hint, format_name=format_name,
        bpm=round(tempo_value,2) if tempo_value and math.isfinite(tempo_value) else None,
        beat_timestamps=[round(float(x),3) for x in beat_times[:2000]],
        onset_timestamps=[round(float(x),3) for x in onset_times[:3000]],
        rms_energy=[round(float(x),4) for x in norm[::max(1,len(norm)//400)]],
        energy_times=[round(float(x),3) for x in rms_times[::max(1,len(rms_times)//400)]],
        significant_energy_changes=[round(float(x),3) for x in energy_change_times[:200]],
        silent_parts=silent, approximate_sections=sections,
    )

async def analyze_dsp(path: Path) -> DSPAnalysis:
    probe = await ffprobe_audio(path)
    fmt = probe.get("format", {})
    duration = float(fmt.get("duration") or 0)
    if duration <= 0: raise ValueError("Could not determine audio duration")
    streams = [s for s in probe.get("streams",[]) if s.get("codec_type")=="audio"]
    sr = int(streams[0].get("sample_rate")) if streams and streams[0].get("sample_rate") else None
    return await asyncio.to_thread(_librosa_analysis, str(path), duration, sr, fmt.get("format_name"))
