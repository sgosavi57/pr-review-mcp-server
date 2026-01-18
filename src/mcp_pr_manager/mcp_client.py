from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MCPClientConfig:
    """Configuration for connecting to an MCP server.
    
    Supports both stdio and HTTP transports for proper MCP demonstration.
    """
    server_command: list[str] | None = None  # For stdio transport
    server_url: str | None = None  # For HTTP transport (fallback)
    github_token: str | None = None


class MCPClient:
    """MCP client supporting both stdio and HTTP transports.
    
    For proper MCP demonstration, this client can:
    1. Run GitHub MCP server as subprocess with stdio transport (recommended)
    2. Fall back to HTTP if available
    
    This demonstrates the actual MCP protocol rather than just GitHub API calls.
    """

    def __init__(self, config: MCPClientConfig) -> None:
        self._config = config
        self._server_process: subprocess.Popen | None = None
        self._tools: list[dict[str, Any]] = []
        
    async def connect(self) -> bool:
        """Initialize connection to MCP server."""
        if self._config.server_command:
            return await self._connect_stdio()
        elif self._config.server_url:
            return self._connect_http()
        return False
    
    async def _connect_stdio(self) -> bool:
        """Connect to MCP server via stdio transport."""
        try:
            # Set up environment with GitHub token
            env = dict(sys.modules['os'].environ)
            if self._config.github_token:
                token = self._config.github_token
                # Different GitHub tools expect different env var names.
                env['GITHUB_TOKEN'] = token
                env['GH_TOKEN'] = token
                env['GITHUB_PERSONAL_ACCESS_TOKEN'] = token
                # Ensure Path is preserved for finding node/npx
                if 'PATH' not in env and 'Path' in sys.modules['os'].environ:
                    env['PATH'] = sys.modules['os'].environ['Path']
                
            # Start the MCP server process
            self._server_process = subprocess.Popen(
                self._config.server_command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace',  # Replace invalid characters instead of failing
                env=env
            )
            
            # Send initialize request
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "clientInfo": {
                        "name": "mcp-pr-manager",
                        "version": "1.0.0"
                    }
                }
            }
            
            self._send_request(init_request)
            response = self._receive_response()
            
            if response and response.get("result"):
                # Send initialized notification
                initialized_notification = {
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized"
                }
                self._send_request(initialized_notification)
                
                # List available tools to see what the server actually supports
                tools_request = {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/list"
                }
                self._send_request(tools_request)
                tools_response = self._receive_response()
                if tools_response:
                    self._tools = tools_response.get("result", {}).get("tools", [])
                    print(f"Available MCP tools: {[t.get('name') for t in self._tools]}")

                    # Optional detailed logging for debugging tool schemas
                    if sys.modules["os"].environ.get("DEBUG_MCP") in {"1", "true", "TRUE", "yes", "YES"}:
                        interesting = {
                            "list_pull_requests",
                            "get_pull_request",
                            "get_pull_request_files",
                            "create_pull_request_review",
                        }
                        for t in self._tools:
                            if t.get("name") in interesting:
                                print(f"\n🔍 MCP tool schema for {t.get('name')}:\n{json.dumps(t, indent=2)}\n")
                
                return True
                
        except Exception as e:
            print(f"Failed to connect to MCP server via stdio: {e}")
            if self._server_process:
                self._server_process.terminate()
                self._server_process = None
        
        return False
    
    def _connect_http(self) -> bool:
        """Connect to MCP server via HTTP transport (fallback)."""
        # This is the original HTTP-based approach
        return True
    
    def _send_request(self, request: dict) -> None:
        """Send JSON-RPC request to stdio MCP server."""
        if not self._server_process or not self._server_process.stdin:
            raise RuntimeError("MCP server not connected")
            
        request_json = json.dumps(request) + "\n"
        self._server_process.stdin.write(request_json)
        self._server_process.stdin.flush()
    
    def _receive_response(self) -> dict | None:
        """Receive JSON-RPC response from stdio MCP server."""
        if not self._server_process or not self._server_process.stdout:
            raise RuntimeError("MCP server not connected")
            
        try:
            line = self._server_process.stdout.readline().strip()
            if line:
                return json.loads(line)
        except (json.JSONDecodeError, Exception) as e:
            print(f"Failed to parse MCP response: {e}")
        
        return None

    def call_tool(self, tool_name: str, arguments: dict) -> dict:
        """Call MCP tool using the proper protocol."""
        if self._server_process:
            return self._call_tool_stdio(tool_name, arguments)
        else:
            return self._call_tool_http(tool_name, arguments)
    
    def _call_tool_stdio(self, tool_name: str, arguments: dict) -> dict:
        """Call MCP tool via stdio transport."""
        try:
            debug = sys.modules["os"].environ.get("DEBUG_MCP") in {"1", "true", "TRUE", "yes", "YES"}

            # Convert tool name to MCP GitHub server format
            mcp_tool_map = {
                "github_list_pulls": "list_pull_requests",
                "github_get_pull": "get_pull_request", 
                "github_create_review": "create_pull_request_review",
                "list_pull_requests": "list_pull_requests"
            }
            
            actual_tool_name = mcp_tool_map.get(tool_name, tool_name)
            
            # Special handling for PRs - GitHub MCP expects owner and repo separately
            if tool_name in ["github_list_pulls", "list_pull_requests"]:
                if "repository" in arguments:
                    repo = arguments["repository"]
                    parts = repo.split("/")
                    if len(parts) == 2:
                        new_args = {
                            "owner": parts[0],
                            "repo": parts[1],
                            "state": arguments.get("state", "open")
                        }
                        if debug:
                            print(f"📝 Converted list_pull_requests args: {arguments} -> {new_args}")
                        arguments = new_args
            
            # Handle get_pull_request
            if tool_name in ["github_get_pull", "get_pull_request"]:
                if "repository" in arguments:
                    repo = arguments["repository"]
                    parts = repo.split("/")
                    if len(parts) == 2:
                        new_args = {
                            "owner": parts[0],
                            "repo": parts[1],
                            "pull_number": arguments.get("pull_number")
                        }
                        if debug:
                            print(f"📝 Converted get_pull_request args: {arguments} -> {new_args}")
                        arguments = new_args

            # Handle get_pull_request_files
            if tool_name in ["get_pull_request_files"]:
                if "repository" in arguments:
                    repo = arguments["repository"]
                    parts = repo.split("/")
                    if len(parts) == 2:
                        new_args = {
                            "owner": parts[0],
                            "repo": parts[1],
                            "pull_number": arguments.get("pull_number"),
                        }
                        if debug:
                            print(f"📝 Converted get_pull_request_files args: {arguments} -> {new_args}")
                        arguments = new_args
            
            if debug:
                print(f"🔧 Calling MCP tool: {actual_tool_name} with args: {arguments}")
            
            tool_request = {
                "jsonrpc": "2.0",
                "id": self._get_next_id(),
                "method": "tools/call",
                "params": {
                    "name": actual_tool_name,
                    "arguments": arguments
                }
            }
            
            self._send_request(tool_request)
            response = self._receive_response()
            
            if response and "result" in response:
                return {"result": response["result"].get("content", [])}
            elif response and "error" in response:
                print(f"MCP tool error: {response['error']}")
                return {"error": response["error"]}
            
        except Exception as e:
            print(f"Failed to call MCP tool {tool_name}: {e}")
        
        return {"result": []}
    
    def _call_tool_http(self, tool_name: str, payload: dict) -> dict:
        """Call MCP tool via HTTP transport (original fallback)."""
        import httpx
        
        if not self._config.server_url:
            return {"result": []}
            
        base = self._config.server_url.rstrip("/")
        try:
            with httpx.Client(timeout=30.0) as client:
                r = client.post(f"{base}/tools/{tool_name}", json=payload)
                if r.status_code == 404:
                    r = client.post(f"{base}/tool", json={"tool": tool_name, "payload": payload})

                r.raise_for_status()
                data = r.json()

            if isinstance(data, dict):
                data.setdefault("tool", tool_name)
                data.setdefault("payload", payload)
                return data
            return {"tool": tool_name, "payload": payload, "result": data}
        except Exception as e:
            print(f"HTTP MCP call failed: {e}")
            return {"result": []}
    
    def _get_next_id(self) -> int:
        """Get next request ID for JSON-RPC."""
        if not hasattr(self, "_request_id"):
            self._request_id = 1
        else:
            self._request_id += 1
        return self._request_id
    
    async def disconnect(self) -> None:
        """Clean up MCP server connection."""
        if self._server_process:
            try:
                self._server_process.terminate()
                self._server_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._server_process.kill()
            finally:
                self._server_process = None
