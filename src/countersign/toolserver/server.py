"""Serve one incident's toolbox over MCP. The agent process gets this connection and nothing else.

python -m countersign.toolserver.server incident.json pipeline/ warehouse.duckdb workspace/
"""

from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

from mcp.server import MCPServer

from ..contracts import Incident
from .toolbox import Toolbox, ToolError


def build_server(box: Toolbox) -> MCPServer:
    server = MCPServer("countersign-tools")
    for name in Toolbox.NAMES:
        method = getattr(box, name)

        @functools.wraps(method)
        def tool(*args, _method=method, **kwargs) -> str:
            try:
                return _method(*args, **kwargs)
            except ToolError as e:
                return f"ERROR: {e}"

        server.tool()(tool)
    return server


def main() -> None:
    incident, pipeline, warehouse, workspace = map(Path, sys.argv[1:5])
    box = Toolbox(Incident.from_dict(json.loads(incident.read_text())), pipeline, warehouse, workspace)
    build_server(box).run(transport="stdio")


if __name__ == "__main__":
    main()
