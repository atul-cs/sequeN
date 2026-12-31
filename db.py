from dbos import DBOS
from typing import Any
from uuid import UUID
from enum import StrEnum
from os import getenv

from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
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

def create_job(conn: psycopg.Connection[Any], repo_path:str, issue_text:str, test_cmd:str) -> UUID:
    with conn.transaction(),conn.cursor() as cur:
        cur.execute(
            'INSERT INTO jobs (repo_path,issue_text,test_cmd) VALUES (%s,%s,%s) RETURNING id',
            (repo_path,issue_text,test_cmd)
            )
        print("New Job created!")
        return cur.fetchone()[0]

def transition_job(conn: psycopg.Connection[Any], job_id:UUID | str, new_status) -> None:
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
            raise RuntimeError(f'{cur.rowcount} rows affected!')

def get_job(conn: psycopg.Connection[Any],job_id:str ) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SELECT * FROM jobs WHERE id=%s',(job_id,))
        return cur.fetchone()

@DBOS.step()
def finish_job(
    job_id:str,
    status:str,
    step_count:int = 0,
    tokens_used:int = 0,
    cost_usd:int = 0,
    final_diff = None,
    error_reason = None
    ) -> None:
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute('SELECT status FROM jobs WHERE id=%s',(job_id,))
            row = cur.fetchone()
            if row is None: 
                raise LookupError('No jobs found with the given id')
            cur_status = row[0]
            if cur_status==JobStatus.RUNNING and status in ALLOWED_STATUS.get(cur_status,()):
                cur.execute(
                    'UPDATE jobs SET status=%s, step_count=%s, tokens_used=%s, cost_usd=%s, final_diff=%s, error_reason=%s, updated_at = NOW() WHERE id=%s AND status=%s',
                    (status, step_count,tokens_used,cost_usd,final_diff, error_reason, job_id, cur_status)
                    )
            else:
                raise ValueError('Changing status is not possible')
            if cur.rowcount!=1: 
                raise RuntimeError(f'{cur.rowcount} rows affected!')
            else:
                return True

def save_step(
    conn: psycopg.Connection[Any],
    job_id:UUID | str,
    step_num:int,
    tool_name:str,
    tool_input:dict,
    tool_output:dict,
    status:str,
    tokens:int = 0,
    ) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            'INSERT INTO job_steps (job_id, step_num, tool_name, tool_input, tool_output, tokens, status) \
                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (job_id, step_num) DO NOTHING',
            (job_id,step_num, tool_name, Jsonb(tool_input), Jsonb(tool_output), tokens, status)
        )

def get_step(conn: psycopg.Connection[Any], job_id:UUID | str) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SELECT * FROM job_steps WHERE job_id=%s ORDER BY step_num ASC',(job_id,))
        return cur.fetchall()

if __name__ == '__main__':
    with psycopg.connect(getenv('DATABASE_URL')) as conn:
        a = create_job(conn,'path','input','cmd')
        save_step(conn,a,1,'read_file',{},{},JobStatus.COMPLETED)
        save_step(conn,a,1,'writing_diff',{},{},JobStatus.COMPLETED)
        save_step(conn,a,2,'writing_diff',{},{},JobStatus.FAILED)
        print(get_step(conn,a))
