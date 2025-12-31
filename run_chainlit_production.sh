#!/bin/bash
cd "/home/itcaohung/AI NEW"
source .venv311/bin/activate
export PYTHONUTF8=1
exec chainlit run app.py --host 0.0.0.0 --port 9003
