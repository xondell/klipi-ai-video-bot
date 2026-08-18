from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = (ROOT / "setup_local_ai.sh").read_text(encoding="utf-8")
START = (ROOT / "start_bot.sh").read_text(encoding="utf-8")


def test_local_installer_is_idempotent_and_non_destructive():
    assert "git -C \"$WANGP_DIR\" pull --ff-only" in SETUP
    assert "status --porcelain" in SETUP
    assert ".env.backup-$(date +%Y%m%d-%H%M%S)" in SETUP
    assert "PREVIOUS_MODEL_READY" in SETUP
    assert "ensure_wangp_local_excludes" in SETUP
    assert '"env_conda/" "envs.json" "SageAttention/"' in SETUP
    assert "git reset --hard" not in SETUP
    assert "rm -rf \"$WANGP_DIR\"" not in SETUP


def test_local_installer_does_not_manage_nvidia_driver_or_system_cuda():
    assert "nvidia-smi" in SETUP
    assert "torch.cuda.is_available()" in SETUP
    forbidden = ["nvidia-driver-", "cuda-toolkit", "apt install -y cuda", "apt-get install cuda"]
    for value in forbidden:
        assert value not in SETUP


def test_local_installer_uses_official_wangp_and_headless_mode():
    assert "https://github.com/deepbeepmeep/Wan2GP.git" in SETUP
    assert "setup_config.json" in SETUP
    assert "setup.py install --env conda --auto" in SETUP
    assert "resolve_official_env_python" in SETUP
    assert "--process" in SETUP
    assert "--output-dir" in SETUP
    assert "--attention sdpa" in SETUP
    assert "t2v_1.3B" in SETUP


def test_start_bot_uses_absolute_project_paths_and_no_env_source():
    assert 'dirname -- "${BASH_SOURCE[0]}"' in START
    assert 'exec "$ROOT/.venv/bin/python" -m app.main run' in START
    assert "source .env" not in START
    assert ".local_ai_install.json" in START
    assert 'd.get("smoke_test") is True' in START
