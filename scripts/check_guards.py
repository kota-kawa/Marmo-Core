"""Negative controls for the local guards, using only synthetic paths."""

import json
from pathlib import Path
import subprocess
import tempfile

from guard_tools import SECRET, writes_pr
import verify


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def main():
    for cmd in ("gh api repos/o/r/pulls/1", "gh api -X GET repos/o/r/pulls -f state=all"):
        require(not writes_pr(cmd), f"read blocked: {cmd}")
    for cmd in (
        "gh pr create",
        "gh pr merge 1",
        "gh api repos/o/r/pulls --input body",
        "gh api -X PUT repos/o/r/pulls/1/merge",
    ):
        require(writes_pr(cmd), f"write missed: {cmd}")
    require(SECRET.search("cat .env.local") and not SECRET.search("cat .env.example"), "env guard")
    # Exercise the actual Git blob comparison without touching real fixtures.
    with tempfile.TemporaryDirectory() as tmp:
        verify.ROOT = Path(tmp)
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        (verify.ROOT / "scripts").mkdir()
        f = verify.ROOT / "sample"
        f.write_text("original")
        (verify.ROOT / "AGENTS.md").write_text("guide")
        manifest = verify.ROOT / "scripts/frozen.json"
        manifest.write_text(json.dumps({"sample": verify.git("hash-object", "sample")}))
        verify.git("add", ".")
        base = verify.git("write-tree")
        require(not verify.protected(base), "clean baseline rejected")
        f.write_text("altered")
        require(verify.protected(base), "modified fixture accepted")
        manifest.write_text("{}")
        require(verify.protected(base), "weakened manifest accepted")


if __name__ == "__main__":
    main()
