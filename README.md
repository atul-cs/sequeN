# Debug - PR assistant
#### Sandboxed Autonomous Software Engineering Agent — Reliable Execution Infrastructure for LLM-Based Code Repair. (Started - 23rd Dec-26)
# Progress
## Week 1 - (Completed - 27th Dec-26)
### Day 1 
Completed. Implemented Sandbox.py, docker and pytest.
### Day 2
Implemented sandbox.py exec()
Implemented tools.py read_file()
Implemented tools.py search_code()
### Day 3
Implemented tools.py apply_edit
Implemented tools.py ast rollback
Completed end-to-end testing on rollback.
### Day 4
Completed run_pytest, dispatch_tool tools
Implemented tools and tool calling
Tested and fixed mini repo using our tool, average cost: Rs ~0.5-1rs / ~$0.06
### Day 5 
Saving Runs and Json info.
Tested with harder bugs.

## Week 2
### Day 6
Postgres setup and redis.
Implemented db.py with checks and create table at start.
### Day 7
Implemented ARQ - Redis
Added api.py and workers.py
Implemented Fastapi
Jobs implemented and working.
### Day 8 
(Extra - Now, You can ask to fix one function or one file by providing the path)
Cleaning code, distributing functions, many new funs, changes etc
Ongoing... Setting up DBOS, saving steps, etc
Deleted manual step saving, and models ---(shifted to DBOS)--> Auto Saving on crash with DBOS
Spent an hour fixing the bugs, was too simple just a tab.(In other words: A connection was open, which was preventing from commiting the changes and new connection got conflict, since the error was not clear, it took me sometime. Everything else pretty well.)
Finished Day 8 with final kill tests. Fixed all 7 bugs in 21 (two calls) steps ~60k tokens. ~2rs.
### Day 9
Further implemented Gemini retry backoff
Clearing the containers at start and end or job
Setted up cancellation, stopping gemini calls immediatly
#### Day 10
Thorough testing...