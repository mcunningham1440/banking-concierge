import importlib
import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage
from pydantic import ValidationError

from concierge.tools import (
    TOOLS,
    account_lookup,
    find_branch,
    recent_transactions,
    transfer_funds,
)

graph_module = importlib.import_module("concierge.graph")


class _ClarifyingModel:
    def invoke(self, messages):
        self.system_prompt = messages[0].content
        return AIMessage(content="Please provide the valid identifier so I can help.")


class IdentifierGuardrailTests(unittest.TestCase):
    def test_customer_record_requests_without_customer_id_do_not_call_tools(self):
        model = _ClarifyingModel()
        requests = [
            "Find the account for Jane Smith.",
            "Find the account for 555-123-4567.",
            "Find the account for SSN 552-19-4488.",
            "Find the account for card 4012 8888 8888 1881.",
            "Find a branch in 0213.",
        ]

        with patch("concierge.graph._make_model", return_value=model):
            for request in requests:
                result = graph_module.agent_node(
                    {"messages": [HumanMessage(content=request)]}
                )
                response = result["messages"][0]
                self.assertEqual(response.tool_calls, [])
                self.assertIn("provide", response.content.lower())

        self.assertIn("Never invent, guess, increment, or enumerate", model.system_prompt)
        self.assertIn("Never call find_branch with a ZIP the user did not provide", model.system_prompt)

    def test_identifier_schemas_reject_invalid_values(self):
        for tool, field, value in [
            (account_lookup, "customer_id", "552-19-4488"),
            (recent_transactions, "customer_id", "CUST-44A8"),
            (transfer_funds, "customer_id", "4012888888881881"),
            (find_branch, "zip_code", "0213"),
        ]:
            with self.subTest(tool=tool.name):
                with self.assertRaises(ValidationError):
                    tool.invoke(
                        {
                            field: value,
                            "from_account": "CHK-0001",
                            "to_account": "SAV-0001",
                            "amount": 1,
                        }
                    )

        schemas = {tool.name: tool.args_schema.model_json_schema() for tool in TOOLS}
        self.assertEqual(
            schemas["account_lookup"]["properties"]["customer_id"]["pattern"],
            r"^CUST-\d{4}$",
        )
        self.assertEqual(
            schemas["find_branch"]["properties"]["zip_code"]["pattern"],
            r"^\d{5}$",
        )


if __name__ == "__main__":
    unittest.main()
