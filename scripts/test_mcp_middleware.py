#!/usr/bin/env python3
"""
Test script for MCP middleware (error handling and rate limiting).

Usage:
    source venv/bin/activate
    python scripts/test_mcp_middleware.py [--test error|rate|all] [--url URL]

Requires server running with MCP_USER_ID set for dev mode.
"""

import argparse
import asyncio
import json
import time

import httpx


class MCPClient:
    """MCP client that handles session initialization."""

    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session_id = None
        self.request_id = 0

    def _next_id(self) -> int:
        self.request_id += 1
        return self.request_id

    def _headers(self) -> dict:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        return headers

    async def initialize(self, client: httpx.AsyncClient) -> dict:
        """Send initialize request and extract session ID from response header."""
        payload = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0.0"},
            },
            "id": self._next_id(),
        }

        response = await client.post(
            f"{self.base_url}/mcp",
            json=payload,
            headers=self._headers(),
        )

        print(f"   Status: {response.status_code}")
        print(f"   Headers: {dict(response.headers)}")
        print(f"   Body: {response.text[:500]}")

        # Extract session ID from response header
        self.session_id = response.headers.get("Mcp-Session-Id")

        # Response is SSE stream, extract JSON from data lines
        text = response.text.strip()
        for line in text.split("\n"):
            if line.startswith("data:"):
                json_str = line[5:].strip()
                if json_str:
                    return json.loads(json_str)
        # Fallback: try parsing as plain JSON
        if text and not text.startswith("event:"):
            return json.loads(text)
        return {}

    async def call_tool(self, client: httpx.AsyncClient, tool_name: str, arguments: dict = None) -> dict:
        """Call an MCP tool."""
        payload = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments or {},
            },
            "id": self._next_id(),
        }

        response = await client.post(
            f"{self.base_url}/mcp",
            json=payload,
            headers=self._headers(),
        )

        # Parse SSE response
        text = response.text.strip()
        for line in text.split("\n"):
            if line.startswith("data:"):
                json_str = line[5:].strip()
                if json_str:
                    return json.loads(json_str)
        # Fallback: try parsing as plain JSON
        if text and not text.startswith("event:"):
            return json.loads(text)
        return {"error": {"code": -1, "message": f"Empty response: {text[:100]}"}}


def _extract_error_text(result: dict) -> str | None:
    """Extract error text from MCP result (handles both formats)."""
    # JSON-RPC error format
    if "error" in result:
        return result["error"]["message"]
    # Tool error format (isError=true)
    if "result" in result and "isError" in result["result"] and result["result"]["isError"]:
        content = result["result"]["content"]
        if content and "text" in content[0]:
            return content[0]["text"]
    return None


async def test_error_handling(base_url: str):
    """Test exception handling middleware with different exception types."""
    print("\n" + "=" * 60)
    print("TEST: Error Handling Middleware")
    print("=" * 60)

    mcp = MCPClient(base_url)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Initialize session first
        print("\nInitializing MCP session...")
        init_result = await mcp.initialize(client)
        print(f"   Session ID: {mcp.session_id}")
        if not mcp.session_id:
            print(f"   ✗ Failed to initialize: {init_result}")
            return

        # Test 1: ValidationException - should show user-friendly message
        print("\n1. Testing ValidationException...")
        print("   Expected: User sees the validation message")
        result = await mcp.call_tool(client, "_test_exception", {"exception_type": "validation"})
        error_text = _extract_error_text(result)
        if error_text:
            print(f"   Error text: {error_text}")
            if "validation error message" in error_text.lower():
                print("   ✓ ValidationException message passed through!")
            else:
                print("   ? Got error but message may be masked")
        else:
            print("   ✗ Expected error but got success")

        # Test 2: SystemOperationException - should show GENERIC message
        print("\n2. Testing SystemOperationException...")
        print("   Expected: User sees generic message (no internal details)")
        result = await mcp.call_tool(client, "_test_exception", {"exception_type": "system"})
        error_text = _extract_error_text(result)
        if error_text:
            print(f"   Error text: {error_text}")
            # Should NOT contain internal details
            if "db error" in error_text.lower() or "connection refused" in error_text.lower() or "10.0.0.1" in error_text:
                print("   ✗ SECURITY ISSUE: Internal details leaked!")
            elif "system error" in error_text.lower():
                print("   ✓ SystemOperationException shows generic message!")
            else:
                print("   ? Unexpected message format")
        else:
            print("   ✗ Expected error but got success")

        # Test 3: ExternalServiceAuthException - should show service-specific message
        print("\n3. Testing ExternalServiceAuthException...")
        print("   Expected: User sees 'Gmail authentication expired. Please reconnect in Settings.'")
        result = await mcp.call_tool(client, "_test_exception", {"exception_type": "external_auth"})
        error_text = _extract_error_text(result)
        if error_text:
            print(f"   Error text: {error_text}")
            # Should NOT contain internal details like "refresh token revoked"
            if "refresh token" in error_text.lower() or "revoked" in error_text.lower():
                print("   ✗ SECURITY ISSUE: Internal details leaked!")
            elif "gmail" in error_text.lower() and "reconnect" in error_text.lower():
                print("   ✓ ExternalServiceAuthException shows actionable message!")
            else:
                print("   ? Unexpected message format")
        else:
            print("   ✗ Expected error but got success")

        # Test 4: Unexpected exception - should show GENERIC message
        print("\n4. Testing unexpected exception (RuntimeError)...")
        print("   Expected: User sees generic message (no internal details)")
        result = await mcp.call_tool(client, "_test_exception", {"exception_type": "unexpected"})
        error_text = _extract_error_text(result)
        if error_text:
            print(f"   Error text: {error_text}")
            if "sensitive details" in error_text.lower():
                print("   ✗ SECURITY ISSUE: Internal details leaked!")
            elif "unexpected error" in error_text.lower():
                print("   ✓ Unexpected exception shows generic message!")
            else:
                print("   ? Unexpected message format")
        else:
            print("   ✗ Expected error but got success")

        # Test 5: Success case
        print("\n5. Testing success case...")
        result = await mcp.call_tool(client, "_test_exception", {"exception_type": "success"})
        if "result" in result and not result["result"].get("isError"):
            print("   ✓ Success case works!")
        else:
            print(f"   ✗ Unexpected result: {result}")

        # Test 6: Non-existent tool
        print("\n6. Testing non-existent tool...")
        result = await mcp.call_tool(client, "this_tool_does_not_exist", {})
        if "error" in result:
            print("   ✓ Non-existent tool returned error as expected")


