"""
MCP Server Entry Point

Run with: python -m melting.mcp_server
Or via CLI: melting-mcp (after pip install -e .)

For production, run as SSE server behind nginx/cloudflare:
    melting-mcp --transport sse --host 0.0.0.0 --port 8080
"""

import argparse
import warnings

# Suppress Pydantic deprecation warnings
warnings.filterwarnings("ignore", category=DeprecationWarning, module="pydantic")

from melting.mcp_server.server import mcp  # noqa: E402


def main():
    """Run the MCP server."""
    parser = argparse.ArgumentParser(description="Melting MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse"],
        default="sse",
        help="Transport mode (default: sse)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port for SSE transport (default: 8080)",
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",  # noqa: S104
        help="Host for SSE transport (default: 0.0.0.0)",
    )

    args = parser.parse_args()

    if args.transport == "sse":
        # Run as HTTP/SSE server (production mode)
        mcp.run(transport="sse", host=args.host, port=args.port)
    else:
        # Stdio mode (for local dev/testing only)
        mcp.run()


if __name__ == "__main__":
    main()
