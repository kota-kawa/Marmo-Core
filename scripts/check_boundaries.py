"""Check static runtime dependencies and make new model/runtime call sites visible."""

from __future__ import annotations

import ast
from collections import Counter
from graphlib import CycleError, TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "marmo_core"

# Changes to these counts need review against the budget and policy gates. Keep
# the counts exact so removing a call does not leave room for a new bypass.
MODEL_CALLS = {"budget": 1, "decomposition": 1, "kernel": 2, "llm": 1, "llm_routing": 4, "planner": 1}
RUNTIME_CALLS = {"agent_runtime": 1, "kernel": 3, "mcp_server": 1}
FORBIDDEN = {
    "kernel": {"adaptive", "evaluator"},
    "retriever": {"selector", "policy", "tool_runtime", "agent_runtime"},
    "selector": {"retriever", "tool_runtime", "agent_runtime"},
    "models": {"retriever", "selector", "policy", "llm"},
    "policy": {"retriever", "selector", "tool_runtime", "agent_runtime"},
}


class Dependencies(ast.NodeVisitor):
    def __init__(self, package: str):
        self.package = package
        self.imports: set[str] = set()
        self.eager: set[str] = set()
        self.deferred = False
        self.models = 0
        self.executions = 0

    def visit_If(self, node: ast.If) -> None:
        if ast.unparse(node.test) in {"TYPE_CHECKING", "typing.TYPE_CHECKING"}:
            for child in node.orelse:
                self.visit(child)
        else:
            self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # A local import in a child-process worker cannot create a startup
        # cycle. It still has to obey all other layer rules.
        previous = self.deferred
        self.deferred = True
        self.generic_visit(node)
        self.deferred = previous

    visit_AsyncFunctionDef = visit_FunctionDef

    def dependency(self, name: str) -> None:
        self.imports.add(name)
        if not self.deferred:
            self.eager.add(name)

    def visit_Import(self, node: ast.Import) -> None:
        for item in node.names:
            self.dependency(item.name)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        target = resolve_name("." * node.level + (node.module or ""), self.package)
        if target == "marmo_core" or not node.module:
            for item in node.names:
                self.dependency(f"{target}.{item.name}")
        else:
            self.dependency(target)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute):
            if node.func.attr in {"complete", "complete_bounded"}:
                self.models += 1
            if node.func.attr == "execute" and isinstance(node.func.value, (ast.Attribute, ast.Name)):
                if ast.unparse(node.func.value).split(".")[-1] in {"tool_runtime", "agent_runtime"}:
                    self.executions += 1
        self.generic_visit(node)


def check(root: Path) -> list[str]:
    graph: dict[str, set[str]] = {}
    models: Counter[str] = Counter()
    executions: Counter[str] = Counter()
    errors = []
    paths = sorted(root.rglob("*.py"))
    modules = {path.relative_to(root).parts[0].removesuffix(".py") for path in paths}
    for path in paths:
        rel = path.relative_to(root).with_suffix("")
        name = ".".join(rel.parts)
        package = ".".join(("marmo_core", *rel.parts[:-1]))
        visitor = Dependencies(package)
        visitor.visit(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        models[name] = visitor.models
        executions[name] = visitor.executions
        graph[name] = set()
        for dep in sorted(visitor.imports):
            if dep.partition(".")[0] in {"benchmarks", "tests", "experiments", "scripts", "tools"}:
                errors.append(f"{name}: development dependency {dep}")
            if dep == "marmo_core" or (dep.startswith("marmo_core.") and dep.split(".")[1] not in modules):
                errors.append(f"{name}: import the owning module instead of the public facade {dep}")
            if not dep.startswith("marmo_core."):
                continue
            target = dep.removeprefix("marmo_core.")
            if dep in visitor.eager:
                graph[name].add(target)
            if target in FORBIDDEN.get(name, set()) or (
                target in {"kernel", "providers", "cli"} and name not in {"__init__", "cli"}
            ):
                errors.append(f"{name}: forbidden dependency on {target}")

    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        errors.append("dependency cycle: " + " -> ".join(exc.args[1]))
    for label, actual, allowed in (("model", models, MODEL_CALLS), ("runtime", executions, RUNTIME_CALLS)):
        for name in sorted(actual.keys() | allowed.keys()):
            count = allowed.get(name, 0)
            if actual[name] != count:
                errors.append(f"{name}: {actual[name]} {label} calls, expected {count}. Review the gates and counts.")
    return errors


if __name__ == "__main__":
    problems = check(PACKAGE)
    for problem in problems:
        print(problem)
    raise SystemExit(bool(problems))
