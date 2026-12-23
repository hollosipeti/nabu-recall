"""The upstream tool contract must distinguish help from deletion."""
import ast
from pathlib import Path
import unittest


class MemoryToolDescriptionTests(unittest.TestCase):
    def test_help_request_is_not_deletion_and_failure_is_not_confirmation(self):
        path = Path(__file__).parents[1] / "custom_components/nabu_recall/llm.py"
        tree = ast.parse(path.read_text())
        manage = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                      and node.name == "ManageMemory")
        description = ast.literal_eval(next(node.value for node in manage.body
                                            if isinstance(node, ast.Assign)
                                            and any(isinstance(target, ast.Name) and target.id == "description"
                                                    for target in node.targets)))
        self.assertIn("help finding", description)
        self.assertIn("not a deletion instruction", description)
        self.assertIn("nabu_recall__memory_lookup", description)
        self.assertIn("not confirmed", description)


if __name__ == "__main__":
    unittest.main()
