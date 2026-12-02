"""Dispatch MCP tools through their registered in-process servers."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool

from agent.mcp.server import InProcessMCPServer, MCPServer
from utils.log_utils import log

__all__ = ["MCPClient"]


class MCPClient:
    """Look up, bind and execute tools across a set of named servers."""

    def __init__(self):
        self._servers: dict[str, InProcessMCPServer] = {}
        self._tool_to_server: dict[str, str] = {}

    def add_server(self, server: InProcessMCPServer) -> None:
        name = server.config.name
        self._servers[name] = server
        tools = server.list_tools()
        for entry in tools:
            tool = entry["name"]
            previous = self._tool_to_server.get(tool)
            if previous is not None:
                log.warning("Tool '{}' moved from server '{}' to '{}'", tool, previous, name)
            self._tool_to_server[tool] = name
        log.info("MCPClient: added server '{}' ({} tools)", name, len(tools))

    def remove_server(self, server_name: str) -> None:
        server = self._servers.get(server_name)
        if server is not None:
            for tool in server.list_tools():
                self._tool_to_server.pop(tool["name"], None)
            del self._servers[server_name]
            log.info("MCPClient: removed server '{}'", server_name)

    def get_server(self, server_name: str) -> InProcessMCPServer | None:
        return self._servers.get(server_name)

    def list_servers(self) -> list[str]:
        return list(self._servers)

    def get_tool(self, name: str) -> dict[str, Any] | None:
        owner = self._tool_to_server.get(name)
        server = self._servers.get(owner) if owner is not None else None
        if server is None:
            return None
        return next((tool for tool in server.list_tools() if tool["name"] == name), None)

    async def _call(self, server_name, tool_name, arguments, error_label):
        server = self._servers.get(server_name)
        if server is None:
            raise KeyError(f"Server '{server_name}' not found")
        result = await server.call_tool(tool_name, arguments)
        if not result.success:
            raise RuntimeError(f"{error_label} failed: {result.error}")
        return result.result

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Execute a tool on its indexed owner."""
        server_name = self._tool_to_server.get(tool_name)
        if server_name is None:
            raise KeyError(f"Tool '{tool_name}' not found in any MCP server")
        return await self._call(server_name, tool_name, arguments, f"Tool '{tool_name}'")

    async def call_tool_on_server(
        self, server_name: str, tool_name: str, arguments: dict[str, Any]
    ) -> Any:
        """Execute on the explicitly selected server, even when another server shadows the name."""
        label = f"Tool '{tool_name}' on server '{server_name}'"
        return await self._call(server_name, tool_name, arguments, label)

    def get_all_tools_as_langchain(self) -> list[BaseTool]:
        return [tool for name in self._servers for tool in self.get_server_tools_as_langchain(name)]

    def get_server_tools_as_langchain(self, server_name: str) -> list[BaseTool]:
        server = self._servers.get(server_name)
        return server.get_tools_as_langchain() if isinstance(server, MCPServer) else []

    def list_all_tools(self) -> list[dict[str, Any]]:
        return [tool for server in self._servers.values() for tool in server.list_tools()]
