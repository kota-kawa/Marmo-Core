"""Negative controls for repository checks and model-driven tool selection."""

from __future__ import annotations

from contextlib import redirect_stdout
from dataclasses import replace
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from marmo_core import Kernel, LLMResponse, LLMSetSelector, MockLLMProvider, ResourceRegistry
from scripts import check_boundaries, check_prompts


class BoundaryTests(unittest.TestCase):
    def test_distinguishes_startup_cycles_from_lazy_and_typing_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("from .b import B\n")
            other = root / "b.py"
            with (
                patch.dict(check_boundaries.MODEL_CALLS, clear=True),
                patch.dict(check_boundaries.RUNTIME_CALLS, clear=True),
            ):
                other.write_text("if TYPE_CHECKING:\n    from . import a\ndef worker():\n    import marmo_core.a\n")
                self.assertEqual(check_boundaries.check(root), [])
                other.write_text("from marmo_core import a\n")
                self.assertIn("dependency cycle", check_boundaries.check(root)[0])
                other.write_text("from .a import A\n")
                self.assertIn("dependency cycle", check_boundaries.check(root)[0])

    def test_lazy_imports_and_unreviewed_calls_still_cross_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "retriever.py").write_text(
                "def run():\n    import benchmarks.data\n    from .selector import SetSelector\n"
                "    model.complete([])\n    self.tool_runtime.execute()\n"
            )
            errors = "\n".join(check_boundaries.check(root))
            for violation in (
                "development dependency benchmarks",
                "forbidden dependency on selector",
                "retriever: 1 model",
                "retriever: 1 runtime",
            ):
                self.assertIn(violation, errors)

    def test_changed_input_fails_without_rewriting_the_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "snapshot.json"
            fixture.write_text("{}\n")
            with patch.object(check_prompts, "SNAPSHOT", fixture), patch("sys.argv", ["check_prompts.py"]):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(check_prompts.main(), 1)
            self.assertIn('"tools": [', output.getvalue())
            self.assertEqual(fixture.read_text(), "{}\n")

    def test_model_selection_cannot_expose_an_unavailable_tool(self) -> None:
        for reply, permissions in (
            ("{invalid", ()),
            ('{"status":"selected","ids":["tool.outside"]}', ()),
            ('{"status":"selected","ids":["tool.demo.add"]}', ("restricted",)),
        ):
            with self.subTest(reply=reply):
                tool = check_prompts.calculator("add")
                registry = ResourceRegistry()
                registry.add(replace(tool, metadata=replace(tool.metadata, required_permissions=permissions)))
                chooser = MockLLMProvider(script=[LLMResponse(content=reply)])
                model = MockLLMProvider()
                handler = Mock()
                kernel = Kernel(
                    registry, model, selector=LLMSetSelector(chooser), tool_implementations={tool.metadata.id: handler}
                )
                result = kernel.run_goal("Add 2 and 3 with the calculator")
                self.assertEqual(len(chooser.requests), 1)
                self.assertTrue(model.requests)
                for request in model.requests:
                    self.assertEqual(request["tools"], [])
                handler.assert_not_called()
                self.assertFalse(result.tool_results)
