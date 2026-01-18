from __future__ import annotations

import os

import httpx
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def run():
    """Entry point for mcp-frontend command."""
    import subprocess
    import sys

    subprocess.run([sys.executable, "-m", "streamlit", "run", __file__], check=False)


def api_call(method: str, endpoint: str, params=None, **kwargs):
    """Helper for backend API calls."""
    url = f"{BACKEND_URL}{endpoint}"
    with httpx.Client(timeout=60.0) as client:
        if method.upper() == "GET":
            r = client.get(url, params=params, **kwargs)
        else:
            r = client.post(url, **kwargs)
        if r.status_code >= 400:
            # Surface backend error details (FastAPI typically returns {"detail": ...}).
            detail = None
            try:
                payload = r.json()
                if isinstance(payload, dict) and "detail" in payload:
                    detail = payload.get("detail")
            except Exception:
                payload = None

            msg = f"HTTP {r.status_code} calling {endpoint}"
            if detail:
                raise RuntimeError(f"{msg}: {detail}")
            if payload is not None:
                raise RuntimeError(f"{msg}: {payload}")
            raise RuntimeError(f"{msg}: {r.text}")

        return r.json()


st.set_page_config(page_title="MCP PR Manager", page_icon="🔧", layout="wide")

st.title("🔧 Automated PR Management via MCP")
st.markdown("**Demo**: Streamlit UI → FastAPI Backend → GitHub MCP Server")

# Sidebar: Configuration
st.sidebar.header("⚙️ Configuration")

try:
    config = api_call("GET", "/config")
    repo_default = config.get("default_repo", "")
    language_default = config.get("instructions_language", "python")
    supported = config.get("supported_languages", [])
except Exception as e:
    st.sidebar.error(f"Backend unreachable: {e}")
    st.stop()

with st.sidebar.form("config_form"):
    github_url = st.text_input("GitHub URL", value=config.get("github_url", "https://github.com"))
    repo = st.text_input("Default Repo (owner/name)", value=repo_default)
    language = st.selectbox(
        "Instruction Language",
        options=supported,
        index=supported.index(language_default) if language_default in supported else 0,
    )
    submitted = st.form_submit_button("Save Config")

    if submitted:
        try:
            api_call(
                "POST",
                "/config",
                json={
                    "github_url": github_url,
                    "repo": repo,
                    "instructions_language": language,
                },
            )
            st.success("Config saved!")
            st.rerun()
        except Exception as e:
            st.error(f"Failed to save config: {e}")

# Main UI: Tabs
tab1, tab2 = st.tabs(
    ["📋 List PRs", "🔍 Review PR"]
)

def extract_repo_parts(repo_input: str) -> tuple[str, str]:
    """Extract owner/repo from various GitHub URL formats."""
    if not repo_input:
        raise ValueError("Repo input is empty")
    
    # Clean up the input
    repo_input = repo_input.strip()
    
    # If it's a full GitHub URL, extract the repo part
    if repo_input.startswith(("http://", "https://")):
        # Handle URLs like https://github.com/owner/repo or https://github.com/owner/repo.git
        # Remove protocol and split by /
        url_without_protocol = repo_input.split("://", 1)[1] if "://" in repo_input else repo_input
        parts = url_without_protocol.rstrip("/").rstrip(".git").split("/")
        
        # Try to find "github" keyword first for standard URLs
        try:
            github_idx = next(i for i, part in enumerate(parts) if "github" in part.lower())
            if github_idx + 2 < len(parts):
                owner, name = parts[github_idx + 1], parts[github_idx + 2]
                return owner.strip(), name.strip()
        except (StopIteration, IndexError):
            pass
            
        # Fallback: assume the last two parts are owner/repo (e.g. self-hosted GHE)
        # We need at least domain + owner + repo = 3 parts
        if len(parts) >= 3:
            owner, name = parts[-2], parts[-1]
            return owner.strip(), name.strip()
            
        raise ValueError("Invalid GitHub URL format or could not extract owner/repo")
    else:
        # Handle direct owner/repo format
        parts = repo_input.split("/")
        if len(parts) == 2:
            owner, name = parts
        else:
            raise ValueError("Repo must be in 'owner/repo' format or valid GitHub URL")
    
    # Validate the extracted parts
    owner, name = owner.strip(), name.strip()
    if not owner or not name:
        raise ValueError("Owner or repository name is empty")
    
    return owner, name


