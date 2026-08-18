import asyncio, shutil, subprocess
import pytest
from app.audio.dsp import analyze_dsp

@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg required")
def test_audio_probe(tmp_path):
    p=tmp_path/"tone.wav"
    subprocess.run(["ffmpeg","-y","-f","lavfi","-i","sine=frequency=440:duration=1.2","-c:a","pcm_s16le",str(p)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    a=asyncio.run(analyze_dsp(p))
    assert 1.1 < a.duration < 1.3 and a.sample_rate
