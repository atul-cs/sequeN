from sandbox import Sandbox

def read_file(sandbox: Sandbox, path:str, start_line:int=1, end_line:int=100):
    pass

if __name__=='__main__':
    path = 'testfiles'
    s = Sandbox(path)
    with s():
        read_file(s,path)
        pass