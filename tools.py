from sandbox import Sandbox

SCRIPT = '''
import sys,itertools as it
from pathlib import Path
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

with open(target,encoding='utf-8') as f:
    for i,j in enumerate(it.islice(f,x-1,y),start=x):
        print(i,j,end='')
'''

def read_file(sandbox: Sandbox, path:str, start_line:int=1, end_line:int=100):
    start_line = max(1,start_line)
    end_line = min(end_line,start_line+99)
    result = {"ok":False,"content":"","error":""}

    response = sandbox.exec(['python', '-B', '-c', SCRIPT, path, str(start_line), str(end_line)])
    if response.get('returncode') == 0 and not response.get('timed_out'):
        result['ok']=True
        result['content']=response.get('stdout')
    elif response.get('timed_out'):
        result['error']="Timed out"
    else:
        result['error']=response.get('stderr')
    return result

def search_code(sandbox:Sandbox, query:str, max_results=30):
    result = {"ok":False,"content":"","error":""}
    if query=="":
        result['error']='Query is empty!'
        return result
    
    # sandbox.exec()


if __name__=='__main__':
    path = 'testfiles'
    with Sandbox(path) as s:
        print(read_file(s, 'sim.py',3, 5))