from pathlib import Path
from uuid import uuid4
import subprocess
import logging

logging.basicConfig(
    # format = "%(asctime)s %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
    format = "%(levelname)s | %(name)s:%(lineno)d | %(message)s",
    level=logging.INFO,
)

class Sandbox:
    def __init__(self,path:str):
        self.path=(Path.cwd() / path).as_posix()
        self.name=f'sequeN-{uuid4().hex[:8]}'

    def buildImage(self):
        subprocess.run(['docker', 'build', '-t', 'testrepo-image', '.'],capture_output=True,timeout=30,check=True)
        logging.info('Docker image built.')
    
    def exec(self,cmd:list[str],timeout:int=15):
        try:
            r =  subprocess.run(['docker','exec',self.name,*cmd],capture_output=True,text=True,timeout=timeout)
            self.result={
                'returncode':r.returncode,
                'stdout':r.stdout,
                'stderr':r.stderr,
                'timed_out':False
                }
            logging.info('Command executed sucessfully!')

        except subprocess.TimeoutExpired as e:
            logging.warning(e.stderr.decode() if isinstance(e.stderr,bytes) else (e.stderr or ""))
            self.result={
                'returncode':-1,
                'stdout':e.stdout.decode() if isinstance(e.stdout,bytes) else (e.stdout or ""),
                'stderr':e.stderr.decode() if isinstance(e.stderr,bytes) else (e.stderr or ""),
                'timed_out':True
                }
        
        return self.result
        
    def __enter__(self):
        subprocess.run(
            ['docker', 'run', '-d', '--name',self.name, '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m', '--cap-drop=ALL', '--security-opt', 'no-new-privileges', '--pids-limit', '128', '--memory', '256m', '--cpus', '1', '-v', f'{self.path}:/workspace', '-w', '/workspace', 'testrepo-image', 'sleep','300'],
            capture_output=True,
            timeout=20,
            check=True,
            )
        logging.info('Docker container is running.')
        return self

    def __exit__(self,*arg):
        logging.info('Clearing up the containers...')
        subprocess.run(['docker', 'rm', '-f', self.name], capture_output=True, text=True, timeout=30, check=True)

if __name__ == "__main__":
    new_sandbox = Sandbox('testfiles')
    another_sandbox = Sandbox('testfiles')
    new_sandbox.buildImage()
    with new_sandbox as s:
        s.exec(['python', '-B', '-m', 'pytest', '-o', 'cache_dir=/tmp/pytest_cache', '-v'])
    print(s.result.get('stdout'))
    # print(s.result.get('stderr')) # Nothing Since check=False Command executed successfully but pytest's test failed.