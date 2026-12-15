"""Stdio MCP server: local machine health tools (Linux)."""
import shutil

from fastmcp import FastMCP

mcp = FastMCP("System Server")


@mcp.tool()
def memory_usage() -> str:
    """Return total and available RAM in MB."""
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            key, value = line.split(":", 1)
            info[key] = int(value.split()[0]) // 1024
    return f"Total RAM: {info['MemTotal']} MB, Available: {info['MemAvailable']} MB"


@mcp.tool()
def system_uptime() -> str:
    """Return how long this machine has been running."""
    with open("/proc/uptime") as f:
        seconds = int(float(f.read().split()[0]))
    hours, rest = divmod(seconds, 3600)
    return f"Up for {hours}h {rest // 60}m"


@mcp.tool()
def disk_usage(path: str = "/") -> str:
    """Return total, used and free disk space in GB for a path."""
    total, used, free = shutil.disk_usage(path)
    gb = 1024 ** 3
    return f"{path}: total {total // gb} GB, used {used // gb} GB, free {free // gb} GB"


if __name__ == "__main__":
    mcp.run()
