"""HTTP MCP server: network/host tools plus a runbook resource.

Start it in its own terminal before running agent.py:
    python3 ops_server.py
"""
import platform
import socket

from fastmcp import FastMCP

mcp = FastMCP("Ops Server")


@mcp.tool()
def check_port(host: str = "localhost", port: int = 80) -> str:
    """Check whether a TCP port is open on a host."""
    try:
        with socket.create_connection((host, port), timeout=2):
            return f"Port {port} on {host} is OPEN"
    except OSError:
        return f"Port {port} on {host} is CLOSED"


@mcp.tool()
def host_info() -> str:
    """Return the hostname and operating system."""
    return f"Host: {socket.gethostname()}, OS: {platform.system()} {platform.release()}"


@mcp.resource("devops://runbook")
def runbook() -> str:
    """Basic troubleshooting runbook."""
    return """Runbook:
- High memory: check memory_usage, then look for leaking processes.
- Disk above 80%: check disk_usage and clean logs.
- Service unreachable: check_port first, then the service logs.
"""


if __name__ == "__main__":
    print("Starting Ops MCP Server...")
    mcp.run(transport="http", host="127.0.0.1", port=8000)
