# Verification report — Local Wan integration

Date: 2026-08-18

## Development-environment verification

- `python -m compileall -q app tests` — PASS
- `pytest -q` — PASS for all runnable tests
- `bash -n setup_local_ai.sh` — PASS
- `bash -n start_bot.sh` — PASS
- `bash -n scripts/test_local_video.sh` — PASS
- `shellcheck` — not installed in the current development sandbox, so it could not be executed here; the installer runs it automatically when available on the target machine.
- No `TODO`, `FIXME`, `NotImplemented`, or production mock generation was found in the local integration paths.

Latest test run before packaging: **36 passed, 0 failed, 2 skipped**. The two skipped database tests require `aiosqlite`, which is unavailable in this sandbox; `requirements.txt` includes it and `setup_local_ai.sh` installs the bot requirements on the target Ubuntu machine.

## What was regression-tested without live credentials/GPU

- Existing cloud provider selection/parsers and duration mapping.
- Existing audio probe/DSP behavior.
- Existing FFmpeg command building and real local FFmpeg integration tests.
- Existing scene cache/cost/timeline/storyboard schemas.
- Local Wan provider settings/command builders.
- Local provider registration.
- Global local-job queue ordering and hard local concurrency of one.
- Local timeout and targeted cancel behavior.
- Local model definition/file detection.
- Local cache key parameters and resume reuse.
- Installer non-destructive/idempotency invariants.
- Local video API cost = `$0.00` calculation.

## Intentionally not claimed as tested in this sandbox

The development environment has no RTX 3060 and no multi-GB Wan weights. Therefore **actual WanGP CUDA inference is not claimed as passed here**.

`setup_local_ai.sh` performs the target-machine checks automatically:

1. NVIDIA GPU / VRAM / driver detection.
2. Disk safety check before heavy downloads.
3. First-time isolated WanGP runtime setup through the current official `setup.py install --env conda --auto` flow; later runs reuse the registered environment non-destructively.
4. `torch.cuda.is_available()` and GPU identity check.
5. WanGP model registry and headless `--dry-run` validation.
6. Automatic Wan 2.1 T2V 1.3B model initialization/download through WanGP.
7. Real short MP4 generation test, with a documented low-memory OOM fallback (`profile 4.5`, SDPA, FP16, smaller valid frame/step preset).
8. FFprobe validation of the resulting MP4.
9. Real generation-time and peak reported VRAM benchmark saved to `local_ai_benchmark.json`.
10. Machine-specific install state saved to `.local_ai_install.json`.

The installer prints `LOCAL AI INSTALLATION COMPLETE` only when the model is ready, the local smoke test passed, and the bot's required existing Telegram/Gemini credentials are available. Otherwise it prints `INSTALLATION PARTIALLY COMPLETE` and the concrete reason.
