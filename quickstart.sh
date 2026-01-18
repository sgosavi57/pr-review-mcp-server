#!/bin/bash
# Quick start script for the MCP PR Manager demo

echo "🔧 MCP PR Manager - Quick Start"
echo "================================"
echo ""

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found. Copying .env.example to .env..."
    cp .env.example .env
    echo ""
    echo "✏️  Please edit .env and set your GITHUB_TOKEN before continuing."
    echo "   Get your token at: https://github.com/settings/tokens"
    echo ""
    read -p "Press Enter once you've set your token..."
fi

# Check if venv exists
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python -m venv .venv
fi

# Activate venv
echo "🔄 Activating virtual environment..."
source .venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -e .[dev]

echo ""
echo "✅ Setup complete!"
echo ""
echo "To start the MCP demo:"
echo ""
echo "Terminal 1 - GitHub MCP Server:"
echo "  npx -y @modelcontextprotocol/server-github"
echo ""
echo "Terminal 2 - Backend API:"
echo "  mcp-backend"
echo ""
echo "Terminal 3 - Streamlit Frontend:"
echo "  mcp-frontend"
echo ""
echo "Then open: http://localhost:8501"
echo ""