with tab1:
    st.header("Pull Requests")
    
    # Initialize session state for PRs
    if "prs_data" not in st.session_state:
        st.session_state.prs_data = []
    if "show_diffs" not in st.session_state:
        st.session_state.show_diffs = False
    if "last_refresh" not in st.session_state:
        st.session_state.last_refresh = None
    
    if repo:
        # Normalize the current repo string so session state works even if the user pasted a URL.
        normalized_current_repo = None
        try:
            o, n = extract_repo_parts(repo)
            normalized_current_repo = f"{o}/{n}"
        except Exception:
            normalized_current_repo = None

        col1, col2 = st.columns([2, 1])
        with col1:
            # Add checkbox to include diffs
            show_diffs = st.checkbox(
                "Show code diffs", 
                value=st.session_state.show_diffs,
                key="diffs_checkbox",
                help="Include file changes and diffs (may take longer to load)"
            )
            st.session_state.show_diffs = show_diffs
        
        with col2:
            refresh_clicked = st.button("Refresh PRs", key="refresh_prs_btn")
        
        # Handle refresh logic
        if refresh_clicked:
            try:
                owner, name = extract_repo_parts(repo)
                normalized = f"{owner}/{name}"
                
                with st.spinner("Loading PRs..."):
                    # Call API with include_diffs parameter
                    params = {"include_diffs": str(show_diffs).lower()} if show_diffs else {}
                    result = api_call("GET", f"/repos/{owner}/{name}/pulls", params=params)
                    pulls = result.get("pulls", []) if result else []
                    
                    # Store in session state
                    st.session_state.prs_data = pulls
                    st.session_state.last_refresh = normalized
                    
                    if pulls:
                        st.success(f"Found {len(pulls)} PRs")
                    else:
                        st.info("No open PRs found")
                        
            except ValueError as e:
                st.error(f"Invalid repo format: {e}")
            except Exception as e:
                st.error(f"Error listing PRs: {e}")
        
        # Display PRs from session state
        if st.session_state.prs_data and normalized_current_repo and st.session_state.last_refresh == normalized_current_repo:
            st.subheader(f"Pull Requests ({len(st.session_state.prs_data)})")
            
            for i, pr in enumerate(st.session_state.prs_data):
                if not isinstance(pr, dict):
                    continue
                
                # Basic PR info in expandable sections with unique keys
                pr_number = str(pr.get('number', 'Unknown'))
                pr_title = str(pr.get('title', 'No Title'))[:100]
                
                with st.expander(f"**#{pr_number}** - {pr_title}"):
                    col1, col2 = st.columns([2, 1])
                    with col1:
                        st.write(f"**Author:** {str(pr.get('author', 'Unknown'))}")
                        st.write(f"**State:** {str(pr.get('state', 'unknown'))}")
                        if pr.get('html_url') and isinstance(pr.get('html_url'), str):
                            st.markdown(f"**URL:** [View PR]({pr['html_url']})")
                    with col2:
                        if pr.get('created_at') and isinstance(pr.get('created_at'), str):
                            st.write(f"**Created:** {pr['created_at'][:10]}")
                        if pr.get('updated_at') and isinstance(pr.get('updated_at'), str):
                            st.write(f"**Updated:** {pr['updated_at'][:10]}")
                    
                    # Show diffs if available and requested (moved to expander level)
                    if show_diffs and pr.get('files') and isinstance(pr.get('files'), list):
                        st.subheader("📁 Changed Files")
                        for j, file in enumerate(pr['files'][:5]):  # Limit to 5 files
                            if not isinstance(file, dict):
                                continue
                            
                            filename = str(file.get('filename', 'Unknown file'))
                            additions = file.get('additions', 0)
                            deletions = file.get('deletions', 0)
                            
                            # Ensure numeric values are valid
                            if not isinstance(additions, (int, float)) or additions == float('inf') or additions == float('-inf'):
                                additions = 0
                            if not isinstance(deletions, (int, float)) or deletions == float('inf') or deletions == float('-inf'):
                                deletions = 0
                            
                            with st.expander(f"{filename} (+{int(additions)} -{int(deletions)})"):
                                st.write(f"**Status:** {str(file.get('status', 'unknown'))}")
                                st.write(f"**Changes:** +{int(additions)} additions, -{int(deletions)} deletions")
                                
                                patch = file.get('patch')
                                if patch and isinstance(patch, str) and len(patch) > 0:
                                    # Truncate very large patches
                                    display_patch = patch[:2000] if len(patch) > 2000 else patch
                                    st.code(display_patch, language='diff')
                                    if len(patch) > 2000:
                                        st.info(f"Diff truncated (showing first 2000 of {len(patch)} characters)")
                                else:
                                    st.info("No diff available (binary file or too large)")
                    elif show_diffs:
                        st.info("No file changes available for this PR")
        elif refresh_clicked:
            # This will only show if there was an error or no data
            pass
        else:
            st.info("Click 'Refresh PRs' to load pull requests for this repository")
            
    else:
        st.warning("Set a default repo in the sidebar.")

