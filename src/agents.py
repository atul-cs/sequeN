from uuid import UUID
from db import save_step, JobStatus
from typing import Any
from pathlib import Path
from datetime import datetime
from json import JSONDecodeError
import json
import time
import os
import logging

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, InternalServerError
from pydantic import BaseModel
import psycopg


from src.sandbox import Sandbox
from src.tools import dispatch_tool, run_pytest
from src.scripts import TOOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    force=True
)
for i in ['httpcore','httpx','httpx2','openai']: logging.getLogger(i).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

load_dotenv()
gemini = OpenAI(base_url='https://generativelanguage.googleapis.com/v1beta/openai/',api_key= os.getenv('GEMINI_API_KEY'))
# ollama = OpenAI(base_url='http://localhost:11434/v1',api_key='k')
class ModelError(Exception):
    pass
class trace(BaseModel):
    step:int = 0
    tool:str = ''
    args:dict = {}
    ok:bool = False
    content:str  = ''
    error:str  = ''
    prompt_tokens:int = 0
    completion_tokens:int  = 0

class metadata(BaseModel):
    model:str
    passed:bool = False
    steps:int = 0
    total_prompt_tokens:int = 0
    total_completion_tokens:int = 0
    cost:float = 0
    traces:list[trace] = []

def message_gemini(
    prompts:list[dict],
    model: str='gemini-3.5-flash-lite',
    reasoning_effort: str = 'minimal',
    retry_limit: int = 3,
    retry_time: int = 30,
    ):
    for _ in range(retry_limit):
        try:
            response = gemini.chat.completions.create(
                model=model,
                messages=prompts,
                reasoning_effort=reasoning_effort,
                tools=TOOLS,
                )
            return (response.choices[0].message,response.usage)
        except RateLimitError:
            logger.info(f'---------------RateLimitError Waiting {retry_time}s---------------')
            time.sleep(retry_time)
        except InternalServerError:
            logger.info(f'---------------InternalServerError Retrying in 3s---------------')
            time.sleep(3)
        except UnboundLocalError:
            logger.info('---------------No response---------------')
            raise ModelError('Recived nothing from endpoint')
    raise ModelError('No response from google.apis')

def write_trace(md: metadata, sb: Sandbox) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    md.cost= ((md.total_prompt_tokens/1_000_000)*0.30)+((md.total_completion_tokens/1_000_000)*2.50)

    Path('run').mkdir(exist_ok=True)
    diff = sb.exec(['git','-c','safe.directory=/workspace','diff','--ignore-space-at-eol']).get('stdout','')

    with open(f'run/{ts}.json','w', encoding='utf-8') as f: 
        json.dump(md.model_dump(mode='json'), fp=f, indent= 2)
    with open(f'run/{ts}.diff','w', encoding='utf-8') as f: 
        f.write(diff)
    return diff

def call_tool(tc, s:Sandbox, step_num:int, usage, conn, job_id):
    try:
        arg = json.loads(tc.function.arguments)
        data = dispatch_tool(s,tc.function.name,arg)
        tr = trace(
            step=step_num,
            tool=tc.function.name,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            args=arg,
            **data,
            )
        status = JobStatus.COMPLETED if data.get('ok') else JobStatus.FAILED
        return {'role':'tool','tool_call_id':tc.id,'content':json.dumps(data)}, tr
    except JSONDecodeError:
        print('JSONDecodeError!')
        return {'role':'tool','tool_call_id':tc.id,'content':'JSONDecodeError'}, tr
    finally:
        if conn and job_id:
            save_step(conn, job_id, step_num, tc.function.name, arg, data, status, usage.prompt_tokens+usage.completion_tokens)

def check_pytest(tc,data,s,test_cmd) -> bool:
    if (
        tc.function.name=='apply_edit'
        and data
        and run_pytest(s, test_cmd if test_cmd else None).get('ok')
        ):
        return True
    else:
        return False

def agent_start(
    conn: psycopg.Connection[Any] | None = None,
    job_id: UUID | None = None,
    prompt:str | None= None,
    repo_path:str = 'testfiles',
    test_cmd:str | None = None,
    model:str = 'gemini-3.5-flash-lite',
    max_steps:int=12
    ) -> tuple[metadata,str]:
    md = metadata(model=model)
    prompts = [{'role':'system','content':'You are a bug fixing agent. Never edit test files, make minimal edits, don\'t add any comments, and re-run run_pytest to verify.'}]
    if test_cmd == 'pytest': test_cmd = None
    if prompt: prompts.append({'role':'user','content':prompt})
    with Sandbox(repo_path) as s:
        try:
            initial_result = run_pytest(s, test_cmd if test_cmd else None)
            if initial_result.get('ok'):
                md.passed=True
            prompts.append({'role':'user','content':f'here are the pytest results:\n{json.dumps(initial_result)}'})
            while not md.passed or md.steps<=max_steps:
                result,usage = message_gemini(prompts,model)
                md.total_prompt_tokens+=usage.prompt_tokens
                md.total_completion_tokens+=usage.completion_tokens
                prompts.append(result.model_dump(exclude_none=True))
                if not result.tool_calls: break
                for tc in result.tool_calls:
                    md.steps+=1
                    response, tr = call_tool(tc, s, md.steps, usage, conn, job_id)
                    md.traces.append(tr)
                    prompts.append(response)
                    if (
                        tc.function.name=='apply_edit'
                        and trace.ok
                        and run_pytest(s, test_cmd if test_cmd else None).get('ok')
                        ):
                        md.passed = True
                        break
        finally:
            diff = write_trace(md,s)

    if md.passed:
        print(f'Bug fixed! in {md.steps} steps.')
    else:
        print(f'Failed to fix the bugs in {md.steps} steps!')
    return md, diff