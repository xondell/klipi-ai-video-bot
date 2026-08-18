#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="${HOME}/Music/music_video_bot_local_wan"
REPO="xondell/klipi-ai-video-bot"
DESC="KLIPI — Telegram AI music video generator with Gemini, local Wan 2.1/WanGP, FFmpeg and optional cloud video models."

die() {
  echo
  echo "❌ $*" >&2
  exit 1
}

ok() {
  echo "✅ $*"
}

echo "=============================================="
echo " KLIPI — CREATE NEW GITHUB REPOSITORY + PUSH"
echo "=============================================="
echo
echo "Project ........ $ROOT"
echo "New repository . $REPO"
echo

[[ -d "$ROOT" ]] || die "Project directory not found: $ROOT"
cd "$ROOT"

command -v git >/dev/null 2>&1 || die "git is not installed"
command -v gh >/dev/null 2>&1 || die "GitHub CLI (gh) is not installed"
gh auth status >/dev/null 2>&1 || die "GitHub CLI is not authenticated. Run: gh auth login"

# 1. Recover safely from the failed rebase against the old repository.
if [[ -d .git/rebase-merge || -d .git/rebase-apply ]]; then
  echo "Aborting the failed rebase from the old repository..."
  git rebase --abort
  ok "Old rebase aborted"
fi

git branch -M main

# 2. Strengthen ignore rules before touching the new repository.
touch .gitignore

add_ignore() {
  local rule="$1"
  grep -qxF "$rule" .gitignore || printf '%s\n' "$rule" >> .gitignore
}

echo "Applying repository safety rules..."
add_ignore ".env"
add_ignore ".env.*.backup"
add_ignore ".env.backup-*"
add_ignore ".venv/"
add_ignore "__pycache__/"
add_ignore "*.pyc"
add_ignore ".pytest_cache/"
add_ignore ".local_ai/"
add_ignore ".local_ai_install.json"
add_ignore "local_ai_benchmark.json"
add_ignore "data/"
add_ignore ".patch_backups/"
add_ignore "WanGP/"
add_ignore "models/"
add_ignore "ckpts/"
add_ignore "*.safetensors"
add_ignore "*.gguf"
add_ignore "*.ckpt"
add_ignore "*.pt"
add_ignore "*.pth"
add_ignore "*.mp4"
add_ignore "*.mov"
add_ignore "*.mkv"
add_ignore "*.webm"

# If anything local-only was already in the root commit, untrack it but keep on disk.
git rm -r --cached --ignore-unmatch .patch_backups >/dev/null 2>&1 || true
git rm -r --cached --ignore-unmatch .local_ai >/dev/null 2>&1 || true
git rm -r --cached --ignore-unmatch data >/dev/null 2>&1 || true
git rm --cached --ignore-unmatch .env .local_ai_install.json local_ai_benchmark.json >/dev/null 2>&1 || true

# Never include likely local model directories if they accidentally exist in project root.
for d in WanGP models ckpts; do
  git rm -r --cached --ignore-unmatch "$d" >/dev/null 2>&1 || true
done

git add -A

# 3. Hard safety check: forbidden filenames must not be staged.
STAGED="$(git diff --cached --name-only --diff-filter=ACMR || true)"
for forbidden in ".env" ".local_ai_install.json" "local_ai_benchmark.json"; do
  if printf '%s\n' "$STAGED" | grep -qx "$forbidden"; then
    die "Secret/local file is staged: $forbidden"
  fi
done

if printf '%s\n' "$STAGED" | grep -qE '(^|/)(\.patch_backups|\.local_ai|data|WanGP|models|ckpts)(/|$)'; then
  echo "$STAGED" | grep -E '(^|/)(\.patch_backups|\.local_ai|data|WanGP|models|ckpts)(/|$)' || true
  die "Local-only directories are staged."
fi

if printf '%s\n' "$STAGED" | grep -qE '\.(safetensors|gguf|ckpt|pt|pth)$'; then
  die "AI model weight files are staged."
fi

# 4. Scan staged text for common real secret patterns.
echo "Scanning staged files for secrets..."
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

git diff --cached --no-ext-diff --unified=0 > "$TMP" || true

# Telegram bot tokens: numeric bot id + colon + token-like secret.
if grep -E '^\+.*[0-9]{7,12}:[A-Za-z0-9_-]{25,}' "$TMP" >/dev/null; then
  die "A Telegram bot token appears to be staged."
fi

# Google API keys usually begin with AIza.
if grep -E '^\+.*AIza[0-9A-Za-z_-]{25,}' "$TMP" >/dev/null; then
  die "A Google/Gemini API key appears to be staged."
fi

# Generic private keys.
if grep -E '^\+.*-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----' "$TMP" >/dev/null; then
  die "A private key appears to be staged."
fi

ok "Secret/local-file checks passed"

# 5. Keep the current polished README and code, but rewrite the local root commit
#    so patch backups never appear in the new repository's history.
if git rev-parse --verify HEAD >/dev/null 2>&1; then
  if ! git diff --cached --quiet; then
    git commit --amend --no-edit
    ok "Local commit cleaned and amended"
  fi
else
  git commit -m "feat: publish KLIPI AI video Telegram bot"
  ok "Initial commit created"
fi

# 6. Detach from the old repository completely.
if git remote get-url origin >/dev/null 2>&1; then
  echo "Removing old origin: $(git remote get-url origin)"
  git remote remove origin
fi

# 7. Create a brand-new GitHub repository.
if gh repo view "$REPO" >/dev/null 2>&1; then
  die "Repository $REPO already exists. Nothing was overwritten."
fi

echo
echo "Creating new public GitHub repository..."
gh repo create "$REPO" \
  --public \
  --description "$DESC" \
  --source=. \
  --remote=origin

ok "Repository created"

echo "Pushing main..."
git push -u origin main
ok "Project pushed"

# 8. Nice GitHub metadata. Failures here are non-fatal.
gh repo edit "$REPO" \
  --description "$DESC" \
  --add-topic telegram-bot \
  --add-topic ai-video \
  --add-topic wan2-1 \
  --add-topic wangp \
  --add-topic gemini \
  --add-topic ffmpeg \
  --add-topic python \
  --add-topic local-ai >/dev/null 2>&1 || true

echo
echo "=============================================="
echo " ✅ NEW GITHUB REPOSITORY CREATED"
echo "=============================================="
echo
echo "https://github.com/$REPO"
echo
echo "Branch .... main"
echo "README .... README.md"
echo "CI ........ .github/workflows/tests.yml"
echo "Secrets ... excluded + scanned"
echo "Models .... excluded"
echo "Backups ... excluded"
echo
