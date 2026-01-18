# Automated PR Management via MCP

Full-stack Python demo showcasing **Automated Pull Request Management** using the **Model Context Protocol (MCP)**.

## Architecture

- **Backend**: FastAPI service (MCP client) connecting to GitHub MCP server
- **Frontend**: Streamlit web UI for PR review workflows  
- **MCP Server**: Official GitHub MCP server (provides PR tools)
- **LLM Integration**: OpenAI GPT-4 or Anthropic Claude for intelligent code review
- **Expert Agents**: 4 specialized AI reviewers (Security, Performance, Docs, WebDesign)

```
┌──────────────┐      ┌──────────────┐      ┌─────────────────┐
│   Streamlit  │─────▶│   FastAPI    │─────▶│  GitHub MCP     │
│   Frontend   │      │   Backend    │      │  Server         │
│              │      │              │      │                 │
│ Expert Agent │      │ LLM Integration      │                 │
│ Controls     │      │ OpenAI/Anthropic│      │                 │
└──────────────┘      └──────────────┘      └─────────────────┘
                                                      │
                                                      ▼
                                              ┌─────────────────┐
                                              │  GitHub API     │
                                              └─────────────────┘
```

## Quickstart

### 1. Install dependencies

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac
pip install -e .[dev]
```

### 2. Configure API Keys

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
# Edit .env and add:
# 1. GITHUB_TOKEN - for GitHub API access
# 2. LLM_PROVIDER - "openai" or "anthropic"
# 3. OPENAI_API_KEY or ANTHROPIC_API_KEY - for LLM-powered reviews
```

**Example .env:**
```env
GITHUB_TOKEN=ghp_your_github_token_here
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-openai-key-here
OPENAI_MODEL=gpt-4o
```

**Or with Anthropic:**
```env
GITHUB_TOKEN=ghp_your_github_token_here
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key-here
ANTHROPIC_MODEL=claude-3-5-sonnet-20241022
```

### 3. Run backend + frontend

**Terminal 1 - Backend:**
```bash
mcp-backend
# or: uvicorn mcp_pr_manager.backend.main:app --reload
```

**Terminal 2 - Frontend:**
```bash
mcp-frontend
# or: streamlit run src/mcp_pr_manager/frontend/app.py
```

**Access UI:** Open browser to http://localhost:8501

### Alternative: Docker Compose

```bash
# Build and start all services
docker-compose up --build

# Access:
# - Frontend: http://localhost:8501
# - Backend API: http://localhost:8000/docs
```

## How Code Review Works

The system uses **real LLMs** (OpenAI GPT-4 or Anthropic Claude) to perform intelligent code review:

```
1. Developer submits PR
2. Reviewer initiates review via UI with optional expert agents
3. Backend fetches PR files and diffs
4. Context Pruner reduces code to relevant sections (40-60% token reduction)
5. LLM analyzes code with language-specific instructions
6. Optional: Specialized agents (Security, Performance, Docs, WebDesign) run parallel checks
7. LLM returns severity-tagged issues with suggested fixes
8. System auto-merges (if clean) or blocks (if critical/high issues)
9. Suggested fixes displayed in collapsible GitHub review sections
```

### Key Features

- **🔍 Smart Context Pruning**: AST-based code extraction reduces LLM costs by 40-60%
  - Python: Full AST parsing with function/class extraction
  - JavaScript/TypeScript: Regex-based import/function/class detection
  - Go: Package structure and function extraction
  - Fallback: Comment stripping for other languages

- **🕵️ Expert Agent System**: 4 specialized AI reviewers for targeted analysis
  - **🛡️ Security Expert**: Detects XSS, SQL injection, auth bypass, OWASP Top 10
  - **⚡ Performance Expert**: Identifies O(n²) algorithms, memory leaks, inefficiencies
  - **📚 Documentation Expert**: Ensures proper docstrings, API docs, README quality
  - **🎨 Web Design Expert**: Reviews UI/UX, accessibility, responsive design, visual hierarchy

- **💡 Suggested Code Fixes**: AI generates actionable code improvements
  - Collapsible fix sections in GitHub PR reviews
  - Copy-paste ready code suggestions
  - Language-specific best practice recommendations

