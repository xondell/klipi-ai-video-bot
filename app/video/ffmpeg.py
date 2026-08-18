from __future__ import annotations
import asyncio, json
from pathlib import Path
from app.video.timeline import output_dimensions

class FFmpegService:
    def __init__(self, fps: int=24): self.fps=fps

    async def _run(self,*args: str) -> None:
        proc=await asyncio.create_subprocess_exec("ffmpeg","-y",*args,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
        _,err=await proc.communicate()
        if proc.returncode: raise RuntimeError(f"FFmpeg failed: {err.decode(errors='replace')[-2500:]}")

    async def probe_duration(self,path: Path) -> float:
        proc=await asyncio.create_subprocess_exec("ffprobe","-v","error","-show_entries","format=duration","-of","json",str(path),stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        out,err=await proc.communicate()
        if proc.returncode: raise RuntimeError(err.decode(errors='replace'))
        return float(json.loads(out)["format"]["duration"])

    def normalize_filter(self, aspect: str, target_duration: float, transition_in: str="cut", transition_out: str="cut") -> str:
        w,h=output_dimensions(aspect)
        filters=[f"scale={w}:{h}:force_original_aspect_ratio=increase",f"crop={w}:{h}",f"fps={self.fps}","format=yuv420p",f"tpad=stop_mode=clone:stop_duration={max(2.0,target_duration):.3f}",f"trim=duration={target_duration:.6f}","setpts=PTS-STARTPTS"]
        d=min(0.20,max(0.05,target_duration/8))
        if transition_in == "fade": filters.append(f"fade=t=in:st=0:d={d:.3f}")
        elif transition_in=="flash": filters.append(f"fade=t=in:st=0:d={min(.10,d):.3f}:color=white")
        if transition_out == "fade" and target_duration>d:
            filters.append(f"fade=t=out:st={target_duration-d:.3f}:d={d:.3f}")
        elif transition_out=="flash" and target_duration>d:
            filters.append(f"fade=t=out:st={target_duration-min(.10,d):.3f}:d={min(.10,d):.3f}:color=white")
        return ",".join(filters)

    async def normalize_scene(self, src: Path, dst: Path, aspect: str, target_duration: float, transition_in="cut", transition_out="cut") -> Path:
        dst.parent.mkdir(parents=True,exist_ok=True)
        vf=self.normalize_filter(aspect,target_duration,transition_in,transition_out)
        await self._run("-i",str(src),"-an","-vf",vf,"-r",str(self.fps),"-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",str(dst))
        return dst

    async def still_motion_scene(self, image: Path, dst: Path, aspect: str, target_duration: float) -> Path:
        w,h=output_dimensions(aspect); frames=max(1,int(target_duration*self.fps))
        # Scale/crop first, then a subtle zoom. Looping source guarantees enough frames.
        vf=(f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"zoompan=z='min(zoom+0.0008,1.06)':d={frames}:s={w}x{h}:fps={self.fps},"
            f"trim=duration={target_duration:.6f},setpts=PTS-STARTPTS,format=yuv420p")
        await self._run("-loop","1","-i",str(image),"-an","-vf",vf,"-t",f"{target_duration:.6f}","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",str(dst))
        return dst

    async def remix_motion_scene(self, src: Path, dst: Path, aspect: str, target_duration: float, variant: int = 0) -> Path:
        """Create a deterministic local-economy variation from an existing local clip.

        This deliberately uses only FFmpeg operations (reverse, timing, reframing, looping/padding)
        and never calls a cloud or local generation API.
        """
        w,h=output_dimensions(aspect)
        variant=int(variant)%4
        base=f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={self.fps},format=yuv420p"
        if variant==1:
            base += ",reverse"
        elif variant==2:
            base += ",setpts=1.18*PTS"
        elif variant==3:
            # Slight center reframe before final output crop.
            zw=max(w+32,int(w*1.06)); zh=max(h+32,int(h*1.06))
            base=f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={w}:{h},fps={self.fps},format=yuv420p"
        base += f",tpad=stop_mode=clone:stop_duration={max(2.0,target_duration):.3f},trim=duration={target_duration:.6f},setpts=PTS-STARTPTS"
        dst.parent.mkdir(parents=True,exist_ok=True)
        await self._run("-stream_loop","-1","-i",str(src),"-an","-vf",base,"-t",f"{target_duration:.6f}","-r",str(self.fps),"-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",str(dst))
        return dst

    async def _concat_demuxer(self, scenes: list[Path], dst: Path) -> Path:
        list_file=dst.with_suffix(".txt")
        try:
            list_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in scenes),encoding="utf-8")
            await self._run("-f","concat","-safe","0","-i",str(list_file),"-c:v","copy","-an",str(dst))
        finally:
            list_file.unlink(missing_ok=True)
        return dst

    async def _concat_crossfade_fallback(self, scenes: list[Path], dst: Path, transitions: list[str]) -> Path:
        """Portable dissolve-like fallback: symmetric fades through black, timeline preserving."""
        durations=[await self.probe_duration(p) for p in scenes]
        args=[]
        for p in scenes: args += ["-i",str(p)]
        filters=[]; labels=[]
        for i,duration in enumerate(durations):
            label=f"v{i}"; d=min(0.20,max(0.05,duration/8))
            chain=f"[{i}:v]fps={self.fps},setpts=PTS-STARTPTS,format=yuv420p"
            if i>0 and transitions[i-1]=="crossfade": chain += f",fade=t=in:st=0:d={d:.6f}"
            if i<len(transitions) and transitions[i]=="crossfade" and duration>d:
                chain += f",fade=t=out:st={duration-d:.6f}:d={d:.6f}"
            chain += f"[{label}]"; filters.append(chain); labels.append(f"[{label}]")
        filters.append("".join(labels)+f"concat=n={len(scenes)}:v=1:a=0[vout]")
        await self._run(*args,"-filter_complex",";".join(filters),"-map","[vout]","-an","-r",str(self.fps),"-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",str(dst))
        return dst

    async def _concat_with_true_crossfades(self, scenes: list[Path], dst: Path, transitions: list[str]) -> Path:
        # True dissolve. Clone-padding both sides of each overlap is intended to keep
        # the sum of storyboard durations unchanged. Some FFmpeg builds have an xfade
        # frame-rate bug; concat_scenes catches that and uses a portable fallback.
        durations=[await self.probe_duration(p) for p in scenes]
        xdur=[]
        for i,t in enumerate(transitions):
            xdur.append(min(0.20,max(0.08,min(durations[i],durations[i+1])/8)) if t=="crossfade" else 0.0)
        start_pad=[0.0]*len(scenes); end_pad=[0.0]*len(scenes)
        for i,x in enumerate(xdur):
            if x:
                end_pad[i]+=x/2; start_pad[i+1]+=x/2

        args=[]
        for p in scenes: args += ["-i",str(p)]
        filters=[]; prepared=[]; prepared_durations=[]
        for i,d in enumerate(durations):
            label=f"v{i}"; chain=f"[{i}:v]fps={self.fps},settb=AVTB,"
            if start_pad[i] or end_pad[i]:
                chain += f"tpad=start_mode=clone:start_duration={start_pad[i]:.6f}:stop_mode=clone:stop_duration={end_pad[i]:.6f},"
            chain += f"setpts=PTS-STARTPTS,format=yuv420p[{label}]"
            filters.append(chain); prepared.append(label); prepared_durations.append(d+start_pad[i]+end_pad[i])

        current=prepared[0]; current_duration=prepared_durations[0]
        for i,t in enumerate(transitions):
            nxt=prepared[i+1]; out=f"mix{i}"
            if t=="crossfade":
                x=xdur[i]; offset=max(0.0,current_duration-x)
                filters.append(f"[{current}][{nxt}]xfade=transition=fade:duration={x:.6f}:offset={offset:.6f}[{out}]")
                current_duration=current_duration+prepared_durations[i+1]-x
            else:
                filters.append(f"[{current}][{nxt}]concat=n=2:v=1:a=0[{out}]")
                current_duration+=prepared_durations[i+1]
            current=out
        await self._run(*args,"-filter_complex",";".join(filters),"-map",f"[{current}]","-an","-r",str(self.fps),"-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",str(dst))
        return dst

    async def concat_scenes(self, scenes: list[Path], dst: Path, transitions: list[str] | None = None) -> Path:
        if not scenes: raise ValueError("No scenes to concatenate")
        transitions=(transitions or [])[:max(0,len(scenes)-1)]
        transitions += ["cut"] * (len(scenes)-1-len(transitions))
        if "crossfade" not in transitions:
            return await self._concat_demuxer(scenes,dst)
        try:
            return await self._concat_with_true_crossfades(scenes,dst,transitions)
        except RuntimeError:
            dst.unlink(missing_ok=True)
            return await self._concat_crossfade_fallback(scenes,dst,transitions)

    async def add_original_audio(self, video: Path, audio: Path, dst: Path, duration: float) -> Path:
        # Final re-encode guarantees exact dimensions/timestamps and pads a sub-frame shortage safely.
        await self._run("-i",str(video),"-i",str(audio),"-map","0:v:0","-map","1:a:0", "-vf",f"tpad=stop_mode=clone:stop_duration=2,trim=duration={duration:.6f},setpts=PTS-STARTPTS", "-af",f"atrim=duration={duration:.6f},asetpts=PTS-STARTPTS", "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-r",str(self.fps),"-c:a","aac","-b:a","192k","-t",f"{duration:.6f}","-movflags","+faststart",str(dst))
        return dst
