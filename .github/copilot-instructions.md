- [x] Verify that the `copilot-instructions.md` file in the `.github` directory is created.
  - Created: `.github/copilot-instructions.md`

- [x] Clarify Project Requirements
  - Project type: Full-stack Python project (backend + frontend)
  - Goal: Demonstrate Automated PR Management via GitHub MCP Server

- [x] Scaffold the Project
  - Added `pyproject.toml`, `src/mcp_pr_manager/`, backend/, frontend/, tests/, docker-compose, Dockerfiles

- [x] Customize the Project
  - **Backend**: FastAPI service with MCP client connecting to GitHub MCP server
  - **Frontend**: Streamlit UI for PR review workflows
  - **CLI**: Legacy tool for power users (kept for compatibility)

- [x] Install Required Extensions
  - None required for this scaffold.

- [x] Compile the Project
  - Created `.venv`, installed `.[dev]`, and validated `ruff`, `black --check`, and `pytest`.

- [x] Create and Run Task
  - Added VS Code tasks for `pytest` and `ruff`.

- [ ] Launch the Project
  - Pending: confirm whether you want a `launch.json` / debug configuration added.

- [x] Ensure Documentation is Complete
  - `README.md` added with run/test instructions.
