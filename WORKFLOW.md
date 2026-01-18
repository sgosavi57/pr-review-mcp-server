# Automated PR Review Workflow

This document describes the complete workflow for automated pull request management with severity-based auto-merge decisions.

## Workflow Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                    1. REVIEWER CONFIGURATION                        │
│  • Configure GitHub repository (owner/repo)                         │
│  • Select review language (python, javascript, typescript, etc.)    │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    2. FETCH PULL REQUESTS                           │
│  • List all open PRs from configured repository                     │
│  • Display PR numbers, titles, and authors                          │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  3. INITIATE REVIEW BY PR NUMBER                    │
│  • Reviewer selects PR number to review                             │
│  • System fetches PR details, files, and diffs                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│              4. BACKEND AUTOMATED REVIEW AGENT                      │
│                                                                       │
│  4.1 LOCAL CHECKS (Optional)                                        │
│      • Run ruff (Python linter)                                     │
│      • Run pytest (unit tests)                                      │
│                                                                       │
│  4.2 LLM EXPERT AGENT SYSTEM                                        │
│      🤖 PRIMARY REVIEW ENGINE                                        │
│      • Load language-specific instructions (Python, JS, Angular...)  │
│      • Call GitHub MCP server with PR context                       │
│      • LLM (OpenAI/Anthropic) analyzes code with severity tagging   │
│                                                                       │
│      👥 PARALLEL EXPERT AGENTS (Optional)                           │
│      • 🛡️ Security Expert: Dedicated security vulnerability scan     │
│      • ⚡ Performance Expert: Algorithm complexity & optimization     │
│      • 📚 Docs Expert: Documentation completeness & clarity          │
│      • 🎨 WebDesign Expert: UI/UX, accessibility, responsive design  │
│                                                                       │
│      🔄 LLM INTEGRATION FLOW:                                        │
│      1. Prepare prompts with instruction templates                   │
│      2. Send PR context + files to LLM via MCP server               │
│      3. LLM analyzes and returns severity-tagged issues + fixes:    │
│        ├─ [CRITICAL] Security vulnerabilities, crashes              │
│        ├─ [HIGH] Significant bugs, missing features                 │
│        ├─ [MEDIUM] Code quality issues, minor bugs                  │
│        └─ [LOW] Style violations, suggestions                       │
│      4. Parse suggested fixes from "Suggested Fix:" code blocks     │
│                                                                       │
│  4.3 DECISION LOGIC                                                 │
│      ┌─────────────────────────────────────────────┐               │
│      │  Has CRITICAL or HIGH issues?               │               │
│      │  OR Local checks failed?                    │               │
│      └──────┬───────────────────────┬───────────────┘               │
│            YES                     NO                               │
│             │                       │                               │
│             ▼                       ▼                               │
│      ┌──────────────┐      ┌──────────────────┐                    │
│      │  🚫 BLOCK PR │      │ ✅ AUTO-MERGE PR │                    │
│      │              │      │                  │                    │
│      │ - Decision:  │      │ - Decision:      │                    │
│      │   REQUEST    │      │   APPROVE        │                    │
│      │   CHANGES    │      │                  │                    │
│      │ - Post       │      │ - Post approval  │                    │
│      │   detailed   │      │   review         │                    │
│      │   feedback   │      │ - Merge PR       │                    │
│      └──────────────┘      └──────────────────┘                    │
└─────────────────────────────────────────────────────────────────────┘
```

## Detailed Step-by-Step Process

### Step 1: Reviewer Configuration

**Location**: Streamlit UI Sidebar

**Actions**:
1. Set **Default Repository** (format: `owner/repo`)
2. Select **Instruction Language** from dropdown:
   - Python, JavaScript, TypeScript, Angular, React
   - Go, Java, C#
   - Security, Performance, Documentation, Web Design
3. **Enable Expert Agents** (Optional):
   - 🛡️ Security Expert: Scans for XSS, SQLi, vulnerabilities
   - ⚡ Performance Expert: Checks complexity, inefficiencies
   - 📚 Documentation Expert: Ensures docstrings and API docs
   - 🎨 Web Design Expert: Reviews UI/UX, accessibility, responsiveness
4. Click **Save Config**

**Result**: Configuration saved to `config.toml`

---

### Step 2: Fetch Pull Requests

**Location**: Streamlit UI → **📋 List PRs** tab

**Actions**:
1. Click **Refresh PRs** button
2. System calls GitHub API via MCP server
3. Displays list of open PRs with:
   - PR number
   - Title
   - Author
   - URL

**Result**: Reviewer can see all open PRs and select one for review

---

### Step 3: Initiate Review

**Location**: Streamlit UI → **🔍 Review PR** tab

**Actions**:
1. Enter **Repository** (or use default from config)
2. Enter **PR Number** to review
3. Select **Review Language** (determines instruction template)
4. **Configure Expert Agents** (Optional):
   - 🛡️ **Security Expert**: Enable for vulnerability scanning
   - ⚡ **Performance Expert**: Enable for optimization analysis
   - 📚 **Documentation Expert**: Enable for doc completeness
   - 🎨 **Web Design Expert**: Enable for UI/UX review
5. Enable options:
   - ✅ **Run local checks** (executes ruff/pytest)
   - ✅ **Post review to GitHub** (submits review and auto-merge)
6. Click **Run Review**

**What Happens**:
- Frontend sends POST request to backend `/review` endpoint
- Backend initiates automated review process

---

### Step 4: Backend Automated Review

#### 4.1 Run Local Checks (Optional)

If "Run local checks" is enabled:

```python
# Run ruff (Python linter)
subprocess.run([sys.executable, "-m", "ruff", "check", "."])

