"""MCP server with three DevOps tools (Linux). The agent starts it itself."""
import shutil
import socket

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("DevOps Server", log_level="WARNING")


@mcp.tool()
def memory_usage() -> str:
    """Return total and available RAM in MB."""
    with open("/proc/meminfo") as f:
        info = dict(line.split(":", 1) for line in f)
    mb = lambda key: int(info[key].split()[0]) // 1024
    return f"Total RAM: {mb('MemTotal')} MB, Available: {mb('MemAvailable')} MB"


@mcp.tool()
def disk_usage(path: str = "/") -> str:
    """Return total, used and free disk space in GB for a path."""
    total, used, free = shutil.disk_usage(path)
    gb = 1024 ** 3
    return (f"{path}: total {total // gb} GB, used {used // gb} GB ({used * 100 // total}% used), "
            f"free {free // gb} GB")


@mcp.tool()
def check_port(host: str = "localhost", port: int = 80) -> str:
    """Check whether a TCP port is open on a host."""
    try:
        with socket.create_connection((host, port), timeout=2):
            return f"Port {port} on {host} is OPEN"
    except OSError:
        return f"Port {port} on {host} is CLOSED"


if __name__ == "__main__":
    mcp.run()