- **📋 12 Language Templates**: Enhanced with GitHub awesome-copilot patterns
  - **Modern Languages**: Python 3.12+, JavaScript ES2024, TypeScript 5.0+
  - **Frontend Frameworks**: Angular 18+ (Signals), React 18+ (Concurrent)
  - **Backend Languages**: Go 1.21+, Java 21+, C# 12+
  - **Expert Domains**: Security, Performance, Documentation, Web Design

- **✏️ Draft Mode**: Review and edit AI suggestions before posting to GitHub

- **📊 Enhanced Analytics**: Track review metrics, expert agent usage, fix adoption
  - Time savings calculations
  - Expert agent effectiveness metrics
  - Language-specific issue patterns
  - Suggested fixes success rates

### Language-Specific Local Checks

The system automatically detects the repository's primary language and runs appropriate local checks:

| Language/Framework | Linting | Testing | Build Check |
|-------------------|---------|---------|-------------|
| **Python** | `ruff check .` | `pytest` | - |
| **JavaScript** | `eslint .` | `npm test` | `npm run build` |
| **TypeScript** | `eslint . --ext .ts` | `npm test` | `tsc --noEmit` |
| **Angular** | `ng lint` | `ng test --watch=false` | `ng build` |
| **React** | `eslint src/` | `npm test -- --watchAll=false` | `npm run build` |
| **Go** | `go vet ./...` | `go test ./...` | `go build ./...` |
| **Java** | `./mvnw checkstyle:check` | `./mvnw test` | `./mvnw compile` |
| **C#** | `dotnet format --verify-no-changes` | `dotnet test` | `dotnet build` |

**Notes:**
- Local checks are **optional** and can be disabled per review
- Failed local checks automatically **block auto-merge**
- Expert domains (Security, Performance, Docs, WebDesign) don't run language-specific tools
- If language-specific tools aren't available, checks are gracefully skipped

**LLM Review Process:**
- Sends PR context (files, diffs, description) to LLM
- LLM analyzes against best practices for the language
- Returns issues tagged with severity: `[CRITICAL]`, `[HIGH]`, `[MEDIUM]`, `[LOW]`
- Backend parses severity tags and makes auto-merge decision

## Usage Workflows

### 1. Configure Repository

