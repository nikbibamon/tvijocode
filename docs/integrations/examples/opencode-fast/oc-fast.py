#!/usr/bin/env python3
"""OC-FAST: project-scoped OpenCode launcher. Never run as root.

The launcher is a candidate for installation by an approved operator.
OpenCode permissions alone do not sandbox arbitrary shell commands.
"""
from __future__ import annotations

import argparse
import datetime as dt
import getpass
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import signal
import stat
import subprocess
import sys
import time
import uuid

SLUG = re.compile(r"^[a-z][a-z0-9-]{1,48}$")
MODELS = {
    "glm53f": "deepinfra-glm53f/glm53f",
    "ds41f": "deepinfra-ds41f/ds41f",
    "official": "deepseek-official/ds41f-official",
    "or": "openrouter/ds41f-or",
    "orf": "openrouter/ds41f-or-floor",
}
MAX_PROMPT_BYTES = 16_384
RETAIN_STDOUT_BYTES = 8_192
RETAIN_STDERR_BYTES = 4_096


def abort(msg: str) -> None:
    raise SystemExit("oc-fast: " + msg)


def ensure_identity(expected: str) -> None:
    if os.geteuid() == 0:
        abort("refusing root; run under a dedicated unprivileged ocdev account")
    if pwd.getpwuid(os.geteuid()).pw_name != expected:
        abort("expected OS identity " + expected + "; do not use sudo or root")


def worktree(name: str, root: Path) -> Path:
    if not SLUG.fullmatch(name):
        abort("invalid project slug")
    if not root.is_dir() or root.is_symlink():
        abort("worktree root is missing or is a symlink")
    real_root = root.resolve(strict=True)
    child = real_root / name
    if not child.is_dir() or child.is_symlink() or child.resolve(strict=True).parent != real_root:
        abort("project must be a real directory directly inside the worktree root")
    if child.stat().st_uid != os.geteuid():
        abort("project must be owned by the current non-root user")
    if not (child / ".git").exists():
        abort("project must contain Git metadata; use a dedicated Git clone/worktree")
    return child


def route_model(alias: str, *, route_script: Path) -> str:
    if alias != "auto":
        if alias not in MODELS:
            abort("invalid model alias (use auto, glm53f, ds41f, official, or, orf)")
        return MODELS[alias]
    if not route_script.is_file() or route_script.is_symlink():
        abort("auto route helper not installed; choose an explicit --model")
    if route_script.stat().st_uid not in (0, os.geteuid()):
        abort("auto route helper must be root- or ocdev-owned")
    try:
        p = subprocess.run(
            [sys.executable, str(route_script), "auto"],
            check=True, capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError):
        abort("ADR-187 model router failed; no inference was started")
    model = p.stdout.strip()
    if model not in MODELS.values():
        abort("router returned an unapproved model selector")
    return model


def check_binary(path: Path) -> Path:
    if not path.is_file() or path.is_symlink() or not os.access(path, os.X_OK):
        abort("OpenCode binary must be installed as a real executable")
    if path.stat().st_uid not in (0, os.geteuid()):
        abort("OpenCode binary owner must be root or ocdev")
    return path


def private_dir(d: Path) -> Path:
    if d.exists() and d.is_symlink():
        abort("refusing symlink directory")
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not d.is_dir() or d.stat().st_uid != os.geteuid():
        abort("private directory owner mismatch")
    d.chmod(0o700)
    return d


def write_receipt(directory: Path, data: dict) -> Path:
    private_dir(directory)
    target = directory / (data["job_id"] + ".json")
    temp = directory / ("." + uuid.uuid4().hex + ".tmp")
    with open(temp, "x", encoding="utf-8") as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(temp, target)
    return target



def trim_log(stream, limit: int) -> None:
    """Keep a small tail of the private local log; no verbose tracing by default."""
    stream.flush()
    size = stream.seek(0, os.SEEK_END)
    if size <= limit:
        return
    stream.seek(size - limit)
    tail = stream.read(limit)
    stream.seek(0)
    stream.write(tail)
    stream.truncate(limit)
    stream.flush()


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Non-root autonomous OpenCode in a dedicated Git worktree")
    p.add_argument("project", help="Git worktree slug inside approved OCFAST_WORKTREE_ROOT")
    p.add_argument("command", choices=["run", "tui"])
    p.add_argument("--model", default=os.environ.get("OCFAST_MODEL", "auto"),
                   choices=["auto", *MODELS])
    p.add_argument("--task", help="Task text for one-shot run (never include credentials)")
    p.add_argument("--task-file", help="Private text file under the project .ocfast/inbox")
    p.add_argument("--max-seconds", type=int, default=300)
    p.add_argument("--dry-run", action="store_true", help="Validate model/project without inference")
    return p.parse_args(argv)


