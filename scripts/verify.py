"""Run repository checks. Only a clean, fully checked commit earns a local receipt."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).rstrip("\n")


def files(*args):
    return set(git(*args).split("\0")) - {""}


def protected(base):
    errors = []
    paths = files("ls-files", "-z") | files("ls-files", "--others", "--exclude-standard", "-z")
    for name in sorted(paths):
        path = Path(name)
        if (
            any((p == ".env" or p.startswith(".env.")) and p != ".env.example" for p in path.parts)
            or ".private" in path.parts
            or name.startswith("resources/skills/")
            and len(path.parts) > 3
        ):
            errors.append(f"restricted file: {name}")
    # Read the baseline from the base commit as well: editing the manifest
    # and the protected file in one PR must not silently redefine history.
    manifest = "scripts/frozen.json"
    expected = json.loads((ROOT / manifest).read_text())
    if git("ls-tree", base, "--", manifest):
        old = json.loads(git("show", f"{base}:{manifest}"))
        if not old.items() <= expected.items():
            errors.append("existing frozen entries cannot change")
    tracked = files("ls-files", "-z")
    for name, oid in expected.items():
        if Path(name).is_absolute() or ".." in Path(name).parts or name not in tracked:
            errors.append(f"untracked or invalid frozen path: {name}")
            continue
        path = ROOT / name
        if (
            name not in paths
            or not path.is_file()
            or path.is_symlink()
            or git("hash-object", "--no-filters", "--", name) != oid
        ):
            errors.append(f"frozen file changed or missing: {name}")
    for name in paths:
        if name.startswith("tests/fixtures/compat/v0.3.0/") and name not in expected:
            errors.append(f"unexpected file inside frozen directory: {name}")
    if len((ROOT / "AGENTS.md").read_text().splitlines()) > 150:
        errors.append("AGENTS.md exceeds 150 lines; move procedures to the guide")
    return errors


def run(cmd):
    print("+", *cmd, flush=True)
    result = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
    return result.returncode == 0


def check_all(commands):
    with ThreadPoolExecutor(max_workers=4) as pool:
        failed = [cmd for cmd, ok in zip(commands, pool.map(run, commands)) if not ok]
    if failed:
        raise SystemExit("failed: " + ", ".join(" ".join(c) for c in failed))


def state(base):
    if git("status", "--porcelain", "--untracked-files=all"):
        raise SystemExit("commit all intended changes first; working tree is not clean")
    return {"head": git("rev-parse", "HEAD"), "base": git("rev-parse", base)}


def checks(changed, quick):
    names = ["check_guards", "check_doc_paths", "check_env_documentation", "check_boundaries", "release_check"]
    commands = [[PY, f"scripts/{name}.py"] for name in names]
    if quick:
        check_all(commands)
        return
    commands.extend(
        [
            [PY, "scripts/check_prompts.py"],
            ["ruff", "check", "marmo_core", "tests", "scripts", "tools"],
            ["mypy", "marmo_core"],
            ["check-manifest"],
        ]
    )
    check_all(commands)
    subprocess.run([PY, "-W", "error::ResourceWarning", "scripts/run_tests.py"], check=True)
    if any(
        p.startswith(("marmo_core/", "resources/", "examples/", "assets/"))
        or p in {"pyproject.toml", "MANIFEST.in", "README.md"}
        for p in changed
    ):
        import tempfile

        with tempfile.TemporaryDirectory() as out:
            subprocess.run([PY, "-m", "build", "--outdir", out], check=True)
            (wheel,) = Path(out).glob("*.whl")
            check_all(
                [[PY, "-m", "twine", "check", *map(str, Path(out).iterdir())], ["check-wheel-contents", str(wheel)]]
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--static", action="store_true", help="fast push checks only")
    mode.add_argument("--ci", action="store_true", help="local checks without a PR receipt")
    mode.add_argument("--require", metavar="PR_HEAD", help="require receipt for the given full SHA")
    parser.add_argument("--base", default="origin/main")
    args = parser.parse_args()
    os.chdir(ROOT)
    base = git("merge-base", args.base, "HEAD")
    receipt = Path(git("rev-parse", "--git-path", "routing-verified.json"))
    full = not (args.static or args.ci)
    if full:
        initial = state(args.base)
        if initial["base"] != base:
            raise SystemExit("integrate the current PR base and verify again")
        if args.require:
            if args.require != initial["head"] or not receipt.is_file() or json.loads(receipt.read_text()) != initial:
                raise SystemExit("missing or stale verification; run scripts/verify.py")
            print("verified", initial)
            return
        receipt.unlink(missing_ok=True)

    errors = protected(base)
    if errors:
        raise SystemExit("\n".join(errors))
    changed = files("diff", "--name-only", "-z", base) | files("ls-files", "--others", "--exclude-standard", "-z")
    checks(changed, args.static)
    if full:
        if initial != state(args.base):
            raise SystemExit("HEAD or base changed during verification")
        receipt.write_text(json.dumps(initial) + "\n")
    print("OK", git("rev-parse", "HEAD"), "static" if args.static else "ci" if args.ci else "full")


if __name__ == "__main__":
    main()
