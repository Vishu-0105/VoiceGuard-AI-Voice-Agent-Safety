# Codebase freeze procedure

The deadline is **Sunday 5:00 PM IST**. This document does not assume which calendar date that is: confirm it from the official brief. To see the current IST time at any moment:

```bash
TZ=Asia/Kolkata date
```

## 1. Before freezing: final checks

```bash
make clean && make run          # from a clean state; stop with Ctrl-C once it serves
make test-all                   # 259 backend + 31 frontend tests must pass
make adversarial                # must exit 0 (no unexpected failures)
docker build -t voiceguard:1.0.0 .   # NOT verified during development: do this yourself
```

Fill in the placeholders you own: `Roll Number`, `GitHub Repository Link`, and the AI-audit incident in `SUBMISSION.md` (see `docs/DEVELOPMENT_LOG.md` for raw material). Re-check the word count:

```bash
wc -w SUBMISSION.md             # must be <= 800
```

## 2. Create the repository and the freeze commit

```bash
git init -b main                # skip if already a repository
git add -A
git status                      # confirm no .venv, node_modules, frontend/dist, var/, *.db
git commit -m "VoiceGuard: final submission"
git rev-parse HEAD              # the full 40-character target SHA
git log -1 --format='%H %cI %s'
```

## 3. Record the SHA without changing it (the self-reference problem)

A commit cannot contain its own hash. Use one of these two honest approaches:

- **Preferred:** submit the SHA of the freeze commit above through the official form/portal, and leave `SUBMISSION.md` showing the placeholder *or* the SHA of the immediately preceding commit. State which in the form.
- **If the file must contain the hash:** make the code commit **A**, then a second commit **B** that changes *only* `SUBMISSION.md` to cite A's SHA. Prove B adds nothing else:
  ```bash
  git diff --stat A B             # must list only SUBMISSION.md
  ```
  Submit B (or A, as the brief instructs) and say so explicitly.

## 4. Push, tag, verify

```bash
git remote add origin <your-repo-url>
git push -u origin main
git tag -a submission-v1 -m "Frozen for evaluation" <SHA>
git push origin submission-v1
```

Verify what the world sees matches what you tested:

```bash
git ls-remote origin refs/heads/main refs/tags/submission-v1   # both must show the target SHA
git clone <your-repo-url> /tmp/verify && cd /tmp/verify
git rev-parse HEAD                                              # equals the target SHA
make run                                                        # works from a fresh clone
```

## 5. Preventing post-deadline changes

- **Stop pushing to the submitted branch** after the freeze. Do any later work on another branch (`git switch -c post-deadline`).
- On GitHub: *Settings → Branches → add a protection rule* for `main` (require pull requests, block force-pushes), or make the repository read-only/archived after submission.
- The **tag** `submission-v1` plus the recorded SHA is your proof: even if a branch moves, the SHA identifies the exact tree. Never force-push or rewrite history.
- Keep a local bundle as a backup: `git bundle create voiceguard-frozen.bundle --all`.

## 6. What is excluded from the repository

`.gitignore` excludes virtual environments, `node_modules`, `frontend/dist`, `var/` (the live database), caches and `.env`. `frontend/package-lock.json` and the pinned `requirements*.txt` **are** committed; they are what makes the build reproducible.
