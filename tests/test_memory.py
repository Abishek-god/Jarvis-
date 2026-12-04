import tempfile
import unittest
from pathlib import Path
from jarvis.memory import ConversationMemory

class ConversationMemoryTests(unittest.TestCase):
    def test_messages_persist_and_keep_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.sqlite3"
            first = ConversationMemory(path)
            first.add("user", "Hello Jarvis")
            first.add("assistant", "Hello. How can I help?")
            second = ConversationMemory(path)
            self.assertEqual(second.recent(), [
                {"role": "user", "content": "Hello Jarvis"},
                {"role": "assistant", "content": "Hello. How can I help?"},
            ])

    def test_recent_limit_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = ConversationMemory(Path(tmp) / "memory.sqlite3")
            for index in range(5):
                memory.add("user", f"message {index}")
            self.assertEqual(len(memory.recent(2)), 2)
            memory.clear()
            self.assertEqual(memory.recent(), [])

    def test_invalid_role_and_blank_content_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = ConversationMemory(Path(tmp) / "memory.sqlite3")
            memory.add("system", "not a conversation turn")
            memory.add("user", "   ")
            self.assertEqual(memory.recent(), [])

if __name__ == "__main__":
    unittest.main()