# Run pytest (unit tests)
subprocess.run([sys.executable, "-m", "pytest"])
```

**Checks tracked**:
- `ruff`: Code linting (style, imports, errors)
- `pytest`: Unit test execution

**Result**: List of `CheckResult` objects with pass/fail status

#### 4.2 LLM Expert Agent Review System

**LLM Configuration**:
```bash
# Required environment variables for LLM integration
export OPENAI_API_KEY="sk-..."
# OR
export ANTHROPIC_API_KEY="sk-ant-..."
```

**Primary Review Process**:
1. Load language-specific instruction template
2. Prepare payload with:
   - PR metadata (number, title, body)
   - File changes (additions, deletions, patches)
   - Local check results
   - Language-specific review instructions
3. Call GitHub MCP server with LLM integration
4. LLM analyzes code using advanced reasoning
5. Returns severity-tagged issues with suggested fixes

**Expert Agent Parallel Processing** (if enabled):
```python
# Each expert agent runs independently
if expert_agents['security']:
    security_review = await llm_review_with_template('security.md')
if expert_agents['performance']:
    performance_review = await llm_review_with_template('performance.md')
if expert_agents['docs']:
    docs_review = await llm_review_with_template('docs.md')
if expert_agents['webdesign']:
    webdesign_review = await llm_review_with_template('webdesign.md')
```

**Enhanced LLM Response Format with Suggested Fixes**:
```
[CRITICAL] SQL injection vulnerability in database.py line 45
Suggested Fix:
```python
# Use parameterized queries to prevent SQL injection
cursor.execute(
    "SELECT * FROM users WHERE id = %s AND status = %s",
    (user_id, status)
)
```

[HIGH] Missing error handling for API connection
Suggested Fix:
```python
try:
    response = requests.get(url, timeout=10)
    response.raise_for_status()
except requests.RequestException as e:
    logger.error(f"API request failed: {e}")
    return None
```

[MEDIUM] Function lacks type hints for parameters
Suggested Fix:
```python
def process_data(items: list[dict], filter_key: str) -> list[dict]:
    return [item for item in items if filter_key in item]
```

[LOW] Variable name 'x' could be more descriptive
```

**Advanced Parsing**:
- Extract severity-tagged issues: `[CRITICAL]`, `[HIGH]`, `[MEDIUM]`, `[LOW]`
- Parse "Suggested Fix:" code blocks following issues
- Create `Issue` objects with severity, message, and optional fix code
- Store suggested fixes for inclusion in GitHub reviews

#### 4.3 Auto-Merge Decision Logic

```python
# Check for blocking issues
has_blocking = any(issue.severity in ["CRITICAL", "HIGH"] for issue in issues)
checks_passed = all(check.ok for check in checks)

# Determine auto-merge eligibility
can_auto_merge = checks_passed and not has_blocking

if not checks_passed or has_blocking:
    decision = "REQUEST_CHANGES"  # Block PR
else:
    decision = "APPROVE"  # Auto-merge PR
