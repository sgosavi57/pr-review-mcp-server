"""Test script to verify PR listing and retrieval via MCP."""
import asyncio
import os
import sys

# Add src to path
sys.path.insert(0, "D:\\MCP\\src")

from mcp_pr_manager.backend.mcp_service import MCPService
from mcp_pr_manager.config import AppConfig


async def test_pr_listing():
    """Test listing PRs for sgosavi57/angular-mfe-workspace."""
    print("=" * 60)
    print("Testing PR Listing via MCP")
    print("=" * 60)
    
    # Set GitHub token from env or placeholder
    if 'GITHUB_TOKEN' not in os.environ:
        print("⚠️ GITHUB_TOKEN not found in environment")
    
    # Create config and service
    config = AppConfig()
    service = MCPService(config)
    
    try:
        # Connect to MCP server
        print("\n1️⃣ Connecting to GitHub MCP server...")
        await service.connect()
        print("✅ Connected successfully\n")
        
        # First test with a known public repo with PRs
        print("🧪 Testing with a public repo (microsoft/vscode) first...")
        test_repo = "microsoft/vscode"
        try:
            test_prs = await service.list_pull_requests(test_repo)
            print(f"✅ Test succeeded - found {len(test_prs)} PRs in {test_repo}\n")
        except Exception as e:
            print(f"❌ Test failed: {e}\n")
        
        # Now test the target repository
        repo = "sgosavi57/angular-mfe-workspace"
        print(f"2️⃣ Listing open PRs for {repo}...")
        prs = await service.list_pull_requests(repo)
        
        if prs:
            print(f"✅ Found {len(prs)} open PR(s):\n")
            for pr in prs:
                print(f"   PR #{pr.get('number')}: {pr.get('title')}")
                print(f"   URL: {pr.get('html_url')}")
                print(f"   State: {pr.get('state')}")
                print(f"   Author: {pr.get('author')}")
                print()
        else:
            print("❌ No PRs found\n")
        
        # Test getting specific PR #2
        pr_number = 2
        print(f"3️⃣ Getting details for PR #{pr_number}...")
        try:
            pr_data = await service.get_pull_request(repo, pr_number)
            print(f"✅ Successfully retrieved PR #{pr_number}")
            print(f"   Title: {pr_data.get('title', 'N/A')}")
            print(f"   Number: {pr_data.get('number', 'N/A')}")
            print(f"   Files changed: {len(pr_data.get('files', []))}")
            print()
        except Exception as e:
            print(f"❌ Failed to get PR details: {e}\n")
        
        # Disconnect
        print("4️⃣ Disconnecting...")
        await service.disconnect()
        print("✅ Disconnected\n")
        
        print("=" * 60)
        if prs and len(prs) > 0:
            print("✅ TEST PASSED: PR listing works correctly!")
        else:
            print("❌ TEST FAILED: No PRs were found")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Error during test: {e}")
        import traceback
        traceback.print_exc()
        await service.disconnect()


if __name__ == "__main__":
    asyncio.run(test_pr_listing())
