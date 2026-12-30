import psycopg
import asyncio
from os import getenv

from dotenv import load_dotenv
from arq.connections import RedisSettings

from src.agents import agent_start
from db import get_job, JobStatus, transition_job, finish_job

load_dotenv()

def _execute_job(job_id:str):
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        job = get_job(conn,job_id)
        if job is None or job.get('status')!=JobStatus.QUEUED:
            return
        else:
            transition_job(conn,job_id,JobStatus.RUNNING)
        try:
            m, diff = agent_start(conn,job_id,job['issue_text'],job['repo_path'], job['test_cmd'], max_steps=5)
            tt = m.total_completion_tokens+m.total_prompt_tokens
            final_status = JobStatus.COMPLETED if m.passed else JobStatus.FAILED
            finish_job(conn, job_id, final_status, m.steps, tt, m.cost, diff)
        except Exception as e:
            finish_job(conn,job_id,JobStatus.FAILED,error_reason=str(e))

async def run_bugfix_job(ctx, job_id:str):
    print(f"Job started! id: {job_id}")
    await asyncio.to_thread(_execute_job,job_id)
    print(f"Job finished! id: {job_id}")

class WorkerSettings():
    functions = [run_bugfix_job]
    max_jobs=2
    redis_settings=RedisSettings.from_dsn(getenv('REDIS_URL','redis://localhost:6379/0'))