```

**Decision Matrix**:

| Local Checks | CRITICAL Issues | HIGH Issues | Decision | Auto-Merge |
|--------------|-----------------|-------------|----------|------------|
| ✅ Pass      | ❌ None         | ❌ None     | APPROVE | ✅ Yes     |
| ✅ Pass      | ❌ None         | ⚠️ Present  | REQUEST_CHANGES | ❌ No |
| ✅ Pass      | 🔴 Present      | Any         | REQUEST_CHANGES | ❌ No |
| ❌ Fail      | Any             | Any         | REQUEST_CHANGES | ❌ No |

#### 4.4 Post Review to GitHub

**If auto-merge eligible (APPROVE)**:
1. Create review with `event: "APPROVE"` and detailed body
2. Call GitHub API to merge PR:
   ```python
   PUT /repos/{owner}/{repo}/pulls/{pr_number}/merge
   {
       "commit_title": "Auto-merge PR #123: Fix bug",
       "commit_message": "✅ Automated merge - no blocking issues detected.",
       "merge_method": "merge"
   }
   ```
3. Return success result with merge details

**If blocked (REQUEST_CHANGES)**:
1. Create review with `event: "REQUEST_CHANGES"`
2. Include detailed feedback with issues grouped by severity
3. DO NOT merge
4. Return result indicating PR is blocked

---

## Review Body Format

### Approved and Auto-Merged (with Expert Agents & Suggested Fixes)

```markdown
## Automated Review for PR #123

### Local Checks
- **ruff**: ✅ PASS
- **pytest**: ✅ PASS

### Expert Agent Analysis
- 🛡️ **Security Expert**: ✅ No vulnerabilities detected
- ⚡ **Performance Expert**: ✅ No performance issues
- 📚 **Documentation Expert**: ⚠️ 2 minor suggestions
- 🎨 **Web Design Expert**: ✅ UI/UX looks good

### Issues Detected

🟡 **MEDIUM Issues:**
- Consider adding unit tests for edge cases
  <details>
  <summary>💡 Suggested Fix</summary>
  
  ```python
  def test_edge_cases():
      assert process_data([], "key") == []
      assert process_data([{"key": None}], "key") == []
  ```
  </details>

- Function `process_data` could be more modular
  <details>
  <summary>💡 Suggested Fix</summary>
  
  ```python
  def filter_by_key(items: list[dict], key: str) -> list[dict]:
      return [item for item in items if key in item]
  
  def process_data(items: list[dict], filter_key: str) -> list[dict]:
      filtered = filter_by_key(items, filter_key)
      return validate_and_transform(filtered)
  ```
  </details>

🟢 **LOW Issues:**
- Variable name 'temp' could be more descriptive
- Missing docstring for helper function
  <details>
  <summary>💡 Suggested Fix</summary>
  
  ```python
  def helper_function(data):
      """Process and validate input data.
      
      Args:
          data: Input data to process
          
      Returns:
          Processed and validated data
      """
      return data
  ```
  </details>

### Decision
✅ **APPROVE** - No blocking issues detected

🔄 **Auto-merge eligible**: This PR can be merged automatically.
```

### Blocked with Feedback

```markdown
## Automated Review for PR #456

### Local Checks
- **ruff**: ✅ PASS
- **pytest**: ❌ FAIL

### Issues Detected

🔴 **CRITICAL Issues:**
- SQL injection vulnerability in `database.py` line 45
- Hardcoded credentials found in `config.py` line 12

🟠 **HIGH Issues:**
- Missing error handling for API connection failure
- Resource leak: file handle not closed in exception case

🟡 **MEDIUM Issues:**
- Function lacks type hints
- Complex nested logic should be extracted to helper

### Decision
❌ **REQUEST CHANGES** - Critical or high severity issues found

