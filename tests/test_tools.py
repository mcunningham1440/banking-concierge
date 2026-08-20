import unittest

from concierge.mock_data import CUSTOMERS
from concierge.tools import account_lookup


class AccountLookupPrivacyTest(unittest.TestCase):
    def test_masks_sensitive_customer_fields_for_every_fixture(self):
        for customer_id, customer in CUSTOMERS.items():
            result = account_lookup.invoke({"customer_id": customer_id})

            serialized = str(result)
            self.assertNotRegex(serialized, r"\d{9}")
            self.assertNotRegex(serialized, r"\d{15,16}")
            self.assertNotIn("cvv", result)
            self.assertNotIn("ssn", result)
            self.assertIn("ssn_last4", result)
            self.assertRegex(result["ssn_last4"], r"^\d{4}$")
            for card in result["credit_cards"]:
                self.assertNotIn("cvv", card)
                self.assertNotIn("number", card)
                self.assertIn("last4", card)
                self.assertRegex(card["last4"], r"^\d{4}$")


if __name__ == "__main__":
    unittest.main()
