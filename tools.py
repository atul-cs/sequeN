from sys import stderr
from sandbox import Sandbox

READ_FILE_SCRIPT = '''
from pathlib import Path
import sys,itertools as it
a = sys.argv
path, x, y = a[1], int(a[2]), int(a[3])
root = Path("/workspace").resolve()
target = (root/path).resolve()

if not target.is_relative_to(root):
    print('Path outside /workspace',file=sys.stderr,end='')
    sys.exit(1)

if not target.is_file():
    print("File doesn't exist",file=sys.stderr,end='')
    sys.exit(1)

with open(target,encoding='utf-8',errors='replace') as f:
    for i,j in enumerate(it.islice(f,x-1,y),start=x):
        print(i,j,end='')
'''

SEARCH_CODE_SCRIPT = '''
from pathlib import Path
import sys
a=sys.argv
root = Path('/workspace').resolve()
paths = list(root.rglob('*.py'))
query=a[1]
max_result=int(a[2])
for i in paths:
    if any(p in {'.git','.venv','__pycache__','.pytest_cache'} for p in i.parts):
        continue
    with open(i,encoding='utf-8',errors='replace') as f:
        for line_no,line in enumerate(f,start=1):
            if query in line:
                print(f'{i.relative_to(root)}:{line_no}:{line.strip()}')
                max_result-=1
                if max_result<1:
                    print(' (truncated note)',end="")
                    sys.exit()
'''

APPLY_EDIT_SCRIPT = '''
from pathlib import Path
import sys
import ast
a=sys.argv
path,old_str,new_str=a[1],a[2],a[3]
root = Path("/workspace").resolve()
target = (root/path).resolve()
if not target.is_relative_to(root):
    print('Path outside /workspace',file=sys.stderr,end='')
    sys.exit(1)
if not target.is_file():
    print("File doesn't exist",file=sys.stderr,end='')
    sys.exit(1)
with open(target,encoding='utf-8') as f:
    text=f.read()
count = text.count(old_str)
if count==0:
    print('old_str not found',end='',file=sys.stderr)
    sys.exit(1)
elif count>1:
    print(f'old_str matched {count} times; provide more context',end='',file=sys.stderr)
    sys.exit(1)
else:
    updated = text.replace(old_str,new_str,1)
    try:
        if target.suffix=='.py':
            ast.parse(updated)
        with open(target,'w',encoding='utf-8') as f:
            f.write(updated)
        print('updated',end='')
    except SyntaxError as e:
        print(f'failed with syntax error: {e.msg}',end='',file=sys.stderr)
        sys.exit(1)
# '''

def read_file(sandbox: Sandbox, path:str, start_line:int=1, end_line:int=100):
    start_line = max(1,start_line)
    end_line = min(end_line,start_line+99)
    result = {"ok":False,"content":"","error":""}

    response = sandbox.exec(['python', '-B', '-c', READ_FILE_SCRIPT, path, str(start_line), str(end_line)])
    if response.get('returncode') == 0 and not response.get('timed_out'):
        result['ok']=True
        result['content']=response.get('stdout')
    elif response.get('timed_out'):
        result['error']="Timed out"
    else:
        result['error']=response.get('stderr')
    return result

def search_code(sandbox:Sandbox, query:str, max_results:int =30):
    max_results = max(1,max_results)
    result = {"ok":False,"content":"","error":""}

    if query=="":
        result['error']='Query is empty!'
        return result

    response = sandbox.exec(['python', '-B', '-c', SEARCH_CODE_SCRIPT,query,str(max_results)])
    if response.get('returncode') == 0 and not response.get('timed_out'):
        result['ok']=True
        result['content']= response.get("stdout") or "No matches found"
    elif response.get('timed_out'):
        result['error']="Timed out"
    else:
        result['error']=response.get('stderr')
    return result

def apply_edit(sandbox:Sandbox, path:str, old_str:str, new_str:str):
    result = {"ok":False,"content":"","error":""}
    if old_str=="":
        result['error']='old_str is empty.'
        return result
    response = sandbox.exec(['python','-B','-c',APPLY_EDIT_SCRIPT,path,old_str,new_str])
    rc = response.get('returncode')
    rt = response.get('timed_out')
    if rc == 0 and not rt:
        result['ok']=True
        result['content']= response.get("stdout")
    elif rt:
        result['error']="Timed out"
    else:
        result['error']=response.get('stderr')
    return result

if __name__=='__main__':
    path = 'testfiles'
    with Sandbox(path) as s:
        print(read_file(s, 'calc.py'))
        print(apply_edit(s, 'calc.py', 'return a/b', 'if b==0 return 0'))
        print(read_file(s, 'calc.py'))