🚫 **Blocked**: Address critical/high issues before merge.
```

---

## Severity Guidelines

### [CRITICAL] - Immediate Block
- **Security**: SQL injection, XSS, hardcoded secrets, authentication bypass
- **Data Integrity**: Data loss risks, corruption, race conditions
- **Reliability**: Crashes, unhandled exceptions causing failures
- **Examples**:
  - `[CRITICAL] SQL injection in database query`
  - `[CRITICAL] Hardcoded API key in source code`
  - `[CRITICAL] Data race in concurrent map access`

### [HIGH] - Block Until Fixed
- **Correctness**: Significant bugs affecting core functionality
- **Performance**: Major performance degradation, memory leaks
- **Missing Features**: Critical requirements not met
- **Examples**:
  - `[HIGH] Missing error handling for network requests`
  - `[HIGH] Memory leak due to unclosed connections`
  - `[HIGH] Missing validation for user input`

### [MEDIUM] - Review Recommended
- **Code Quality**: Maintainability issues, technical debt
- **Minor Bugs**: Edge cases not handled, minor logic errors
- **Design**: Suboptimal patterns, missing abstractions
- **Examples**:
  - `[MEDIUM] Function lacks type hints`
  - `[MEDIUM] Complex nested logic should be refactored`
  - `[MEDIUM] Missing unit tests for new function`

### [LOW] - Suggestions Only
- **Style**: Naming conventions, formatting
- **Optimizations**: Minor performance improvements
- **Documentation**: Missing comments or docstrings
- **Examples**:
  - `[LOW] Variable name 'x' could be more descriptive`
  - `[LOW] Could use list comprehension for cleaner code`
  - `[LOW] Missing docstring for public function`

---

## Frontend Display

The Streamlit UI displays the review results with:

### Auto-Merge Status Banner
```
✅ Auto-merged successfully! PR has been merged automatically.
```
or
```
⚠️ Could not auto-merge: Branch has conflicts
```

### Decision Cards
- **Decision**: APPROVE ✅ or REQUEST_CHANGES ❌
- **Auto-merge Status**: Eligible ✅ or Blocked 🚫

### Issues by Severity
- 🔴 **CRITICAL Issues** (expandable list)
- 🟠 **HIGH Issues** (expandable list)
- 🟡 **MEDIUM Issues** (expandable list)
- 🟢 **LOW Issues** (collapsible expander)

### Local Checks Results
- ✅ PASS or ❌ FAIL for each check
- Output details for failed checks

---

## Configuration Files

### Instruction Templates (Enhanced with awesome-copilot patterns)

Located in: `src/mcp_pr_manager/instruction_templates/`

**Language-Specific Templates**:
- `python.md` - Python 3.12+, type hints, async/await, security patterns
- `javascript.md` - ES2024, async patterns, XSS prevention, modern features
- `typescript.md` - TypeScript 5.0+, strict mode, utility types, generics
- `angular.md` - Angular 18+, Signals, standalone components, modern patterns
- `react.md` - React 18+, hooks, concurrent features, modern state management
- `go.md` - Go 1.21+, concurrency safety, error handling, idioms
- `java.md` - Java 21+, records, pattern matching, modern features
- `csharp.md` - C# 12+, async/await, LINQ, nullable reference types

**Expert Agent Templates**:
- `security.md` - XSS, SQLi, authentication, authorization, data protection
- `performance.md` - Algorithm complexity, memory usage, caching, optimization
- `docs.md` - API documentation, code comments, README, examples
- `webdesign.md` - UI/UX review, accessibility, responsive design, visual hierarchy

**All templates include**:
- LLM-optimized review prompts based on GitHub's awesome-copilot
- Severity-based issue classification
- Suggested fix generation patterns
- Framework-specific best practices

**Key Section in Each Template**:
```markdown
**IMPORTANT: Tag each issue with severity:**

- [CRITICAL] - Security vulnerabilities, crashes, data loss
- [HIGH] - Significant bugs, missing critical features
- [MEDIUM] - Code quality issues, minor bugs
- [LOW] - Style violations, suggestions

