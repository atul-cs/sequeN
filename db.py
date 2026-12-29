from typing import Any
from uuid import UUID
from enum import StrEnum
from os import environ

from dotenv import load_dotenv
import psycopg

load_dotenv()

class JobStatus(StrEnum):
    QUEUED = 'QUEUED'
    RUNNING = 'RUNNING'
    AWAITING_APPROVAL = 'AWAITING_APPROVAL'
    COMPLETED = 'COMPLETED'
    FAILED = 'FAILED'
    TIMED_OUT = 'TIMED_OUT'
    BUDGET_EXCEEDED = 'BUDGET_EXCEEDED'
    CANCELLED = 'CANCELLED'

ALLOWED_STATUS: dict[JobStatus,set[JobStatus]]={
    JobStatus.QUEUED:{
        JobStatus.RUNNING,
        JobStatus.CANCELLED
        },
    JobStatus.RUNNING:{
        JobStatus.AWAITING_APPROVAL,
        JobStatus.COMPLETED,
        JobStatus.FAILED,
        JobStatus.TIMED_OUT,
        JobStatus.BUDGET_EXCEEDED,
        JobStatus.CANCELLED
        },
    JobStatus.AWAITING_APPROVAL:{
        JobStatus.COMPLETED,
        JobStatus.FAILED,
        JobStatus.CANCELLED
        },
    JobStatus.COMPLETED: set(),
    JobStatus.FAILED: set(),
    JobStatus.TIMED_OUT: set(),
    JobStatus.BUDGET_EXCEEDED: set(),
    JobStatus.CANCELLED: set()
}

def createJob(conn: psycopg.Connection[Any], repo_path:str, issue_text:str, test_cmd:str) -> UUID:
    with conn.transaction(),conn.cursor() as cur:
        cur.execute('INSERT INTO jobs (repo_path,issue_text,test_cmd) VALUES (%s,%s,%s) RETURNING id',(repo_path,issue_text,test_cmd))
        print("New Job created!")
        return cur.fetchone()[0]

def transition_job(conn: psycopg.Connection[Any], job_id:str, new_status) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute('SELECT status FROM jobs WHERE id=%s',(job_id,))
        row = cur.fetchone()

        if row is None: 
            raise LookupError('No jobs found with the given id')
        status = row[0]
        
        if new_status in ALLOWED_STATUS.get(status,()):
            cur.execute('UPDATE jobs SET status = %s, updated_at = NOW() WHERE id=%s AND status=%s',(new_status,job_id,status))
            print(f'Status changed: {status} -> {new_status}')
        else:
            raise ValueError('Changing status is not possible')

        if cur.rowcount!=1: 
            raise RuntimeError('Problem! Please check')

if __name__ == '__main__':
    with psycopg.connect(environ['DATABASE_URL']) as conn:
        a = createJob(conn,'path','input','cmd')
        transition_job(conn,a,JobStatus.RUNNING)
        transition_job(conn,a,JobStatus.AWAITING_APPROVAL)
        transition_job(conn,a,JobStatus.COMPLETED)