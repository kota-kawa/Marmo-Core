"""Require discovered tests; only absent optional dependencies may skip cases."""

from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    result = unittest.TextTestRunner().run(suite)
    optional = set()
    if find_spec("numpy") is None:
        optional.add("numpy is not installed")
    if find_spec("numpy") is None or find_spec("usearch") is None:
        optional.add("numpy or usearch is not installed")
    for case, reason in result.skipped:
        print("skipped:", case, reason)
        if not (
            (case.id().startswith("test_vector_index.") and reason in optional)
            or (
                case.id().startswith("test_markdown_skill_frontmatter.")
                and reason == "bundled skills are not available in this checkout"
                and not (root / "resources/skills").is_dir()
            )
        ):
            raise SystemExit("unexpected skip")
    if not result.wasSuccessful() or result.testsRun <= len(result.skipped):
        raise SystemExit(1)