In Streamlit UI (http://localhost:8501) sidebar:
- Set **Default Repo** (e.g., `owner/repo`)
- Select **Instruction Language** from 12 available templates:
  - **Languages**: Python, JavaScript, TypeScript, Angular, React, Go, Java, C#
  - **Expert Domains**: Security, Performance, Documentation, Web Design
- **Enable Expert Agents** (Optional):
  - 🛡️ **Security Expert**: OWASP Top 10, auth vulnerabilities, data protection
  - ⚡ **Performance Expert**: Algorithm optimization, memory usage, caching
  - 📚 **Documentation Expert**: API docs, code comments, examples
  - 🎨 **Web Design Expert**: UI/UX, accessibility, responsive design
- Click **Save Config**

### 2. Select Language for Repository

Choose the primary language/framework of your repository from 12 enhanced templates:

**Programming Languages:**
- **Python** (3.12+): Type hints, async/await, modern patterns
- **JavaScript** (ES2024): Modern syntax, async patterns, XSS prevention
- **TypeScript** (5.0+): Strict mode, utility types, generics
- **Go** (1.21+): Concurrency safety, error handling, idioms
- **Java** (21+): Records, pattern matching, modern features
- **C#** (12+): Nullable reference types, async/await, LINQ

**Frontend Frameworks:**
- **Angular** (18+): Signals, standalone components, modern patterns
- **React** (18+): Hooks, concurrent features, modern state management

**Expert Review Domains:**
- **Security**: OWASP Top 10, authentication, data protection
- **Performance**: Algorithm complexity, memory optimization
- **Documentation**: API docs, code comments, examples
- **Web Design**: UI/UX, accessibility, responsive design

This determines:
- Review focus areas and best practices
- Severity classification guidelines
- Framework-specific patterns and anti-patterns
- Expert agent specialization

### 3. Fetch Pull Requests

**📋 List PRs tab:**
1. Click **Refresh PRs**
2. View all open PRs from configured repo
3. Note PR numbers for review

### 4. Initiate Review by PR Number

**🔍 Review PR tab:**
1. Enter repo and PR number
2. Select review language/framework from 12 templates
3. **Configure Expert Agents** (Optional parallel analysis):
   - 🛡️ **Security Expert**: Enable for vulnerability scanning
   - ⚡ **Performance Expert**: Enable for optimization analysis
   - 📚 **Documentation Expert**: Enable for doc completeness
   - 🎨 **Web Design Expert**: Enable for UI/UX review
4. Enable options:
   - ✅ **Run local checks** (language-specific linting & testing)
   - ✅ **Post review to GitHub**
5. Click **Run Review**

### 5. Backend Automated Review Process

The system automatically:

#### 4.1 Review with Severity Analysis
- Fetches PR details and files
- Runs **language-specific local checks** (optional):
  - **Python**: `ruff` (linting) + `pytest` (testing)
  - **JavaScript/TypeScript**: `eslint` + `jest`/`vitest`
  - **Angular**: `ng lint` + `ng test`
  - **React**: `eslint` + `jest`/`vitest`
  - **Go**: `go vet` + `go test`
  - **Java**: `checkstyle` + `maven test`/`gradle test`
  - **C#**: `dotnet format` + `dotnet test`
- Calls MCP server with language-specific instructions
- MCP analyzes code and returns severity-tagged issues:
  - **[CRITICAL]** - Security vulnerabilities, crashes, data loss
  - **[HIGH]** - Significant bugs, missing critical features
  - **[MEDIUM]** - Code quality issues, minor bugs
  - **[LOW]** - Style violations, suggestions

#### 4.2 Auto-Merge Decision

**✅ AUTO-MERGE (No blocking issues):**
- ✅ All local checks pass
- ✅ No CRITICAL issues
- ✅ No HIGH severity issues
- **Result**: PR is automatically approved and merged

**🚫 BLOCK PR (Critical/High issues found):**
- ❌ Local checks fail, OR
- ❌ CRITICAL severity issues detected, OR
- ❌ HIGH severity issues detected
- **Result**: PR blocked with "REQUEST_CHANGES" + detailed feedback

#### 4.3 Review Posted to GitHub

System posts review with:
- Decision: APPROVE or REQUEST_CHANGES
- Issues grouped by severity (CRITICAL, HIGH, MEDIUM, LOW)
- Local check results
- Auto-merge status

### Example Review Output

```markdown
## Automated Review for PR #123

### Local Checks (Language: Python)
- **ruff**: ✅ PASS
- **pytest**: ✅ PASS

### Expert Agent Analysis
- 🛡️ **Security Expert**: ⚠️ 1 vulnerability detected
- ⚡ **Performance Expert**: ✅ No performance issues
- 📚 **Documentation Expert**: ⚠️ 2 missing docstrings
- 🎨 **Web Design Expert**: ✅ UI/UX looks good

### Issues Detected

🔴 **CRITICAL Issues:**
- SQL injection vulnerability in database.py line 45
  <details>
  <summary>💡 Suggested Fix</summary>
  
  ```python
  # Use parameterized queries to prevent SQL injection
  cursor.execute(
      "SELECT * FROM users WHERE id = %s AND status = %s",
      (user_id, status)
  )
  ```
  </details>

🟠 **HIGH Issues:**
- Missing error handling for API connection failure
  <details>
  <summary>💡 Suggested Fix</summary>
  
  ```python
  try:
      response = requests.get(url, timeout=10)
      response.raise_for_status()
  except requests.RequestException as e:
      logger.error(f"API request failed: {e}")
      return None
  ```
  </details>

🟡 **MEDIUM Issues:**
- Function lacks type hints
  <details>
  <summary>💡 Suggested Fix</summary>
  
  ```python
  def process_data(items: list[dict], filter_key: str) -> list[dict]:
      return [item for item in items if filter_key in item]
  ```
  </details>

🟢 **LOW Issues:**
- Variable name could be more descriptive

### Decision
❌ **REQUEST CHANGES** - Critical or high severity issues found

🚫 **Blocked**: Address critical/high issues before merge.
```

## MCP Integration Details

### GitHub MCP Server Tools Used

- `github_list_pulls`: List open PRs for a repository
- `github_get_pull`: Get PR metadata, files, and diffs
- `github_create_review`: Submit a PR review (approve/request changes)
- `github_create_comment`: Post issue comment

### Architecture Flow

1. **Streamlit Frontend** sends HTTP requests to **FastAPI Backend**
2. **Backend** calls **MCP Service** which wraps **MCP Client**
3. **MCP Client** sends tool invocations to **GitHub MCP Server**
4. **GitHub MCP Server** translates to **GitHub REST API** calls
5. Results flow back: GitHub → MCP Server → Backend → Frontend

### Fallback Behavior

If the MCP server is unavailable, the backend falls back to direct GitHub REST API calls via `GitHubClient`.

## Prerequisites

- **Python 3.10+** (for backend/frontend)
- **Node.js 18+** (for GitHub MCP server)
- **GitHub Personal Access Token** with `repo` scope
- **Git** installed locally

## Environment Setup

### 1. GitHub Token

Create a GitHub token at: https://github.com/settings/tokens

Required scopes: `repo` (full control of private repositories)

### 2. LLM API Keys (Required for Expert Agents)

Get API keys for LLM integration:

**OpenAI (Recommended):**
- Visit: https://platform.openai.com/api-keys
- Create API key
- Models: GPT-4, GPT-4 Turbo, GPT-4o

**Anthropic (Alternative):**
- Visit: https://console.anthropic.com/
- Create API key  
- Models: Claude-3.5-Sonnet, Claude-3-Opus

### 3. Environment Configuration

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

**Complete .env example:**
```env
# GitHub Integration (Required)
GITHUB_TOKEN=ghp_your_github_token_here
MCP_SERVER_URL=http://localhost:3000

# LLM Integration (Required for Expert Agents)
LLM_PROVIDER=openai  # or "anthropic"
OPENAI_API_KEY=sk-your-openai-key-here
OPENAI_MODEL=gpt-4o

# Alternative: Anthropic
# ANTHROPIC_API_KEY=sk-ant-your-anthropic-key-here
# ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# Optional: Backend Configuration
BACKEND_PORT=8000
FRONTEND_PORT=8501
```

## Run

### Option 1: Individual Services

**Terminal 1 - Start Backend:**
```bash
mcp-backend
# or: uvicorn mcp_pr_manager.backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 - Start Frontend:**
```bash
mcp-frontend  
# or: streamlit run src/mcp_pr_manager/frontend/app.py --server.port 8501
```

**Access Application:**
- Frontend UI: http://localhost:8501
- Backend API: http://localhost:8000/docs

### Option 2: Docker Compose (Recommended)

```bash
# Build and start all services
docker-compose up --build

# Access:
# - Frontend: http://localhost:8501  
# - Backend API: http://localhost:8000/docs
# - Automatic GitHub MCP server integration
```

### Option 3: Manual GitHub MCP Server

If running services individually, you may need the GitHub MCP server:

```bash
# Install GitHub MCP server
npm install -g @modelcontextprotocol/server-github

# Set environment and start
export GITHUB_TOKEN=ghp_your_token
npx @modelcontextprotocol/server-github
```

## CLI (Legacy)

The original CLI is still available for power users:

```bash
mcp-pr-manager config init
mcp-pr-manager instructions list
mcp-pr-manager pr review --repo owner/name --pr 123
mcp-pr-manager pr approve --repo owner/name --pr 123 --body "LGTM"
```

For the full MCP demo experience, **use the Streamlit UI**.

## Test

```bash
pytest                    # Run tests
pytest -v                 # Verbose mode
pytest --cov             # With coverage
```

## Documentation

- **[PROJECT_SUMMARY.md](PROJECT_SUMMARY.md)** - Comprehensive project overview
- **[.github/copilot-instructions.md](.github/copilot-instructions.md)** - Development checklist
- **Backend API**: http://localhost:8000/docs (FastAPI auto-generated)
- **GitHub MCP Server**: https://github.com/modelcontextprotocol/servers

## Lint / format

- `ruff check .`
- `black .`
