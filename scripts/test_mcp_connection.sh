#!/bin/bash
# Test MCP Server Connection
#
# Verifies that the MCP server is responding and can execute tools.
# Run this after starting the dev server with --mcp-dev flag.
#
# Usage:
#   ./scripts/test_mcp_connection.sh              # Test localhost:8000
#   ./scripts/test_mcp_connection.sh <base_url>   # Test custom URL

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

BASE_URL="${1:-http://localhost:8000}"
MCP_URL="$BASE_URL/mcp"

echo "Testing MCP server at $MCP_URL"
echo ""

# Test 1: Check if server is running
echo -n "1. Server health check... "
if curl -sf "$BASE_URL/health" > /dev/null 2>&1; then
    echo -e "${GREEN}OK${NC}"
else
    echo -e "${RED}FAILED${NC}"
    echo "   Server is not responding at $BASE_URL"
    echo "   Start it with: ./scripts/run_dev_server.sh --mcp-dev"
    exit 1
fi

# Test 2: Check MCP endpoint responds
# Note: Streamable HTTP requires Accept header with both application/json and text/event-stream
# Response is SSE format with session ID in headers
echo -n "2. MCP endpoint check... "
INIT_RESPONSE=$(curl -si -X POST "$MCP_URL" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json, text/event-stream" \
    -d '{"jsonrpc": "2.0", "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0"}}, "id": 1}' 2>&1) || true

# Extract session ID from response headers
SESSION_ID=$(echo "$INIT_RESPONSE" | grep -i "mcp-session-id:" | tr -d '\r' | awk '{print $2}')

if echo "$INIT_RESPONSE" | grep -q '"result"'; then
    echo -e "${GREEN}OK${NC}"
elif echo "$INIT_RESPONSE" | grep -q '"error"'; then
    ERROR=$(echo "$INIT_RESPONSE" | grep -o '"message":"[^"]*"' | head -1)
    echo -e "${YELLOW}WARN${NC} - $ERROR"
else
    echo -e "${RED}FAILED${NC}"
    echo "   MCP endpoint not responding correctly"
    echo "   Response: $INIT_RESPONSE"
    exit 1
fi

# Test 3: List available tools
echo -n "3. List MCP tools... "
TOOLS_RESPONSE=$(curl -s -X POST "$MCP_URL" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json, text/event-stream" \
    -H "Mcp-Session-Id: $SESSION_ID" \
    -d '{"jsonrpc": "2.0", "method": "tools/list", "id": 2}' 2>&1) || true

if echo "$TOOLS_RESPONSE" | grep -q '"tools"'; then
    TOOL_COUNT=$(echo "$TOOLS_RESPONSE" | grep -o '"name":' | wc -l | tr -d ' ')
    echo -e "${GREEN}OK${NC} ($TOOL_COUNT tools available)"
else
    echo -e "${YELLOW}WARN${NC} - Could not list tools"
    echo "   Response: $TOOLS_RESPONSE"
fi

# Test 4: Call get_user_profile (requires MCP_USER_ID with valid user)
echo -n "4. Call get_user_profile... "
PROFILE_RESPONSE=$(curl -s -X POST "$MCP_URL" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json, text/event-stream" \
    -H "Mcp-Session-Id: $SESSION_ID" \
    -d '{"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "get_user_profile", "arguments": {}}, "id": 3}' 2>&1) || true

if echo "$PROFILE_RESPONSE" | grep -q '"isError":true'; then
    # Tool executed but returned an error (auth/user issue)
    ERROR_MSG=$(echo "$PROFILE_RESPONSE" | grep -o '"text":"[^"]*"' | head -1 | cut -d'"' -f4)
    if echo "$ERROR_MSG" | grep -qi "user context\|not authenticated"; then
        echo -e "${YELLOW}WARN${NC} - $ERROR_MSG"
        echo "   The MCP protocol works, but user auth is missing."
        echo "   Start server with: ./scripts/run_dev_server.sh --mcp-dev"
        echo "   Use a valid user ID: MCP_USER_ID=<your-user-id> ./scripts/run_dev_server.sh --mcp-dev"
    else
        echo -e "${YELLOW}WARN${NC} - $ERROR_MSG"
    fi
elif echo "$PROFILE_RESPONSE" | grep -q '"result"'; then
    echo -e "${GREEN}OK${NC}"
    # Pretty print the result if jq is available
    if command -v jq &> /dev/null; then
        # Extract JSON from SSE format (data: {...})
        JSON_DATA=$(echo "$PROFILE_RESPONSE" | grep "^data:" | sed 's/^data: //')
        PROFILE_TEXT=$(echo "$JSON_DATA" | jq -r '.result.structuredContent // .result.content[0].text' 2>/dev/null)
        if [ -n "$PROFILE_TEXT" ] && [ "$PROFILE_TEXT" != "null" ]; then
            echo "   Profile:"
            echo "$PROFILE_TEXT" | jq -r 'to_entries | .[:5] | .[] | "   \(.key): \(.value)"' 2>/dev/null || echo "   $PROFILE_TEXT" | head -c 200
        fi
    fi
elif echo "$PROFILE_RESPONSE" | grep -q '"error"'; then
    ERROR=$(echo "$PROFILE_RESPONSE" | grep -o '"message":"[^"]*"' | head -1 | cut -d'"' -f4)
    echo -e "${YELLOW}WARN${NC} - $ERROR"
else
    echo -e "${RED}FAILED${NC}"
    echo "   Response: $PROFILE_RESPONSE"
fi

echo ""
echo -e "${GREEN}MCP connection test complete!${NC}"
echo ""
echo "Next steps:"
echo "  1. Configure Claude Desktop: docs/mcp_local_testing.md"
echo "  2. Add to claude_desktop_config.json:"
echo "     {\"mcpServers\": {\"melting\": {\"type\": \"http\", \"url\": \"$MCP_URL\"}}}"
