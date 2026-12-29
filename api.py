from uuid import UUID
from os import getenv
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from arq.connections import RedisSettings
from starlette.concurrency import run_in_threadpool
from arq import create_pool
from dotenv import load_dotenv
from fastapi_swagger_dark import install

from db import create_job, get_job, transition_job, JobStatus

load_dotenv()
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = await create_pool(
        RedisSettings.from_dsn(getenv('REDIS_URL','redis://localhost:6379/0'))
        )
    yield 
    await app.state.redis.aclose()

app = FastAPI(docs_url=None,lifespan=lifespan)
install(app)

class JobCreate(BaseModel):
    repo_path:str
    issue_text:str
    test_cmd:str = 'pytest'

def insert_job_helper(data: JobCreate) :
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        return create_job(conn,**data.model_dump())

@app.post('/jobs',status_code=202)
async def job_start(data: JobCreate) -> dict:
    job_id = await run_in_threadpool(insert_job_helper, data)
    await app.state.redis.enqueue_job('run_bugfix_job',str(job_id))
    return {'job_id':job_id, 'status':JobStatus.QUEUED}

@app.get('/jobs/{job_id}')
def job_info(job_id:UUID):
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        response = get_job(conn,job_id)
    if response is None:
        raise HTTPException(404)
    return response

@app.post('/jobs/{job_id}/cancel')
def job_cancel(job_id:UUID):
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        try:
            transition_job(conn,job_id,JobStatus.CANCELLED)
        except LookupError:
            raise HTTPException(404)
        except ValueError:
            raise HTTPException(409)
    return {'job_id':job_id, 'status':JobStatus.CANCELLED}