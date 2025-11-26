#!/bin/bash
cd /opt/oshima-ai
source .venv311/bin/activate
export PYTHONUTF8=1
exec python api_server.py
