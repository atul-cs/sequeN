from pathlib import Path
from uuid import uuid4
import subprocess
import logging

logger = logging.getLogger(__name__)
class Sandbox:
    def __init__(self, path:str, job_id:str | None = None):
        self.path=(Path.cwd() / path).as_posix()
        self.name=f'sequeN-{uuid4().hex[:8]}'
        self.job_id=job_id

    def buildImage(self):
        subprocess.run(['docker', 'build', '-t', 'testrepo-image', '.'],capture_output=True,timeout=30,check=True)
        logger.info('Docker image built!')
    
    def exec(self,cmd:list[str],timeout:int=15):
        try:
            r =  subprocess.run(['docker','exec',self.name,*cmd],capture_output=True,text=True,timeout=timeout)
            self.result={
                'returncode':r.returncode,
                'stdout':r.stdout,
                'stderr':r.stderr,
                'timed_out':False
                }
            logger.info('Command executed!')

        except subprocess.TimeoutExpired as e:
            logger.warning(e.stderr.decode() if isinstance(e.stderr,bytes) else (e.stderr or ""))
            self.result={
                'returncode':-1,
                'stdout':e.stdout.decode() if isinstance(e.stdout,bytes) else (e.stdout or ""),
                'stderr':e.stderr.decode() if isinstance(e.stderr,bytes) else (e.stderr or ""),
                'timed_out':True
                }
        return self.result
        
    def __enter__(self):
        if self.job_id:
            cmd = ['docker', 'run', '-d', '--name',self.name, '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m', '--cap-drop=ALL', '--security-opt', 'no-new-privileges', '--pids-limit', '128', '--memory', '256m', '--cpus', '1', '-v', f'{self.path}:/workspace','--label','app=bugfix-agent','--label',f'job_id={self.job_id}', '-w', '/workspace', 'testrepo-image', 'sleep','300']
        else:
            cmd = ['docker', 'run', '-d', '--name',self.name, '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m', '--cap-drop=ALL', '--security-opt', 'no-new-privileges', '--pids-limit', '128', '--memory', '256m', '--cpus', '1', '-v', f'{self.path}:/workspace','--label','app=bugfix-agent', '-w', '/workspace', 'testrepo-image', 'sleep','300']
        subprocess.run(
            cmd,
            capture_output=True,
            timeout=20,
            check=True,
            )
        logger.info('Docker container is running.')
        return self

    def __exit__(self,*arg):
        logger.info('Deleting the container...')
        subprocess.run(['docker', 'rm', '-f', self.name], capture_output=True, text=True, timeout=30)

def clean_leftover_containers():
    output = subprocess.run(
        ['docker','ps','-aq','--filter','label=app=bugfix-agent'],
        timeout=30,
        capture_output=True,
        text=True,
    )
    ids = [id.strip() for id in output.stdout.splitlines() if id.strip()]
    if ids:
        subprocess.run(
            ['docker','rm','-f',*ids],
            timeout=30,
            check=True,
        )

def kill_leftover_containers(job_id: str):
    output = subprocess.run(
        ['docker','ps','-aq','--filter','label=app=bugfix-agent','--filter',f'label=job_id={job_id}'],
        timeout=30,
        capture_output=True,
        text=True,
    )
    ids = [id.strip() for id in output.stdout.splitlines() if id.strip()]
    if ids:
        subprocess.run(
            ['docker','rm','-f',*ids],
            timeout=30,
            check=True,
        )

if __name__ == "__main__":
    new_sandbox = Sandbox('testfiles')
    another_sandbox = Sandbox('testfiles')
    new_sandbox.buildImage()
    with new_sandbox as s:
        s.exec(['python', '-B', '-m', 'pytest', '-o', 'cache_dir=/tmp/pytest_cache', '-v'])
    print(s.result.get('stdout'))