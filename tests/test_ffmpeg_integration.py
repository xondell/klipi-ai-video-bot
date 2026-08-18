from __future__ import annotations
import asyncio, json, subprocess
from pathlib import Path
import pytest
from app.video.ffmpeg import FFmpegService


def _make_video(path: Path, color: str, duration: float=1.0):
    subprocess.run(["ffmpeg","-y","-f","lavfi","-i",f"color=c={color}:s=320x180:r=24:d={duration}","-an","-c:v","libx264","-pix_fmt","yuv420p",str(path)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def _make_audio(path: Path, duration: float=2.0):
    subprocess.run(["ffmpeg","-y","-f","lavfi","-i",f"sine=frequency=440:sample_rate=48000:duration={duration}","-c:a","aac",str(path)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

@pytest.mark.asyncio
async def test_crossfade_and_final_mux_preserve_duration(tmp_path: Path):
    a,b=tmp_path/"a.mp4",tmp_path/"b.mp4"; _make_video(a,"red"); _make_video(b,"blue")
    svc=FFmpegService(24); stitched=tmp_path/"stitched.mp4"
    await svc.concat_scenes([a,b],stitched,["crossfade"])
    assert abs(await svc.probe_duration(stitched)-2.0) <= 1/24 + 0.02
    audio=tmp_path/"song.m4a"; _make_audio(audio,2.0); final=tmp_path/"final.mp4"
    await svc.add_original_audio(stitched,audio,final,2.0)
    info=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,codec_name,pix_fmt","-of","json",str(final)],check=True,capture_output=True,text=True)
    data=json.loads(info.stdout); streams={s["codec_type"]:s for s in data["streams"]}
    assert streams["video"]["codec_name"] == "h264"
    assert streams["video"]["pix_fmt"] == "yuv420p"
    assert streams["audio"]["codec_name"] == "aac"
    assert abs(float(data["format"]["duration"])-2.0) <= 1/24 + 0.02
