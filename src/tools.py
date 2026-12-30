from pathlib import Path

from src.sandbox import Sandbox
from src.scripts import READ_FILE_SCRIPT,SEARCH_CODE_SCRIPT,APPLY_EDIT_SCRIPT

def refine_response(response:dict | None = None, output:str = "", error:str = None, traceback:bool = False) -> dict:
    result = {"ok":False,"content":"","error":""}
    if error is not None:
        result['error']=error
        return result
    if response.get('returncode') == 0 and not response.get('timed_out'):
        result['ok']=True
        result['content']= response.get("stdout") or output
    elif response.get('timed_out'):
        result['error']="Timed out"
    else:
        if traceback and response is not None:
            result['content']=response.get('stdout')
        result['error']=response.get('stderr')
    return result

def read_file(sandbox: Sandbox, path:str, start_line:int=1, end_line:int=100) -> dict:
    start_line = max(1,start_line)
    end_line = min(end_line,start_line+99)
    response = sandbox.exec(['python', '-B', '-c', READ_FILE_SCRIPT, path, str(start_line), str(end_line)])
    return refine_response(response)

def search_code(sandbox:Sandbox, query:str, max_results:int =30) -> dict:
    max_results = max(1,max_results)
    if query=="":
        return refine_response(error='Query is empty!')
    response = sandbox.exec(['python', '-B', '-c', SEARCH_CODE_SCRIPT,query,str(max_results)])
    return refine_response(response,"No matches found")

def apply_edit(sandbox:Sandbox, path:str, old_str:str, new_str:str) -> dict:
    if old_str=="":
        return refine_response(error='old_str is empty.')
    p=Path(path)
    if p.name.startswith('test_') or p.name.endswith('_test.py') or 'test' in p.parts or 'tests' in p.parts:
        return refine_response(error='Access denied')
    response = sandbox.exec(['python','-B','-c',APPLY_EDIT_SCRIPT,path,old_str,new_str])
    return refine_response(response)

def run_pytest(sandbox:Sandbox,target:str | None = None) -> dict:
    if target is None: target = ''
    target=target.strip()
    if target.startswith('-'):
        return refine_response(error='no flags allowed')
    if target=="":
        response = sandbox.exec(['python', '-B', '-m', 'pytest', '-o', 'cache_dir=/tmp/pytest_cache', '-v'])
    else:
        response = sandbox.exec(['python', '-B', '-m', 'pytest', target, '-o', 'cache_dir=/tmp/pytest_cache', '-v'])
    return refine_response(response,traceback=True)

def dispatch_tool(sandbox:Sandbox, name:str, args:dict | None = None) -> dict:
    if args is None: args={}
    try:
        if name=='read_file':
            return read_file(sandbox,**args)
        elif name=='search_code':
            return search_code(sandbox,**args)
        elif name=='apply_edit':
            return apply_edit(sandbox,**args)
        elif name=='run_pytest':
            return run_pytest(sandbox,**args)
        else:
            return refine_response(error="Unknown tool name")
    except TypeError as e:
        return refine_response(error=f"Incorrect arguments: {e}")

if __name__=='__main__':
    path = 'testfiles'
    with Sandbox(path) as s:
        # print(dispatch_tool(s,'run_pytest'))
        print(dispatch_tool(s,'search_code',{'query':'def combine(a:list[int],b:list[int]) -> list[int]:\n    c=[]\n    for i in range(len(a)):\\n        if a[i] in b:\n            c.append(b.pop(i))'}))
        print(dispatch_tool(s,'read_file',{'path':'sim.py','start_line':0,'end_line':5}))
        # print(dispatch_tool(s,'search_code',{'path':'test_bugs.py','old_str':'def','new_str':''}))