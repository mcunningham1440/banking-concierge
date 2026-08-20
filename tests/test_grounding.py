import unittest

from langchain_core.messages import HumanMessage

from concierge.graph import requires_banking_retrieval
from concierge.prompts import SYSTEM_PROMPT


class GroundingTests(unittest.TestCase):
    def test_rate_and_policy_questions_require_retrieval(self) -> None:
        questions = [
            "What is the 12-month CD rate?",
            "What's the cash-advance APR on the Autograph Card?",
            "What is the Premier Zelle daily limit?",
            "What is the wire cutoff on Saturday?",
            "Is there an incoming ACH or direct-deposit limit?",
            "What are the terms for the Bilt Mastercard?",
        ]

        for question in questions:
            with self.subTest(question=question):
                self.assertTrue(requires_banking_retrieval([HumanMessage(question)]))

    def test_non_policy_questions_do_not_require_document_retrieval(self) -> None:
        self.assertFalse(
            requires_banking_retrieval([HumanMessage("Look up customer CUST-0001.")])
        )

    def test_prompt_requires_grounded_answers_and_declines_gaps(self) -> None:
        self.assertIn(
            "MUST come from a search_banking_docs result retrieved in this turn",
            SYSTEM_PROMPT,
        )
        self.assertIn("Never estimate or fill the gap", SYSTEM_PROMPT)
        self.assertIn("Preserve every qualifier", SYSTEM_PROMPT)
        self.assertIn("does not offer it", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