**Auto-merge logic:**
- PRs with CRITICAL or HIGH issues → **BLOCKED**
- PRs with only MEDIUM/LOW issues or none → **AUTO-MERGED**
```

---

## API Endpoints

### POST `/review`

**Request**:
```json
{
  "repo": "owner/repo",
  "pr_number": 123,
  "language": "python",
  "run_checks": true,
  "post_review": true,
  "expert_agents": {
    "security": true,
    "performance": false,
    "docs": true,
    "webdesign": false
  }
}
```

**Response**:
```json
{
  "review": {
    "decision": "APPROVE",
    "body": "## Automated Review...",
    "checks": [
      {"name": "ruff", "ok": true},
      {"name": "pytest", "ok": true}
    ],
    "issues": [
      {
        "severity": "MEDIUM", 
        "message": "Function lacks type hints", 
        "file": "src/utils.py",
        "fix_code": "def process(data: list[str]) -> dict[str, int]:"
      }
    ],
    "expert_results": {
      "security": {"issues_found": 0, "status": "clean"},
      "performance": {"issues_found": 1, "status": "minor_issues"},
      "docs": {"issues_found": 3, "status": "needs_improvement"},
      "webdesign": {"issues_found": 0, "status": "not_applicable"}
    },
    "can_auto_merge": true
  },
  "merged": true,
  "merge_result": {
    "sha": "abc123",
    "merged": true,
    "message": "Pull Request successfully merged"
  }
}
```

---

## Error Handling

### Merge Failures

If auto-merge fails (branch protection, conflicts, permissions):
```json
{
  "merged": false,
  "merge_error": "Pull Request is not mergeable: conflicts exist"
}
```

The review is still posted with APPROVE decision, but manual merge required.

### MCP Server Unavailable

If MCP server is down:
- System still runs local checks
- Severity analysis skipped
- Decision based only on local checks
- Review posted as fallback

---

## Benefits of This Workflow

1. **Consistency**: Automated reviews follow same standards every time
2. **Speed**: Reviews happen instantly on PR submission
3. **Safety**: Critical/high issues block merges automatically
4. **Transparency**: Clear severity levels help prioritize fixes
5. **Efficiency**: Clean PRs merge automatically without human intervention
6. **Audit Trail**: All reviews posted to GitHub with detailed reasoning

---

## Customization

### Adjust Severity Thresholds

To make auto-merge more/less strict, edit [reviewer.py](src/mcp_pr_manager/reviewer.py):

```python
def _has_blocking_issues(issues: list[Issue]) -> bool:
    """Check if there are any CRITICAL or HIGH severity issues."""
    # Option 1: Block only on CRITICAL (more permissive)
    return any(issue.severity == "CRITICAL" for issue in issues)
    
    # Option 2: Block on CRITICAL, HIGH, MEDIUM (more strict)
    return any(issue.severity in ["CRITICAL", "HIGH", "MEDIUM"] for issue in issues)
```

### Add Custom Checks

Add new checks in [reviewer.py](src/mcp_pr_manager/reviewer.py):

```python
def run_custom_security_scan() -> CheckResult:
    """Run security vulnerability scanner."""
    result = subprocess.run(
        ["bandit", "-r", "."],
        capture_output=True,
        text=True,
    )
    return CheckResult(
        name="bandit",
        ok=result.returncode == 0,
        output=result.stdout,
    )
```

---

## Troubleshooting

### LLM Integration Issues

Check:
1. **API Keys**: Set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` environment variable
2. **MCP Server**: GitHub MCP server must be running with LLM integration
3. **Template Loading**: Verify instruction templates exist in `instruction_templates/`
4. **Expert Agents**: Check if expert agent checkboxes are properly configured
5. **Rate Limits**: Monitor LLM API usage and rate limiting

### Expert Agents Not Working

Check:
1. **API Configuration**: Ensure LLM API keys are properly set
2. **Template Files**: Verify expert templates exist (security.md, performance.md, etc.)
3. **Frontend Config**: Ensure expert agent checkboxes are enabled in UI
4. **Backend Integration**: Check expert agent flags in review request payload

### Suggested Fixes Missing

Check:
1. **LLM Response Format**: Ensure LLM is returning "Suggested Fix:" blocks
2. **Parsing Logic**: Verify `_parse_issues_from_mcp` function is working
3. **Template Instructions**: Check if templates include fix generation prompts
4. **GitHub Display**: Verify `<details>` tags are rendering in PR reviews

### PRs Not Auto-Merging

Check:
1. Is `post_review` enabled? (Must be true to merge)
2. Are there CRITICAL/HIGH issues? (Check review body)
3. Do local checks pass? (Check test results)
4. Branch protection rules? (May prevent automated merges)
5. Merge conflicts? (Requires manual resolution)
6. Expert agent results? (May add blocking issues)

### MCP Server Not Responding

Check:
1. Is GitHub MCP server running? (`npx @modelcontextprotocol/server-github`)
2. Correct MCP server URL in config? (Default: `http://localhost:3000`)
3. Network connectivity?

### Reviews Too Strict/Lenient

Adjust instruction templates to guide MCP:
- Add more context for severity classification
- Provide examples of what constitutes each severity
- Emphasize specific concerns for your project
