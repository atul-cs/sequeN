from json import JSONDecodeError
import json
import time
import os
import logging

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, InternalServerError

from sandbox import Sandbox
from tools import dispatch_tool
from scripts import TOOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(f"/log/{__name__}.log",mode='w', encoding="utf-8"),
        logging.StreamHandler()
    ],
    force=True
)
for i in ['httpcore','httpx','httpx2','openai']: logging.getLogger(i).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

load_dotenv()
gemini = OpenAI(base_url='https://generativelanguage.googleapis.com/v1beta/openai/',api_key= os.getenv('GEMINI_API_KEY'))
# ollama = OpenAI(base_url='http://localhost:11434/v1',api_key='k')
class ModelError(Exception):
    pass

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

def agent_start(prompts:list[dict]):
    pt,ct,step=0,0,0
    passed=False
    with Sandbox('testfiles') as s:
        try:
            initial_result = dispatch_tool(s,'run_pytest')
            prompts.append({'role':'user','content':f'here are the pytest results:\n{json.dumps(initial_result)}'})
            result,usage = message_gemini(prompts)
            while result.tool_calls:
                pt+=usage.prompt_tokens
                ct+=usage.completion_tokens
                step+=1
                prompts.append(result.model_dump(exclude_none=True))
                for tc in result.tool_calls:
                    try:
                        data = dispatch_tool(s,tc.function.name,json.loads(tc.function.arguments))
                        if tc.function.name=='apply_edit' and data.get('ok'):
                            if dispatch_tool(s,'run_pytest').get('ok')==True:
                                passed=True
                        prompts.append({'role':'tool','tool_call_id':tc.id,'content':json.dumps(data)})
                    except JSONDecodeError:
                        print('DecodeError!')
                        raise ModelError("Json decoding Failed!")
                if step>=12 or passed: break
                result,usage = message_gemini(prompts)
        finally:
            pass
            # diff = s.exec(['git','diff'])
            # Writing json and diff into disk.



    print(f'Bug fixed! in {step} steps.' if passed else 'Failed to fix the bugs in 12 steps!')
    print(f'Cost: ${((pt/1_000_000)*0.30)+((ct/1_000_000)*2.50):4f}')

if __name__=='__main__':
    agent_start([{'role':'user','content':'You are a bug fixing agent, fix the bugs given by pytest. never edit test files, make minimal edits, and re-run run_pytest to verify'}])
    # agent_start([{'role':'user','content':'Hi there!'}])