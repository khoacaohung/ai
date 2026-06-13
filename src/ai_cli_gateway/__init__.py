"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

AI CLI Gateway package. Kept import-light on purpose: importing this package
must not pull in FastAPI, so pure-logic modules (cli_runner, session_store,
security, models) can be unit-tested without web dependencies.
"""
