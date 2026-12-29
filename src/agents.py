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

from src.sandbox import Sandbox
from src.tools import dispatch_tool
from src.scripts import TOOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    # handlers=[
        # logging.FileHandler(f"/log/{__name__}.log",mode='w', encoding="utf-8"),
    #     logging.StreamHandler()
    # ],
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
            logger.info(f'---------------RateLimitError Waiting {retry_time} secs.---------------')
            time.sleep(retry_time)
        except InternalServerError:
            logger.info(f'---------------InternalServerError (503) 3 secs.---------------')
            time.sleep(3)
        except UnboundLocalError:
            logger.info('---------------No response from google.apis---------------')
            raise ModelError('No response from google.apis')
    raise ModelError('No response from google.apis')

def agent_start(
    prompt:list[dict] | None,
    repo_path:str = 'testfiles',
    model:str = 'gemini-3.5-flash-lite',
    max_steps:int=12
    ) -> tuple[metadata,str]:

    prompts = [
        {'role':'system','content':'You are a bug fixing agent. Never edit test files, make minimal edits, and re-run run_pytest to verify.'},
        ]
    if prompt:
        prompt.append({'role':'user','content':prompt})

    m = metadata(model=model)

    with Sandbox(repo_path) as s:
        try:
            initial_result = dispatch_tool(s,'run_pytest')
            if initial_result.get('ok'):
                m.passed=True
            prompts.append({'role':'user','content':f'here are the pytest results:\n{json.dumps(initial_result)}'})
            while not initial_result.get('ok'):
                result,usage = message_gemini(prompts,model)
                m.total_prompt_tokens+=usage.prompt_tokens
                m.total_completion_tokens+=usage.completion_tokens
                m.steps+=1
                prompts.append(result.model_dump(exclude_none=True))
                if not result.tool_calls: break
                for tc in result.tool_calls:
                    try:
                        arg = json.loads(tc.function.arguments)
                        data = dispatch_tool(s,tc.function.name,arg)
                        if tc.function.name=='apply_edit' and data.get('ok') and dispatch_tool(s,'run_pytest').get('ok')==True:
                            m.passed=True
                        prompts.append({'role':'tool','tool_call_id':tc.id,'content':json.dumps(data)})
                        m.traces.append(trace(
                            step=m.steps,
                            tool=tc.function.name,
                            args=arg,**data,
                            prompt_tokens=usage.prompt_tokens,
                            completion_tokens=usage.completion_tokens
                            ))
                    except JSONDecodeError:
                        print('JSONDecodeError!')
                        prompts.append({'role':'tool','tool_call_id':tc.id,'content':'JSONDecodeError'})
                if m.steps>=max_steps or m.passed: break
        finally:
            m.cost= ((m.total_prompt_tokens/1_000_000)*0.30)+((m.total_completion_tokens/1_000_000)*2.50)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            Path('run').mkdir(exist_ok=True)
            diff = s.exec(['git','-c','safe.directory=/workspace','diff','--ignore-space-at-eol']).get('stdout','')
            with open(f'run/{ts}.json','w',encoding='utf-8') as f:
                json.dump(m.model_dump(mode='json'),f,indent=2)
            with open(f'run/{ts}.diff','w',encoding='utf-8') as f:
                f.write(diff)

    print(f'Bug fixed! in {m.steps} steps.' if m.passed or initial_result.get('ok') else f'Failed to fix the bugs in {m.steps} steps!')
    print(f'Cost: ${m.cost:.6f}')
    return m, diff

if __name__=='__main__':
    # agent_start()
    pass