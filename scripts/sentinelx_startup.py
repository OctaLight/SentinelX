#!/usr/bin/env python3
"""SentinelX startup check for upstream Decepticon updates.

At startup this script checks the upstream repository for new commits/tags,
summarizes the capability-related changes, and asks whether to merge the
upstream updates into this mirror while preserving local Chinese docs and
startup tooling.

Usage:
    python scripts/sentinelx_startup.py              # startup check (interactive)
    python scripts/sentinelx_startup.py --check      # force a fresh check, never sync
    python scripts/sentinelx_startup.py --sync       # check and prompt for sync
    python scripts/sentinelx_startup.py --sync -y    # non-interactive sync
    python scripts/sentinelx_startup.py --sync-refs   # also mirror all upstream branches/tags
    python scripts/sentinelx_startup.py --status     # print cached state only

Environment variables:
    SENTINELX_UPSTREAM        upstream git URL (default: BitterSecurity/Decepticon)
    SENTINELX_UPSTREAM_REF    upstream branch (default: main)
    SENTINELX_CHECK_INTERVAL  hours between remote checks (default: 24, 0 = always)
    SENTINELX_NO_CHECK        1 = skip startup check entirely
    SENTINELX_AUTO_SYNC       1 = sync automatically when updates exist (no prompt)
    SENTINELX_AUTO_PUSH       1 = push synced commit and tags to origin after merge
    SENTINELX_SYNC_ALL_REFS   1 = also mirror all upstream branches/tags to origin
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_UPSTREAM = "https://github.com/BitterSecurity/Decepticon.git"
DEFAULT_REF = "main"


UPSTREAM_HEAD_REF = "refs/sentinelx-mirror/head"

# Local-only files and directories that must never be overwritten by upstream.
PROTECTED = [
    "README.md",
    "README_UPSTREAM.md",
    "MIRROR_INFO.md",
    "REVIEW_ZH.md",
    "docs/review",
    "scripts/sentinelx_startup.py",
    "scripts/start.sh",
    "scripts/start.cmd",
    ".github/workflows/sentinelx-upstream-check.yml",
]

# Top-level paths that indicate capability changes worth highlighting.
CAPABILITY_PATHS = (
    "packages/",
    "runtime/",
    "clients/",
    "containers/",
    "config/",
    "sandbox/",
    "skills/",
    "docker-compose",
    "docs/",
    "scripts/",
)


def run(cmd: list[str], *, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        check=check,
    )


def git(*args: str, check: bool = True) -> str:
    return run(["git", *args], check=check).stdout.strip()


def git_dir() -> Path:
    return Path(git("rev-parse", "--absolute-git-dir"))


def state_path() -> Path:
    return git_dir() / "sentinelx-upstream.json"


def load_state() -> dict:
    p = state_path()
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}


def save_state(state: dict) -> None:
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def hours_since(ts: str | None) -> float:
    if not ts:
        return float("inf")
    try:
        parsed = dt.datetime.fromisoformat(ts)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return (dt.datetime.now(dt.timezone.utc) - parsed).total_seconds() / 3600
    except ValueError:
        return float("inf")


def ls_remote(upstream: str, ref: str) -> tuple[str, list[str]]:
    out = git("ls-remote", upstream, f"refs/heads/{ref}", "refs/tags/*")
    head = ""
    tags: list[str] = []
    for line in out.splitlines():
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        sha, name = parts
        if name == f"refs/heads/{ref}":
            head = sha
        elif name.startswith("refs/tags/") and not name.endswith("^{}"):
            tags.append(name[len("refs/tags/"):])
    return head, sorted(tags)


def fetch_ref(upstream: str, ref: str) -> None:
    git("fetch", "--no-tags", upstream, f"+refs/heads/{ref}:{UPSTREAM_HEAD_REF}")
    git("fetch", "--tags", "--force", upstream, "--no-write-fetch-head")


def is_protected(path: str) -> bool:
    return any(path == p or path.startswith(p.rstrip("/") + "/") for p in PROTECTED)


def delta_summary(ref: str) -> tuple[int | None, int, list[tuple[str, int]]]:
    """Return (upstream commit count or None on shallow clone, changed file count, top capability paths)."""
    shallow = git("rev-parse", "--is-shallow-repository") == "true"
    count: int | None = None
    if not shallow:
        try:
            base = git("merge-base", "HEAD", ref)
            count = int(git("rev-list", "--count", f"{base}..{ref}") or "0")
        except subprocess.CalledProcessError:
            count = None
    # Compare actual trees and ignore local-only docs so they are never reported as upstream changes.
    names = [p for p in git("diff", "--name-only", "HEAD", ref).splitlines() if not is_protected(p)]
    counts: dict[str, int] = {}
    for path in names:
        top = path.split("/", 1)[0] if "/" in path else path
        if any(path.startswith(p) for p in CAPABILITY_PATHS) or "/" not in path:
            counts[top] = counts.get(top, 0) + 1
    top_paths = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    return count, len(names), top_paths


def prompt_yes_no(question: str) -> bool:
    if not sys.stdin.isatty():
        print("  [非交互环境] 未自动同步；如需同步请运行：python scripts/sentinelx_startup.py --sync -y")
        return False
    try:
        answer = input(question).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in ("y", "yes", "是")


def backup_protected(backup_dir: Path) -> None:
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    for rel in PROTECTED:
        src = ROOT / rel
        if not src.exists():
            continue
        dst = backup_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def restore_protected(backup_dir: Path) -> None:
    for rel in PROTECTED:
        dst = ROOT / rel
        src = backup_dir / rel
        if not src.exists():
            continue
        if dst.is_dir() and not dst.is_symlink():
            shutil.rmtree(dst)
        elif dst.exists() or dst.is_symlink():
            dst.unlink()
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def ensure_clean_worktree() -> bool:
    """Refuse to merge into a dirty tree or an in-progress merge/rebase."""
    gd = git_dir()
    for marker in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        if (gd / marker).exists():
            print(f"  工作区存在未完成的 Git 操作（{marker}），已拒绝同步。", file=sys.stderr)
            return False
    dirty = git("status", "--porcelain")
    if dirty:
        print("  工作区有未提交改动，已拒绝同步以免混入合并提交：", file=sys.stderr)
        print("\n".join(dirty.splitlines()[:10]), file=sys.stderr)
        return False
    return True


def sync_upstream(state: dict, upstream: str, ref: str, head: str) -> int:
    if not ensure_clean_worktree():
        return 1
    target = UPSTREAM_HEAD_REF
    backup_dir = git_dir() / "sentinelx-protected-backup"
    backup_protected(backup_dir)
    try:
        print("  合并上游提交（保留本地梳理文档与启动工具）...")
        git("merge", "--no-edit", "-X", "ours", target)
    except subprocess.CalledProcessError as exc:
        run(["git", "merge", "--abort"], check=False)
        restore_protected(backup_dir)
        print("  合并失败，已回滚；请按提示手动处理冲突。", file=sys.stderr)
        print((exc.stderr or "").strip(), file=sys.stderr)
        return 1

    restore_protected(backup_dir)
    # Keep upstream's current README as the full-fidelity reference copy.
    upstream_readme = run(["git", "show", f"{target}:README.md"], check=False)
    if upstream_readme.returncode == 0:
        (ROOT / "README_UPSTREAM.md").write_text(upstream_readme.stdout, encoding="utf-8")

    if git("status", "--porcelain"):
        git("add", "-A")
        git("commit", "--amend", "--no-edit", check=False)

    shutil.rmtree(backup_dir, ignore_errors=True)
    state.update({
        "last_upstream_head": head,
        "last_synced_at": now_iso(),
        "last_checked_at": now_iso(),
        "last_result": "synced",
    })
    save_state(state)
    print("  同步完成。建议执行 git log -1 --stat 复核变更，再按需推送到 origin。")
    return 0


def _chunks(items: list[str], size: int = 50):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def push_to_origin(upstream: str, all_refs: bool = False) -> None:
    """Push current branch and tags; optionally mirror all upstream branches.

    Upstream branches are fetched into flat SHA-named refs before pushing so
    names like ``release`` and ``release/2.2.x`` cannot collide as a local
    file/directory under refs/remotes/.
    """
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    spec = f"HEAD:refs/heads/{branch}"
    extra: list[str] = []
    temp_refs: list[str] = []
    try:
        if all_refs or os.environ.get("SENTINELX_SYNC_ALL_REFS") == "1":
            pairs: list[tuple[str, str]] = []
            for line in git("ls-remote", "--heads", upstream).splitlines():
                sha, name = line.split("\t", 1)
                if name.startswith("refs/heads/"):
                    pairs.append((sha, name[len("refs/heads/"):]))
            for batch in _chunks([f"+refs/heads/{name}:refs/sentinelx-mirror/{sha}" for sha, name in pairs]):
                git("fetch", "--no-tags", upstream, *batch)
            temp_refs = [f"refs/sentinelx-mirror/{sha}" for sha, _ in pairs]
            extra = [
                f"+refs/sentinelx-mirror/{sha}:refs/heads/{name}"
                for sha, name in pairs
                if name != branch
            ]
            print(f"[SentinelX] 镜像全量分支：{len(extra)} 个其他分支")
        git("fetch", "--tags", "--force", upstream, "--no-write-fetch-head")
        # Batch refspecs to stay safely below Windows command-line limits.
        batch_specs = [spec, "refs/tags/*:refs/tags/*", *extra]
        for batch in _chunks(batch_specs):
            git("push", "origin", *batch)
        print(f"[SentinelX] 已推送到 origin/{branch} 及标签"
              + (f" 与 {len(extra)} 个上游分支" if extra else ""))
    finally:
        for ref in temp_refs:
            run(["git", "update-ref", "-d", ref], check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="SentinelX 上游更新检查与同步")
    parser.add_argument("--check", action="store_true", help="强制检查上游但不提示同步")
    parser.add_argument("--sync", action="store_true", help="检查并提示是否同步上游")
    parser.add_argument("-y", "--yes", action="store_true", help="非交互确认同步（需配合 --sync）")
    parser.add_argument("--status", action="store_true", help="仅显示本地缓存状态")
    parser.add_argument("--push", action="store_true", help="同步后推送当前分支与标签到 origin")
    parser.add_argument("--sync-refs", action="store_true", help="镜像上游全部分支与标签到 origin（不含本仓库 main）")
    args = parser.parse_args()

    upstream = os.environ.get("SENTINELX_UPSTREAM", DEFAULT_UPSTREAM)
    ref = os.environ.get("SENTINELX_UPSTREAM_REF", DEFAULT_REF)
    interval = float(os.environ.get("SENTINELX_CHECK_INTERVAL", "24"))
    state = load_state()

    if args.status:
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0

    if args.sync_refs:
        push_to_origin(upstream, all_refs=True)
        return 0

    if os.environ.get("SENTINELX_NO_CHECK") == "1":
        print("[SentinelX] 已跳过上游检查 (SENTINELX_NO_CHECK=1)")
        return 0

    force = args.check or args.sync or interval <= 0
    if not force and state and hours_since(state.get("last_checked_at")) < interval:
        print("[SentinelX] 上游检查处于缓存期内，跳过")
        return 0

    print(f"[SentinelX] 检查上游 {upstream} ({ref}) ...")
    try:
        head, tags = ls_remote(upstream, ref)
    except subprocess.CalledProcessError as exc:
        print(f"[SentinelX] 上游检查失败（不影响启动）: {(exc.stderr or '').strip()}", file=sys.stderr)
        return 0
    if not head:
        print("[SentinelX] 未获取到上游分支 HEAD，跳过")
        return 0

    state["last_checked_at"] = now_iso()
    if state.get("last_upstream_head") == head and not force:
        print(f"[SentinelX] 已是最新 ({head[:8]})")
        return 0

    local_tags_before_fetch = set(git("tag", "-l").splitlines())
    fetch_ref(upstream, ref)
    commit_count, changed_files, top_paths = delta_summary(UPSTREAM_HEAD_REF)
    known_tags = set(state.get("known_tags") or local_tags_before_fetch)
    new_tags = [t for t in tags if t not in known_tags]

    has_updates = changed_files > 0 or bool(new_tags) or (commit_count is not None and commit_count > 0)
    if not has_updates:
        state.update({"last_upstream_head": head, "known_tags": tags, "last_result": "up-to-date"})
        save_state(state)
        print(f"[SentinelX] 已是最新 ({head[:8]})")
        return 0

    detail = f"{commit_count} 个新提交" if commit_count is not None else f"{changed_files} 个文件内容差异"
    print(f"[SentinelX] 发现上游更新：{detail}，上游 HEAD {head[:8]}")
    if new_tags:
        print(f"  新标签：{', '.join(new_tags[:6])}" + (" ..." if len(new_tags) > 6 else ""))
    if top_paths:
        print("  涉及能力目录：" + "、".join(f"{p}({n})" for p, n in top_paths))
    print("  本地梳理文档与启动工具将在同步时保留，上游 README 会更新到 README_UPSTREAM.md")

    state["known_tags"] = tags
    state["last_upstream_head"] = head
    save_state(state)

    should_sync = args.sync or os.environ.get("SENTINELX_AUTO_SYNC") == "1"
    if args.check:
        print("  仅检查模式，未执行同步。可运行 python scripts/sentinelx_startup.py --sync 选择同步。")
        return 0
    if not should_sync:
        if not prompt_yes_no("  是否结合原仓库能力同步更新？[y/N]: "):
            state["last_result"] = "declined"
            save_state(state)
            return 0
    elif not args.yes and not os.environ.get("SENTINELX_AUTO_SYNC") == "1":
        if not prompt_yes_no("  确认同步上游更新？[y/N]: "):
            state["last_result"] = "declined"
            save_state(state)
            return 0

    rc = sync_upstream(state, upstream, ref, head)
    if rc == 0 and (args.push or os.environ.get("SENTINELX_AUTO_PUSH") == "1"):
        push_to_origin(upstream)
    return rc


if __name__ == "__main__":
    sys.exit(main())
