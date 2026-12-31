"""Lifecycle helper for the mounted remote MCP application."""
from contextlib import asynccontextmanager

from api.mcp_server import mcp


@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield
