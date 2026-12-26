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
if 'test' in target.parts or 'tests' in target.parts or target.name.startswith('test_') or target.name.endswith('_test.py'):
    print("Access Denied",file=sys.stderr,end='')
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
        print(f'SyntaxError at line {e.lineno}: {e.msg}',end='',file=sys.stderr)
        sys.exit(1)
'''

TOOLS: list[dict]=[
    {
        'type':'function',
        'function':{
            'name':'read_file',
            'description':'to read a specific file',
            'parameters':{
                'type':'object',
                'properties':{
                    'path':{
                        'type':'string',
                        'description':'path of the file'
                    },
                    'start_line':{
                        'type':'integer',
                        'description':'to read line from line number, default is 1'
                    },
                    'end_line':{
                        'type':'integer',
                        'description':'ending line number'
                    }
                },
                'required':['path'],
                'additionalProperties':False,
            },
        },
    },{
        'type':'function',
        'function':{
            'name':'search_code',
            'description':'search code across all files returns all matching details with line number and filename',
            'parameters':{
                'type':'object',
                'properties':{
                    'query':{
                        'type':'string',
                        'description':'code to find',
                    },
                    'max_results':{
                        'type':'integer',
                        'description':'number of results needed default is 30'
                    }
                },
                'required':['query'],
                'additionalProperties':False,
            }
        }
    },{
        'type':'function',
        'function':{
            'name':'apply_edit',
            'description':'to apply a code edit',
            'parameters':{
                'type':'object',
                'properties':{
                    'path':{
                        'type':'string',
                        'description':'path of the file'
                    },
                    'old_str':{
                        'type':'string',
                        'description':'old_str / code to replace'
                    },
                    'new_str':{
                        'type':'string',
                        'description':'new_str / code to replace to'
                    },
                },
                'required':['path','old_str','new_str'],
                'additionalProperties':False
            },
        }
    },{
        'type':'function',
        'function':{
            'name':'run_pytest',
            'description':'to run pytest and get buggy files',
            'parameters':{
                'type':'object',
                'properties':{
                    'target':{
                        'type':'string',
                        'description':'to run specifc pytest function ex- "test_bug.py::test"'
                    },
                },
                'required':[],
                'additionalProperties':False
            },
        }
    }
]
