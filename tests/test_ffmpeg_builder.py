from app.video.ffmpeg import FFmpegService

def test_ffmpeg_filter_exact_duration():
    f=FFmpegService(24).normalize_filter("4:5",5,"fade","flash")
    assert "crop=720:900" in f and "trim=duration=5.000000" in f and "fps=24" in f
