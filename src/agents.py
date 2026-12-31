from os import getenv
from dbos import DBOS
from uuid import UUID
from db import save_step, JobStatus, finish_job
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

@DBOS.step()
def message_gemini(
    prompts:list[dict],
    model: str='gemini-3.5-flash-lite',
    reasoning_effort: str = 'minimal',
    retry_limit: int = 3,
    retry_time: int = 30,
    ) -> dict:
    for _ in range(retry_limit):
        try:
            response = gemini.chat.completions.create(
                model=model,
                messages=prompts,
                reasoning_effort=reasoning_effort,
                tools=TOOLS,
                )
            return {
                'response': response.choices[0].message.model_dump(exclude_none=True),
                'prompt_tokens':response.usage.prompt_tokens,
                'completion_tokens':response.usage.completion_tokens,
                }
        except RateLimitError:
            logger.info(f'---------------RateLimitError Waiting {retry_time}s---------------')
            time.sleep(retry_time)
        except InternalServerError:
            logger.info(f'---------------InternalServerError retrying in 3s---------------')
            time.sleep(3)
        except UnboundLocalError:
            logger.info('---------------No response---------------')
            raise ModelError('Recived nothing from endpoint')
    raise ModelError('No response from google.apis')

@DBOS.step()
def write_diff(repo_path: str) -> str:
    with Sandbox(repo_path) as sb:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        Path('run').mkdir(exist_ok=True)
        diff = sb.exec(['git','-c','safe.directory=/workspace','diff','--ignore-space-at-eol']).get('stdout','')
        with open(f'run/{ts}.diff','w', encoding='utf-8') as f: 
            f.write(diff)
        return diff

@DBOS.step()
def tools_call(
    prompts: list[dict],
    tool_calls:dict,
    step_num:int,
    prompt_tokens:int,
    completion_tokens: int,
    job_id:str,
    repo_path:str,
    test_cmd:str,
    ) -> tuple[list[dict],bool]:
    passed = False
    arg={}
    data={}
    status=JobStatus.FAILED
    with Sandbox(repo_path) as s, psycopg.connect(getenv('DATABASE_URL')) as conn:
        for tc in tool_calls:
            try:
                arg = json.loads(tc.get('function',{}).get('arguments',{}))
                data = dispatch_tool(s,tc.get('function').get('name',''),arg)
                status = JobStatus.COMPLETED if data.get('ok') else JobStatus.FAILED
                if (
                    tc.get('function').get('name','')=='apply_edit'
                    and data.get('ok')
                    and run_pytest(s, test_cmd)['ok']
                    ):
                    passed = True
                    break
                prompts.append({'role':'tool','tool_call_id':tc['id'],'content':json.dumps(data)})
            except JSONDecodeError:
                print('JSONDecodeError!')
                prompts.append({'role':'tool','tool_call_id':tc['id'],'content':'JSONDecodeError'})
            finally:
                if job_id:
                    save_step(conn, job_id, step_num, tc.get('function',{}).get('name',''), arg, data, status,prompt_tokens+completion_tokens)
        return prompts, passed

@DBOS.step()
def check_pytest(prompts: list[dict], test_cmd:str | None,repo_path:str) -> tuple[list[dict],bool]:
    with Sandbox(repo_path) as s:
        data = run_pytest(s,test_cmd)
        prompts.append({'role':'user','content':f'Pytest results:\n{data}'})
        return prompts, data['ok']

@DBOS.step()
def setup_prompt(prompt: str) -> list[dict]:
    prompts = [{'role':'system','content':'You are a bug fixing agent. Never edit test files, make minimal edits, don\'t add any comments, and re-run run_pytest to verify.'}]
    if prompt: prompts.append({'role':'user','content':prompt})
    return prompts

@DBOS.workflow()
def agent_start(
    job_id: UUID | None = None,
    prompt:str | None= None,
    repo_path:str = 'testfiles',
    test_cmd:str | None = None,
    max_steps:int=12,
    model:str = 'gemini-3.5-flash-lite',
    ) -> tuple[str,dict]:
    if test_cmd=='pytest' or test_cmd == "":
        test_cmd=None
    prompts = setup_prompt(prompt) # Step 1
    prompts, passed = check_pytest(prompts, test_cmd, repo_path) # Step 2
    steps,total_prompt_tokens,total_completion_tokens=0,0,0
    while not passed and steps<max_steps:
        steps+=1
        result = message_gemini(prompts,model) # Step 3
        response = result['response']
        prompts.append(response)
        total_prompt_tokens+=result['prompt_tokens']
        total_completion_tokens+=result['completion_tokens']
        if not response.get('tool_calls'): break
        prompts, passed = tools_call(prompts,response.get('tool_calls',{}),steps, # Step 5
        result['prompt_tokens'],result['completion_tokens'],job_id,repo_path,test_cmd,)
    if passed:
        print(f'Bug fixed! in {steps} steps.')
    else:
        print(f'Failed to fix the bugs in {steps} steps!')
    cost = (total_prompt_tokens/1_000_000)*0.30 + (total_completion_tokens/1_000_000)*2.5
    diff = write_diff(repo_path) # Step 5
    status = JobStatus.COMPLETED if passed else JobStatus.FAILED
    finish_job(job_id, status, steps, total_completion_tokens+total_prompt_tokens, cost, diff) # Final Step 6