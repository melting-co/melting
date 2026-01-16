# MCP Server TODOs

## Future Middleware

### Rate Limiting
- Add per-user rate limiting for MCP tool calls
- Prevent abuse even with valid API keys
- Consider: requests per minute, requests per day

### Metrics
- Track tool usage counts per user
- Track tool execution times (p50, p95, p99)
- Integrate with existing api_usage tracking or create new mcp_usage table
