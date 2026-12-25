from json import JSONDecodeError
import json
from typing import Literal, Optional
import time
import os
import logging

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, InternalServerError
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

load_dotenv()
gemini = OpenAI(base_url='https://generativelanguage.googleapis.com/v1beta/openai/',api_key= os.getenv('GEMINI_API_KEY'))
# ollama = OpenAI(base_url='http://localhost:11434/v1',api_key='k')

TOOLS: list[dict]=[
    {
        'type':'function',
        'function':{
            'name':'read_file',
            'description':'to read a specific file',
            'parameters':{
                'type':'object',
                'properties':{

                },
                'required':[],
            },
        },
    },
]

class ModelError(Exception):
    pass

def message_gemini(
    prompts:dict,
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

def agent_start(prompt:dict):
    pt,ct=0,0
    result,usage = message_gemini(prompt)
    if result.tool_calls:
        pt+=usage.prompt_tokens
        ct+=usage.completion_tokens
        print(result.tool_calls)
        for i in result.tool_calls:
            try:
                json.loads(i.function.arguments)
            except JSONDecodeError:
                print('DecodeError!')
    else:
        print("Response:",result.content)

    print('Prompt token:',pt)
    print('Completion token:',ct)

if __name__=='__main__':
    agent_start([{'role':'user','content':'You are a bug fixing agent, use the tools provided to search and then apply fixes'}])
    # print(message_gemini([{'role':'user','content':'You are a bug fixing agent, use the tools provided to search and then apply fixes'}]))