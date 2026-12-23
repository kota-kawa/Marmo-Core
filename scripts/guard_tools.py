"""Claude Code PreToolUse reminder. Git and verify remain client independent."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET = re.compile(r"(?<![\w.-])\.env(?!\.example\b)(?!\w)|(?<![\w.-])\.private(?:/|\b)")
PR = re.compile(
    r"\bgh\s+pr\s+(?:create|merge)\b|\bgh\s+api\s+graphql\b.*(?:createPullRequest|mergePullRequest|enablePullRequestAutoMerge)",
    re.S,
)


def writes_pr(command):
    for invocation in re.split(r"[;&|\n]", command):
        if not re.search(r"\bgh\s+api\b", invocation):
            continue
        if re.search(r"(?:-X\s*|--method[ =]+)GET\b", invocation):
            continue
        if re.search(r"/pulls(?:/\d+/(?:merge|ccr/auto_merge))?(?=[\s'\"?]|$)", invocation) and re.search(
            r"(?:-X\s*|--method[ =]+)(?:PUT|POST|PATCH)\b|\s(?:-[fF]|--(?:raw-)?field|--input)(?:[ =]|$)", invocation
        ):
            return True
    return bool(PR.search(command))


def deny(reason):
    print(reason, file=sys.stderr)
    raise SystemExit(2)


def main():
    event = json.load(sys.stdin)
    tool = event["tool_name"]
    args = event.get("tool_input", {})
    command = args.get("command", "") if tool == "Bash" else ""
    if SECRET.search(command) or any(
        SECRET.search(str(args.get(k, ""))) for k in ("path", "file_path", "notebook_path", "pattern")
    ):
        deny("Protected file. Use .env.example for configuration names.")
    if writes_pr(command) or tool.endswith(("create_pull_request", "merge_pull_request")):
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        if subprocess.call([sys.executable, "scripts/verify.py", "--require", head], cwd=ROOT, stdout=sys.stderr):
            deny("Verify this clean checkout first. Check the actual remote PR head separately.")


if __name__ == "__main__":
    main()
