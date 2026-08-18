from pathlib import Path
from app.video.ffmpeg import FFmpegService

class VideoCompositor:
    def __init__(self, ffmpeg: FFmpegService): self.ffmpeg=ffmpeg
    async def assemble(self, normalized: list[Path], original_audio: Path, output: Path, duration: float, transitions: list[str] | None = None) -> Path:
        stitched=output.with_name("video_only.mp4")
        await self.ffmpeg.concat_scenes(normalized,stitched,transitions)
        await self.ffmpeg.add_original_audio(stitched,original_audio,output,duration)
        stitched.unlink(missing_ok=True)
        return output
