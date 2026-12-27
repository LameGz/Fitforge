@echo off
cd /d "%~dp0.."
echo Starting Style Commander Studio - desktop, mobile and OpenAPI URLs follow...
uv run --with fastapi --with uvicorn --with python-multipart --with pillow --with numpy --with httpx python -u app/server.py
pause
