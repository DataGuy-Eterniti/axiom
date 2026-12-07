import unittest
from unittest.mock import Mock

from axiom.agent.schema import REPAIR_SCHEMA
from axiom.sie.generation import GenerationAdapter


class GrammarTests(unittest.TestCase):

    def test_grammar_forwarded(self):

        client = Mock()

        client.generate.return_value = {
            "text": "{}",
            "finish_reason": "stop",
            "usage": {},
        }

        grammar = {
            "json_schema": REPAIR_SCHEMA,
            "label": "axiom_repair",
            "strict": True,
        }

        adapter = GenerationAdapter(
            client=client,
            model="test-model",
            grammar=grammar,
            max_new_tokens=1024,
        )

        adapter.generate("Generate a repair.")

        kwargs = client.generate.call_args.kwargs

        self.assertEqual(kwargs["grammar"], grammar)
        self.assertEqual(kwargs["seed"], 42)
        self.assertEqual(kwargs["max_oom_retries"], 0)

    def test_grammar_optional(self):

        client = Mock()

        client.generate.return_value = {
            "text": "{}",
            "usage": {},
        }

        adapter = GenerationAdapter(
            client=client,
            model="test-model",
        )

        adapter.generate("Test prompt")

        self.assertNotIn(
            "grammar",
            client.generate.call_args.kwargs,
        )


if __name__ == "__main__":
    unittest.main()