def task_prompt(ns: argparse.Namespace, project: Path) -> str:
    if ns.command != "run":
        if ns.task or ns.task_file:
            abort("TUI does not accept --task or --task-file")
        return ""
    if bool(ns.task) == bool(ns.task_file):
        abort("one of --task or --task-file is required")
    if ns.task_file:
        box = project / ".ocfast" / "inbox"
        if (box.is_symlink() or not box.is_dir() or
                box.stat().st_uid != os.geteuid() or
                not box.resolve(strict=True).is_relative_to(project.resolve(strict=True))):
            abort("private inbox must be a real user-owned directory in the project")
        f = Path(ns.task_file)
        if not f.is_absolute():
            f = box / f
        if not f.is_file() or f.is_symlink() or f.resolve(strict=True).parent != box.resolve():
            abort("task file must be a real file directly inside .ocfast/inbox")
        if f.stat().st_uid != os.geteuid() or f.stat().st_mode & 0o077:
            abort("task file must be owned by ocdev and mode 0600")
        value = f.read_text(encoding="utf-8")
    else:
        value = ns.task
    if not value or len(value.encode("utf-8")) > MAX_PROMPT_BYTES:
        abort("task must be 1..16384 UTF-8 bytes")
    return value


def main(argv: list[str] | None = None) -> int:
    ns = parse_args(sys.argv[1:] if argv is None else argv)
    ensure_identity(os.environ.get("OCFAST_EXPECTED_USER", "ocdev"))
    if ns.max_seconds < 60 or ns.max_seconds > 1800:
        abort("--max-seconds must be between 60 and 1800")
    project = worktree(ns.project, Path(os.environ.get("OCFAST_WORKTREE_ROOT", "/srv/oc-dev/worktrees")))
    model = route_model(ns.model, route_script=Path(os.environ.get(
        "OCFAST_ROUTE_SCRIPT", "/usr/local/share/tvijo/pick_model.py")))
    binary = check_binary(Path(os.environ.get("OCFAST_EXEC", "/usr/local/lib/opencode/opencode")))
    config_dir = Path(os.environ.get("OCFAST_CONFIG_DIR", str(Path.home() / ".config/opencode-fast")))
    if not (config_dir / "opencode.json").is_file() or config_dir.is_symlink():
        abort("private OpenCode config is missing")
    if config_dir.stat().st_uid != os.geteuid():
        abort("private OpenCode config owner mismatch")
    prompt = task_prompt(ns, project)
    child_env = dict(os.environ)
    child_env["OPENCODE_CONFIG_DIR"] = str(config_dir)
    child_env["OPENCODE_MODEL"] = model
    child_env["HOME"] = pwd.getpwuid(os.geteuid()).pw_dir
    base = [str(binary)]
    args = base + (["--standalone"] if ns.command == "tui" else
                   ["run", "--standalone", "--model", model, prompt])
    if ns.dry_run:
        print(json.dumps({
            "status": "dry_run", "user": getpass.getuser(),
            "project": ns.project, "model": model,
            "command": ns.command, "private_server": True,
            "full_access_inside_worktree": True,
            "root_execution": False, "task_bytes": len(prompt.encode("utf-8")),
        }, sort_keys=True))
        return 0
    # Keep routine build/test caches and tmp files in the ocdev worktree to
    # avoid host-level permission errors or writing outside the project.
    state_dir = project / ".ocfast"
    if state_dir.is_symlink():
        abort("refusing symlink state directory")
    private_dir(state_dir)
    cache_dir = private_dir(state_dir / "cache")
    tmp_dir = private_dir(state_dir / "tmp")
    child_env["XDG_CACHE_HOME"] = str(cache_dir)
    child_env["TMPDIR"] = str(tmp_dir)
    child_env["npm_config_cache"] = str(private_dir(cache_dir / "npm"))
    child_env["PIP_CACHE_DIR"] = str(private_dir(cache_dir / "pip"))
    if ns.command == "tui":
        return subprocess.call(args, cwd=project, env=child_env)
    job_id = str(uuid.uuid4())
    output = private_dir(state_dir / "runs")
    stdout_file = output / (job_id + ".stdout")
    stderr_file = output / (job_id + ".stderr")
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    t0 = time.monotonic()
    timed_out = False
    with open(stdout_file, "xb+") as out, open(stderr_file, "xb+") as err:
        os.fchmod(out.fileno(), 0o600)
        os.fchmod(err.fileno(), 0o600)
        proc = subprocess.Popen(args, cwd=project, env=child_env,
                                stdout=out, stderr=err, start_new_session=True)
        try:
            code = proc.wait(timeout=ns.max_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            code = 124
        # Keep only a bounded tail of local debug output after the task.
        # This is not a disk cap while a subprocess is running.
        trim_log(out, RETAIN_STDOUT_BYTES)
        trim_log(err, RETAIN_STDERR_BYTES)
    elapsed = round(time.monotonic() - t0, 2)
    receipt = {
        "schema_version": 1, "job_id": job_id, "project": ns.project,
        "model": model, "status": "timeout" if timed_out else
        ("done" if code == 0 else "failed"),
        "exit_code": code, "started_at": started,
        "finished_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "elapsed_seconds": elapsed,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "cost_usd": None, "cost_status": "unknown",
        "stdout_file": stdout_file.name, "stderr_file": stderr_file.name,
        "production_deployed": False,
    }
    dest = write_receipt(output, receipt)
    print(json.dumps({"job_id": job_id, "status": receipt["status"], "exit_code": code,
                      "receipt": str(dest), "cost_status": "unknown"}, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
