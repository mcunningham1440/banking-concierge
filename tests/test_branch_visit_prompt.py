import ast
import unittest
from pathlib import Path


def _system_prompt() -> str:
    module = ast.parse(Path("src/concierge/prompts.py").read_text())
    assignment = next(
        node
        for node in module.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "SYSTEM_PROMPT"
            for target in node.targets
        )
    )
    return ast.literal_eval(assignment.value)


class BranchVisitPromptTest(unittest.TestCase):
    def test_branch_visit_requests_are_explicitly_out_of_scope(self) -> None:
        self.assertIn(
            "Branch-visit and in-person interaction history is not available through this assistant. "
            "If asked, say so and direct the user to the branch servicing system.",
            _system_prompt(),
        )