with tab2:
    st.header("Run Automated Review")

    # Initialize session state for review result if not present
    if "review_result" not in st.session_state:
        st.session_state.review_result = None

    review_repo = st.text_input("Repo (owner/name)", value=repo)
    review_pr = st.number_input("PR Number", min_value=1, step=1, value=1)
    review_lang = st.selectbox("Language", options=supported, key="review_lang")
    run_checks = st.checkbox("Run local checks (ruff/pytest)", value=True)
    
    with st.expander("⚙️ Smart Context Pruning (Token Optimization)"):
        st.caption("Reduce token costs by 40-60% using AST-based code extraction.")
        pruning_enabled = st.checkbox(
            "Enable Context Pruning",
            value=config.get("pruning_enabled", True),
            help="Intelligently extract only relevant code sections before sending to LLM."
        )
        pruning_strategy = st.selectbox(
            "Pruning Strategy",
            options=["full", "smart", "minimal"],
            index=["full", "smart", "minimal"].index(config.get("pruning_strategy", "smart")),
            help=(
                "full: Send entire file (no pruning)\n"
                "smart: Extract functions/classes with bodies (recommended)\n"
                "minimal: Extract only signatures"
            )
        )
    
    with st.expander("🕵️ Expert Agents (Advanced Analysis)"):
        st.caption("Enable specialized agents to run parallel checks.")
        col_exp1, col_exp2, col_exp3 = st.columns(3)
        with col_exp1:
            enable_security = st.checkbox(
                "🛡️ Security Expert", help="Scans for XSS, SQLi, and vulnerabilities."
            )
        with col_exp2:
            enable_performance = st.checkbox(
                "⚡ Performance Expert", help="Checks for complexity and inefficiencies."
            )
        with col_exp3:
            enable_docs = st.checkbox(
                "📚 Documentation Expert",
                help="Ensures docstrings and API docs are present.",
            )

    # Review Mode Selection
    review_mode = st.radio(
        "Review Mode",
        options=["Draft (Edit before posting)", "Auto-Publish"],
        help="Draft mode lets you edit the AI's review before sending it to GitHub."
    )
    post_review = (review_mode == "Auto-Publish")

    if st.button("Run Review"):
        if not review_repo:
            st.error("Repo is required")
        else:
            try:
                # Validate repo format first
                extract_repo_parts(review_repo)
            except ValueError as e:
                st.error(f"Invalid repo format: {e}")
                st.stop()
                
            with st.spinner("Running automated review..."):
                try:
                    # Clear previous result
                    st.session_state.review_result = None
                    
                    result = api_call(
                        "POST",
                        "/review",
                        json={
                            "repo": review_repo,
                            "pr_number": review_pr,
                            "language": review_lang,
                            "run_checks": run_checks,
                            "post_review": post_review,
                            "enable_security": enable_security,
                            "enable_performance": enable_performance,
                            "enable_docs": enable_docs,
                            "pruning_enabled": pruning_enabled,
                            "pruning_strategy": pruning_strategy,
                        },
                    )
                    st.session_state.review_result = result
                    st.success("✅ Review complete!")
                except Exception as e:
                    st.error(f"Review failed: {e}")

    # Display Results if available
    if st.session_state.review_result:
        result = st.session_state.review_result
        
        st.divider()
        st.subheader("Review Analysis Results")

        # Show merge status prominently
        if result.get("merged"):
            st.success(
                "🔄 **Auto-merged successfully!** "
                "PR has been merged automatically."
            )
            if "merge_result" in result:
                with st.expander("Merge Details"):
                    st.json(result["merge_result"])
        elif result.get("merge_error"):
            st.warning(f"⚠️ Could not auto-merge: {result['merge_error']}")
        
        # Decision and auto-merge status
        col1, col2 = st.columns(2)
        with col1:
            decision = result.get("decision", "N/A")
            if decision == "APPROVE":
                st.success(f"**Decision:** ✅ {decision}")
            else:
                st.error(f"**Decision:** ❌ {decision}")
        
        with col2:
            can_merge = result.get("can_auto_merge", False)
            if can_merge:
                st.success("**Auto-merge:** ✅ Eligible")
            else:
                st.error("**Auto-merge:** 🚫 Blocked")
        
        # Show issues by severity
        if result.get("issues"):
            st.subheader("🔍 Issues Detected")
            issues = result["issues"]
            
            critical = [i for i in issues if i["severity"] == "CRITICAL"]
            high = [i for i in issues if i["severity"] == "HIGH"]
            medium = [i for i in issues if i["severity"] == "MEDIUM"]
            low = [i for i in issues if i["severity"] == "LOW"]
            
            def display_issues_with_fixes(issue_list: list, color_emoji: str, level_name: str, blocking: bool = False):
                """Display issues with suggested fixes in expandable sections."""
                for issue in issue_list:
                    if issue.get("fix_code"):
                        # Use expander for issues with fixes
                        with st.expander(f"{color_emoji} {issue['message']} 💡"):
                            st.markdown("**Suggested Fix:**")
                            st.code(issue["fix_code"], language="auto")
                    else:
                        # Simple bullet point for issues without fixes
                        st.markdown(f"- {issue['message']}")
            
            if critical:
                st.error(f"🔴 **{len(critical)} CRITICAL Issues - Merge Blocked**")
                display_issues_with_fixes(critical, "🔴", "CRITICAL", True)
            
            if high:
                st.warning(f"🟠 **{len(high)} HIGH Issues - Merge Blocked**")
                display_issues_with_fixes(high, "🟠", "HIGH", True)
            
            if medium:
                st.info(f"🟡 **{len(medium)} MEDIUM Issues**")
                display_issues_with_fixes(medium, "🟡", "MEDIUM")
            
            if low:
                with st.expander(f"🟢 {len(low)} LOW Issues"):
                    display_issues_with_fixes(low, "🟢", "LOW")
        if review_mode == "Draft (Edit before posting)" and not result.get("posted_url"):
            st.info(
                "✏️ **Draft Mode Active**: You can edit the review below before publishing."
            )
            edited_body = st.text_area(
                "Edit Review Body", value=result["body"], height=400, key="draft_editor"
            )
            
            col_pub1, col_pub2 = st.columns(2)
            with col_pub1:
                if st.button("🚀 Publish Review to GitHub", type="primary"):
                    try:
                        with st.spinner("Publishing..."):
                            api_call(
                                "POST",
                                "/pr/action",
                                json={
                                    "repo": review_repo,
                                    "pr_number": review_pr,
                                    "body": edited_body,
                                    "action": "comment" if decision == "COMMENT" else (
                                        "approve" if decision == "APPROVE" else "reject"
                                    )
                                },
                            )
                        st.success("Published successfully!")
                        # Hack to hide editor
                        st.session_state.review_result["posted_url"] = "published"
                        st.rerun()
                    except Exception as e:
                        st.error(f"Publish failed: {e}")
        else:
            # Read-only view
            st.text_area("Review Body", value=result["body"], height=300, disabled=True)
        
        if result.get("posted_url"):
            st.markdown(f"**Posted to GitHub:** [View Review]({result['posted_url']})")

        # Checks section
        if result.get("checks"):
            st.subheader("🧪 Local Checks")
            for check in result["checks"]:
                status = "✅ PASS" if check["ok"] else "❌ FAIL"
                st.write(f"{status} - {check['name']}")
                if not check["ok"]:
                    st.code(check["output"])

st.markdown("---")
st.caption("Built with Streamlit, FastAPI, and MCP")


if __name__ == "__main__":
    # This is executed when running: streamlit run app.py
    pass
