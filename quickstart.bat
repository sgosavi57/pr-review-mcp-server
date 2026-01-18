@echo off
REM Quick start script for the MCP PR Manager demo (Windows)

echo 🔧 MCP PR Manager - Quick Start
echo ================================
echo.

REM Check if .env exists
if not exist ".env" (
    echo ⚠️  No .env file found. Copying .env.example to .env...
    copy .env.example .env
    echo.
    echo ✏️  Please edit .env and set your GITHUB_TOKEN before continuing.
    echo    Get your token at: https://github.com/settings/tokens
    echo.
    pause
)

REM Check if venv exists
if not exist ".venv" (
    echo 📦 Creating virtual environment...
    python -m venv .venv
)

REM Activate venv
echo 🔄 Activating virtual environment...
call .venv\Scripts\activate.bat

REM Install dependencies
echo 📥 Installing dependencies...
pip install -e .[dev]

echo.
echo ✅ Setup complete!
echo.
echo To start the MCP demo:
echo.
echo Terminal 1 - GitHub MCP Server:
echo   npx -y @modelcontextprotocol/server-github
echo.
echo Terminal 2 - Backend API:
echo   mcp-backend
echo.
echo Terminal 3 - Streamlit Frontend:
echo   mcp-frontend
echo.
echo Then open: http://localhost:8501
echo.
pause
