#!/bin/bash
while ! grep -q ALLDONE /tmp/claude-501/stepA.log; do sleep 30; done
cd /Users/mac/Documents/ITHackathon
.venv/bin/python .claude/worktrees/v3-d3/experiments/v3_d3/stepB_drive.py "set_000583:1 set_000287:1 set_000408:1 set_000021:1 set_000084:1 set_000196:1 set_000801:1 set_000295:1 set_000583:2 set_000287:2 set_000408:2 set_000021:2 set_000084:2 set_000196:2 set_000801:2 set_000295:2"
echo BALLDONE