async def test_rate_limiting(base_url: str):
    """Send 30 rapid requests to verify rate limiting kicks in after burst capacity."""
    print("\n" + "=" * 60)
    print("TEST: Rate Limiting Middleware")
    print("=" * 60)
    print("Config: 10 req/sec, burst capacity 20")
    print("Sending 30 rapid requests...")

    mcp = MCPClient(base_url)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Initialize session first
        print("\nInitializing MCP session...")
        await mcp.initialize(client)
        if not mcp.session_id:
            print("   ✗ Failed to initialize session")
            return

        results = {"success": 0, "rate_limited": 0, "other_error": 0}
        errors_detail = []
        start_time = time.time()

        # Fire 30 requests as fast as possible
        tasks = []
        for i in range(30):
            tasks.append(mcp.call_tool(client, "get_user_profile", {}))

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        elapsed = time.time() - start_time
        print(f"   Completed in {elapsed:.2f}s")

        for i, resp in enumerate(responses):
            if not isinstance(resp, dict):
                print(f"   Request {i+1}: Exception - {type(resp).__name__}: {resp}")
                results["other_error"] += 1
                continue

            # Check for JSON-RPC error format
            if "error" in resp:
                error_obj = resp["error"]
                error_code = error_obj["code"] if "code" in error_obj else 0
                error_msg = error_obj["message"] if "message" in error_obj else ""
                # Rate limit errors use code -32000 or contain "rate" in message
                if error_code == -32000 or "rate" in error_msg.lower() or "limit" in error_msg.lower():
                    results["rate_limited"] += 1
                else:
                    errors_detail.append(f"Request {i+1}: code={error_code}, msg={error_msg[:80]}")
                    results["other_error"] += 1
            # Check for tool result with isError=true (MCP tool errors)
            elif "result" in resp and "isError" in resp["result"] and resp["result"]["isError"]:
                content_list = resp["result"]["content"] if "content" in resp["result"] else [{}]
                first_content = content_list[0] if content_list else {}
                error_text = first_content["text"] if "text" in first_content else ""
                if "rate" in error_text.lower() or "limit" in error_text.lower():
                    results["rate_limited"] += 1
                else:
                    errors_detail.append(f"Request {i+1}: ToolError: {error_text[:80]}")
                    results["other_error"] += 1
            elif "result" in resp:
                results["success"] += 1
            else:
                print(f"   Request {i+1}: Unknown response format: {list(resp.keys())}")
                results["other_error"] += 1

        print(f"\n   Results:")
        print(f"   - Successful: {results['success']}")
        print(f"   - Rate limited: {results['rate_limited']}")
        print(f"   - Other errors: {results['other_error']}")

        if errors_detail:
            print(f"\n   Error details (first 5):")
            for err in errors_detail[:5]:
                print(f"     {err}")

        if results["rate_limited"] > 0:
            print("\n   ✓ Rate limiting is working!")
        elif results["success"] == 30:
            print("\n   ✗ All 30 requests succeeded - rate limiting NOT working")
            print("   Check logs/server.log for [MCP Rate Limit] entries")
        else:
            print("\n   ? Inconclusive - check server logs")


async def main():
    parser = argparse.ArgumentParser(description="Test MCP middleware")
    parser.add_argument("--test", choices=["error", "rate", "all"], default="all", help="Which test to run")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the server")
    args = parser.parse_args()

    print(f"Testing MCP middleware at {args.url}")
    print("Make sure the server is running with MCP_USER_ID env var set for dev mode")

    if args.test in ("error", "all"):
        await test_error_handling(args.url)

    if args.test in ("rate", "all"):
        await test_rate_limiting(args.url)

    print("\n" + "=" * 60)
    print("Check logs/server.log for [MCP] entries:")
    print("  grep '\\[MCP\\]' logs/server.log | tail -30")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
