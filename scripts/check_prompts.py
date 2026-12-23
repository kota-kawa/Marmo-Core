"""Capture requests at the mock provider boundary. No model or network required."""

from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests" / "fixtures" / "prompt_requests.json"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))  # Always inspect this checkout, even with another wheel installed.

from marmo_core import (  # noqa: E402 - use the local source tree
    HydeRetriever,
    Kernel,
    LexicalRetriever,
    LLMCatalogRetriever,
    LLMPlanner,
    LLMQueryDecomposer,
    LLMRerankRetriever,
    LLMResponse,
    LLMSetSelector,
    MockLLMProvider,
    ResourceDefinition,
    ResourceRegistry,
    SearchQuery,
    SelectionContext,
)


def calculator(operation: str) -> ResourceDefinition:
    return ResourceDefinition.from_mapping(
        {
            "id": f"tool.demo.{operation}",
            "kind": "tool",
            "name": operation,
            "version": "1.0.0",
            "description": f"Calculator to {operation} numbers.",
            "capabilities": ["calculator"],
            "input_summary": "numbers",
            "output_summary": "result",
            "required_permissions": [],
            "cost_estimate": 0.0,
            "latency_class": "fast",
            "side_effect": "none",
            "trust_level": "core",
            "ref": f"tool://demo/{operation}",
            "tags": [],
            "input_schema": {
                "type": "object",
                "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                "required": ["a", "b"],
            },
        }
    )


def requests() -> dict:
    registry = ResourceRegistry()
    tools = [calculator("add"), calculator("multiply")]
    for tool in tools:
        registry.add(tool)
    query = SearchQuery(task="Add two numbers with the calculator", top_k=2)
    inner = LexicalRetriever()
    candidates = inner.search(registry, query)
    calls = {}

    def mock(role: str, content: str) -> MockLLMProvider:
        provider = MockLLMProvider(script=[LLMResponse(content=content)])
        calls[role] = provider.requests
        return provider

    HydeRetriever(mock("hyde", "Add numbers"), inner).search(registry, query)
    LLMRerankRetriever(mock("rerank", "[]"), inner).search(registry, query)
    LLMCatalogRetriever(mock("catalog", "[]"), inner).search(registry, query)
    LLMQueryDecomposer(mock("decompose", '["add", "multiply"]')).decompose(query.task)
    LLMPlanner(mock("plan", "[]")).plan(query.task, tools)
    for role, show in (("set", True), ("set_hidden", False)):
        selector = LLMSetSelector(mock(role, '{"status":"abstain"}'), show_constraints=show)
        selector.select(candidates, context=SelectionContext(task=query.task, budget_cost=1))

    single = ResourceRegistry()
    single.add(tools[0])
    provider = MockLLMProvider(tool_arguments={"tool.demo.add": {"a": 2, "b": 3}})
    kernel = Kernel(single, provider, tool_implementations={"tool.demo.add": lambda a, b: {"sum": a + b}})
    result = kernel.run_goal("Add 2 and 3 with the calculator")
    if result.status != "completed" or len(result.tool_results) != 1:
        raise ValueError("the offline calculator scenario did not complete")
    calls["kernel"] = provider.requests
    for role, recorded in calls.items():
        if not recorded:
            raise ValueError(f"{role}: no model input captured")
    return calls


# Flag lists of quoted input examples, not output schemas or lexical retrieval.
EXAMPLES = re.compile(r'(?:e\.g\.|such as|for example|例えば|たとえば)[,、: ]*["「][^"」\n]+["」][,、 ]+["「]', re.I)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace the fixture for review")
    args = parser.parse_args()
    calls = requests()
    for role, records in calls.items():
        for record in records:
            for message in record["messages"]:
                if message["role"] == "system" and EXAMPLES.search(message["content"]):
                    print(f"{role}: review the list of input examples in the system prompt")
                    return 1
    actual = json.dumps(calls, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.write:
        SNAPSHOT.write_text(actual, encoding="utf-8")
        return 0
    expected = SNAPSHOT.read_text(encoding="utf-8")
    if expected == actual:
        return 0
    print("Model inputs changed. Review the diff and compare held-out inputs before refreshing the fixture.")
    sys.stdout.writelines(
        difflib.unified_diff(
            expected.splitlines(True),
            actual.splitlines(True),
            fromfile=SNAPSHOT.name,
            tofile="actual",
        )
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
