"""Reproduce the candidate VSIX on each runner without changing the public lock."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

REPO = "https://github.com/nikbibamon/dshrempub.git"


def check_digest(path, expected):
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Unexpected digest for {path.name}")


def build(pin, work):
    commit = pin["commit"]
    version = pin["version"]
    if not re.fullmatch("[0-9a-f]{40}", commit) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid source revision")
    if (pin["id"], pin["dir"]) != ("tvijo.tvijo-dshrem", "tvijo-dshrem"):
        raise ValueError("Unexpected extension")
    repo = work / "source"

    def git(*args):
        return subprocess.check_output(["git", "-c", "core.autocrlf=false", "-C", str(repo), *args],
                                       text=True, timeout=120).strip()

    repo.mkdir()
    git("init", "--quiet")
    git("fetch", "--quiet", "--no-tags", "--depth=1", REPO, commit)
    git("checkout", "--quiet", "--detach", "FETCH_HEAD")
    if git("rev-parse", "HEAD") != commit:
        raise ValueError("Unexpected source revision")
    # Local build marker in this disposable clone only. Nothing is pushed.
    git("tag", f"tvijo-v{version}-candidate.native", commit)
    packager = repo / "scripts" / "package_vsix.py"
    check_digest(packager, pin["packager_sha256"])
    vsix = work / "candidate.vsix"
    subprocess.run([sys.executable, "-IB", str(packager), "--output", str(vsix)],
                   check=True, cwd=repo, timeout=180)
    return vsix


def write_lock(vsix, pin, work):
    check_digest(vsix, pin["sha256"])
    lock = work / "extensions.lock.json"
    with lock.open("x", encoding="utf-8") as out:
        json.dump([dict(pin, url=vsix.as_uri())], out)
    return lock


if __name__ == "__main__":
    if os.environ.get("SHOULD_DEPLOY") != "no":
        raise SystemExit("Candidate jobs only")
    pin = json.loads(Path(__file__).with_name("candidate-extension.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(dir=os.environ["RUNNER_TEMP"])).resolve()
    # The Linux packaging container ships Python 3.8. Build the VSIX in the
    # upstream job with current Python and recheck the same bytes in this job.
    if len(sys.argv) == 1:
        vsix = build(pin, work)
    elif sys.argv[1:] == ["--from-artifact"]:
        vsix = Path(os.environ["RUNNER_TEMP"]).resolve() / "extension-input" / "candidate.vsix"
    else:
        raise SystemExit("Expected no arguments or --from-artifact")
    lock = write_lock(vsix, pin, work)
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as out:
        print("TVIJO_CANDIDATE_VSIX=" + vsix.as_posix(), file=out)
        print("TVIJO_CANDIDATE_LOCK=" + lock.as_posix(), file=out)
