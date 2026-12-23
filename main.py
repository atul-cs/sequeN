from sandbox import Sandbox

if __name__ == "__main__":
    new_sandbox = Sandbox('testfiles')
    with new_sandbox as s:
        timeout_res = s.exec(['python', '-c', 'import time; time.sleep(30)'],2)
    print(timeout_res)