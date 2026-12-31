import psycopg
import asyncio
from os import getenv

from dotenv import load_dotenv
from arq.connections import RedisSettings
from dbos import DBOS, DBOSConfig, SetWorkflowID

from src.agents import agent_start
from db import get_job, JobStatus, transition_job, finish_job

load_dotenv()
DBOS(config = {
    'name':'sequen',
    'system_database_url':getenv('DATABASE_URL')
    })
DBOS.launch()

def _execute_job(job_id:str):
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        job = get_job(conn,job_id)
        if job is None or job.get('status')!=JobStatus.QUEUED:
            return
        else:
            transition_job(conn,job_id,JobStatus.RUNNING)
    try:
        with SetWorkflowID(str(job_id)):
            agent_start(job_id,job['issue_text'],job['repo_path'], job['test_cmd'],18)
    except Exception as e:
        finish_job(job_id,JobStatus.FAILED,error_reason=str(e))
    
async def run_bugfix_job(ctx, job_id:str):
    print(f"Job started! id: {job_id}")
    await asyncio.to_thread(_execute_job,job_id)
    print(f"Job finished! id: {job_id}")

class WorkerSettings():
    functions = [run_bugfix_job]
    max_jobs=2
    redis_settings=RedisSettings.from_dsn(getenv('REDIS_URL','redis://localhost:6379/0'))