import unittest
from types import SimpleNamespace
from unittest.mock import patch

from jarvis.agent import run_computer_agent


def tool_call(call_id, name, arguments="{}"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


class FakeMessage:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []

    def model_dump(self, exclude_none=True):
        return {"role": "assistant", "tool_calls": [
            {"id": call.id, "type": "function",
             "function": {"name": call.function.name,
                          "arguments": call.function.arguments}}
            for call in self.tool_calls
        ]}


class FakeClient:
    def __init__(self):
        self.chat = SimpleNamespace(completions=self)
        self.calls = []
        self.responses = [
            FakeMessage(tool_calls=[
                tool_call("shot-1", "desktop_screenshot"),
                tool_call("windows-1", "list_windows"),
            ]),
            FakeMessage(content="Done."),
        ]

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=self.responses.pop(0))])


class ComputerAgentTests(unittest.TestCase):
    def test_tool_responses_precede_screenshot_user_message(self):
        client = FakeClient()

        def execute(name, args):
            if name == "desktop_screenshot":
                return {"description": "test image", "image_url": "data:image/jpeg;base64,AA=="}
            return {"windows": [{"title": "Notepad"}]}

        with patch("jarvis.agent._execute", side_effect=lambda name, args, approval_callback=None: execute(name, args)):
            answer = run_computer_agent(
                client, "test-model",
                [{"role": "system", "content": "system"}, {"role": "user", "content": "inspect"}],
            )

        self.assertEqual(answer, "Done.")
        history = client.calls[1]["messages"]
        roles = [message["role"] for message in history]
        self.assertEqual(roles[-3:], ["tool", "tool", "user"])
        self.assertEqual(history[-1]["content"][1]["image_url"]["url"], "data:image/jpeg;base64,AA==")

    def test_rejects_unbounded_step_count(self):
        with self.assertRaises(ValueError):
            run_computer_agent(FakeClient(), "test-model", [], max_steps=100)


if __name__ == "__main__":
    unittest.main()
