import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent.models import ToolCall
from tools import clock, fetch_page, files
from tools.registry import ToolRegistry


def test_current_time_returns_a_stamp():
    stamp = clock.current_time({"timezone": "Africa/Cairo"})
    assert "EET" in stamp or "EEST" in stamp


def test_current_time_rejects_unknown_zone():
    with pytest.raises(ValueError):
        clock.current_time({"timezone": "Mars/Olympus"})


def test_workspace_write_and_read(tmp_path):
    tools = files.build(tmp_path / "files")
    registry = ToolRegistry(tools)
    write = registry.execute(ToolCall(name="write_file", arguments={"path": "note.txt", "content": "hello"}, call_id="1"))
    read = registry.execute(ToolCall(name="read_file", arguments={"path": "note.txt"}, call_id="2"))
    assert write.ok is True
    assert read.content == "hello"


def test_workspace_blocks_path_escape(tmp_path):
    workspace = files.Workspace(tmp_path / "files")
    with pytest.raises(ValueError):
        workspace.resolve("../outside.txt")


def test_registry_reports_handler_exceptions(tmp_path):
    registry = ToolRegistry(files.build(tmp_path / "files"))
    result = registry.execute(ToolCall(name="read_file", arguments={"path": "missing.txt"}, call_id="1"))
    assert result.ok is False
    assert "no such file" in result.content


def test_fetch_page_extracts_text():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"<html><head><style>body{color:red}</style></head><body><h1>Title</h1><script>var x=1;</script><p>Hello world</p></body></html>"
            self.send_response(200)
            self.send_header("content-type", "text/html; charset=utf-8")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/page"
        output = fetch_page.fetch_page({"url": url})
        assert "Hello world" in output
        assert "var x" not in output
        assert "color:red" not in output
    finally:
        server.shutdown()
        server.server_close()


def test_fetch_page_rejects_non_http_urls():
    with pytest.raises(ValueError):
        fetch_page.fetch_page({"url": "file:///etc/passwd"})


def test_web_search_without_key_raises():
    from tools import web_search

    with pytest.raises(ValueError):
        web_search.web_search({"query": "anything"}, api_key="")


def test_registry_serialises_dict_results():
    from tools.base import Tool

    registry = ToolRegistry(
        [Tool(name="dict_tool", description="returns a dict", parameters={}, handler=lambda arguments: {"a": 1})]
    )
    result = registry.execute(ToolCall(name="dict_tool", arguments={}, call_id="1"))
    assert json.loads(result.content) == {"a": 1}
