"""Create and find session handoff documents.

    handoff.py new <slug>   write .handoff/HANDOFF-<date>-<slug>.md from the template,
                            prefilled with the date and, inside a git repository, the
                            branch, the last commits and the working tree status
    handoff.py latest       print the path of the newest handoff document
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "handoff-template.md"
DEFAULT_DIR = ".handoff"
NAME_PATTERN = re.compile(r"^HANDOFF-(?P<date>\d{4}-\d{2}-\d{2})-.+\.md$")
GIT_BLOCK = re.compile(r"<!-- git:start -->\n.*?<!-- git:end -->\n", re.DOTALL)
GIT_MARKERS = re.compile(r"<!-- git:(start|end) -->\n")
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")
COMMIT_COUNT = 5


@dataclass
class GitInfo:
    branch: str
    commits: str
    status: str


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60].rstrip("-")


def run_git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.rstrip("\n")


def git_info(root: Path) -> GitInfo | None:
    if shutil.which("git") is None:
        return None
    if run_git(root, "rev-parse", "--is-inside-work-tree") != "true":
        return None
    # symbolic-ref also works in a repository with no commits yet, unlike rev-parse HEAD.
    branch = run_git(root, "symbolic-ref", "--short", "-q", "HEAD")
    if not branch:
        short = run_git(root, "rev-parse", "--short", "HEAD")
        branch = f"detached at {short}" if short else "unknown"
    commits = run_git(root, "log", f"-{COMMIT_COUNT}", "--format=%h %ad %s", "--date=short")
    status = run_git(root, "status", "--short")
    return GitInfo(
        branch=branch,
        commits=commits or "(no commits yet)",
        status=status or "(clean)",
    )


def render(template: str, values: dict[str, str], git: GitInfo | None) -> str:
    if git is None:
        text = GIT_BLOCK.sub("", template)
    else:
        text = GIT_MARKERS.sub("", template)
        values = {**values, "branch": git.branch, "commits": git.commits, "status": git.status}
    # One pass, so a value that happens to contain "{{date}}" is never expanded again.
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def unique_path(directory: Path, base_name: str) -> Path:
    candidate = directory / f"{base_name}.md"
    counter = 2
    while candidate.exists():
        candidate = directory / f"{base_name}-{counter}.md"
        counter += 1
    return candidate


def is_ignored(root: Path, directory: Path) -> bool | None:
    if shutil.which("git") is None or run_git(root, "rev-parse", "--is-inside-work-tree") != "true":
        return None
    try:
        result = subprocess.run(
            ["git", "check-ignore", "-q", str(directory / "probe.md")],
            cwd=root, capture_output=True, timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    # check-ignore exits 0 when ignored, 1 when not, and 128 on errors.
    if result.returncode not in (0, 1):
        return None
    return result.returncode == 0


def command_new(args: argparse.Namespace) -> int:
    root: Path = args.root.resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1
    slug = slugify(args.slug)
    if not slug:
        print("error: the slug needs at least one letter or digit", file=sys.stderr)
        return 1
    try:
        template = args.template.read_text(encoding="utf-8")
    except OSError as error:
        print(f"error: cannot read template {args.template}: {error.strerror or error}", file=sys.stderr)
        return 1

    today = args.date or dt.date.today().isoformat()
    directory = root / args.dir
    directory.mkdir(parents=True, exist_ok=True)
    path = unique_path(directory, f"HANDOFF-{today}-{slug}")

    values = {
        "title": args.title or args.slug,
        "date": today,
        "project": root.name,
    }
    text = render(template.replace("\r\n", "\n"), values, git_info(root))
    path.write_bytes(text.encode("utf-8"))
    print(path)

    if is_ignored(root, directory) is False:
        print(
            f"note: {args.dir}/ is not ignored by git. Add it to .gitignore unless you want "
            "handoffs committed.",
            file=sys.stderr,
        )
    return 0


def find_handoffs(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    found = [p for p in directory.iterdir() if p.is_file() and NAME_PATTERN.match(p.name)]
    # The date in the name wins; modification time breaks ties within the same day.
    return sorted(found, key=lambda p: (NAME_PATTERN.match(p.name).group("date"), p.stat().st_mtime_ns))


def command_latest(args: argparse.Namespace) -> int:
    directory = args.root.resolve() / args.dir
    handoffs = find_handoffs(directory)
    if not handoffs:
        print(f"error: no handoff documents in {directory}", file=sys.stderr)
        return 1
    print(handoffs[-1])
    return 0


def valid_date(value: str) -> str:
    try:
        return dt.date.fromisoformat(value).isoformat()
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"not a YYYY-MM-DD date: {value}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create and find session handoff documents.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=Path.cwd(), help="project root (default: current directory)")
    common.add_argument("--dir", default=DEFAULT_DIR, help=f"handoff folder under the root (default: {DEFAULT_DIR})")
    sub = parser.add_subparsers(dest="command", required=True)

    new = sub.add_parser("new", parents=[common], help="create a handoff document from the template")
    new.add_argument("slug", help="a few words naming the work, e.g. 'csv export'")
    new.add_argument("--title", help="heading for the document (default: the slug as typed)")
    new.add_argument("--date", type=valid_date, help="date to use instead of today (YYYY-MM-DD)")
    new.add_argument("--template", type=Path, default=TEMPLATE, help="template file to fill in")
    new.set_defaults(handler=command_new)

    latest = sub.add_parser("latest", parents=[common], help="print the path of the newest handoff")
    latest.set_defaults(handler=command_latest)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
