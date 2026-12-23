"""Talk to Epic's Unreal MCP server (UE 5.8+, plugin "Unreal MCP") from host scripts.

The server runs inside an open Unreal Editor at http://127.0.0.1:8000/mcp (Streamable HTTP).
Top-level tools are only list_toolsets, describe_toolsets, describe_tools and call_tool; everything
else is a toolset tool reached through call_tool. Setup: machine-setup.md › Unreal Engine.
"""
import json
import urllib.request

SERVER_URL = "http://127.0.0.1:8000/mcp"
PYTHON_TOOLSET = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"


class UnrealMcp:
    """One MCP session with the running editor."""

    def __init__(self, url=SERVER_URL):
        self.url = url
        self.session_id = None
        self.next_id = 1
        self._request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                     "clientInfo": {"name": "bc-archviz", "version": "1"}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _post(self, body):
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        request = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=900) as response:
            self.session_id = response.headers.get("Mcp-Session-Id") or self.session_id
            text = response.read().decode()
        if text.lstrip().startswith(("event:", "data:")):  # server-sent events framing
            text = "\n".join(line[5:] for line in text.splitlines() if line.startswith("data:"))
        return json.loads(text) if text.strip() else {}

    def _request(self, method, params):
        reply = self._post({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        self.next_id += 1
        if "error" in reply:
            raise RuntimeError(f"{method}: {reply['error']}")
        return reply["result"]

    def call(self, toolset, tool, arguments):
        """Call a toolset tool; return its returnValue (parsed when it is JSON). Raises on a tool error."""
        result = self._request("tools/call", {"name": "call_tool", "arguments": {
            "toolset_name": toolset, "tool_name": tool, "arguments": arguments}})
        text = result["content"][0]["text"] if result.get("content") else ""
        if result.get("isError"):
            raise RuntimeError(f"{toolset}.{tool}: {text}")
        value = (result.get("structuredContent") or {}).get("returnValue", text)
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return value

    def run_python(self, source):
        """Run Python source in the editor's interpreter (game thread); return its result string."""
        return self.call(PYTHON_TOOLSET, "execute_python", {"script": {"content": source, "language": "Python"}})
