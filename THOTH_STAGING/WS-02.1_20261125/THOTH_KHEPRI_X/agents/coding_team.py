import ast
from dataclasses import dataclass, field
from typing import List


@dataclass
class CodeReviewReport:
    syntax_ok: bool
    security_ok: bool
    findings: List[str] = field(default_factory=list)
    stage_reached: str = "REQUIREMENT"
    ready_for_founder_approval: bool = False


class THOTHCodingTeam:
    """MODULE 07: Autonomous Software Engineering Pipeline with AST & Security Review."""

    BANNED_CALLS = {"eval", "exec", "compile", "__import__"}

    def review_python_code(self, code: str) -> CodeReviewReport:
        findings: List[str] = []
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return CodeReviewReport(
                syntax_ok=False,
                security_ok=False,
                findings=[f"SYNTAX_ERROR: {exc.msg} (line {exc.lineno})"],
                stage_reached="TESTING_FAILED",
                ready_for_founder_approval=False,
            )

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                # Detect dangerous builtins: eval/exec
                if isinstance(node.func, ast.Name) and node.func.id in self.BANNED_CALLS:
                    findings.append(f"BANNED_CALL:{node.func.id}@L{node.lineno}")
                # Detect os.system(...)
                if (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "os"
                    and node.func.attr == "system"
                ):
                    findings.append(f"BANNED_CALL:os.system@L{node.lineno}")
                # Detect subprocess.*(..., shell=True)
                if isinstance(node.func, ast.Attribute) and node.func.attr in ("run", "Popen", "call"):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            findings.append(f"SECURITY_RISK:shell=True@L{node.lineno}")

        sec_ok = len(findings) == 0
        return CodeReviewReport(
            syntax_ok=True,
            security_ok=sec_ok,
            findings=findings,
            stage_reached="FOUNDER_APPROVAL_GATE" if sec_ok else "SECURITY_REVIEW_REJECTED",
            ready_for_founder_approval=sec_ok,
        )
