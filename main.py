from src.tools import dispatch_tool
from src.sandbox import Sandbox
from src.agents import agent_start

if __name__ == "__main__":
    agent_start()
    # with Sandbox('testfiles') as s:
        # test_cmd='test_bugs.py::test_divide'
        # print(dispatch_tool(s,'run_pytest',{'target':test_cmd} if test_cmd else None).get('ok'))
        # agent_start
    pass