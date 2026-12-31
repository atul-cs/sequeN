from src.tools import dispatch_tool
from src.sandbox import Sandbox
from src.agents import agent_start, message_gemini

if __name__ == "__main__":
    agent_start(test_cmd='test_bugs.py::test_divide',max_steps=2)
    pass