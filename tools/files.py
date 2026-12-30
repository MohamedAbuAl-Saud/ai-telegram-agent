from pathlib import Path

from tools.base import Tool

READ_PARAMETERS = {
    "type": "object",
    "properties": {"path": {"type": "string", "description": "Path relative to the agent workspace."}},
    "required": ["path"],
}

WRITE_PARAMETERS = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "Path relative to the agent workspace."},
        "content": {"type": "string", "description": "Full text to write."},
    },
    "required": ["path", "content"],
}

MAX_READ = 8000


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative_path):
        candidate = (self.root / str(relative_path)).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError("path escapes the workspace")
        return candidate

    def read(self, relative_path):
        target = self.resolve(relative_path)
        if not target.is_file():
            raise ValueError(f"no such file: {relative_path}")
        return target.read_text(encoding="utf-8")[:MAX_READ]

    def write(self, relative_path, content):
        target = self.resolve(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"wrote {len(content)} characters to {relative_path}"

    def listing(self):
        return sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*") if path.is_file())


def build(workspace_dir):
    workspace = Workspace(workspace_dir)
    read_tool = Tool(
        name="read_file",
        description="Read a UTF-8 text file from the agent workspace.",
        parameters=READ_PARAMETERS,
        handler=lambda arguments: workspace.read(arguments.get("path", "")),
    )
    write_tool = Tool(
        name="write_file",
        description="Write a UTF-8 text file inside the agent workspace.",
        parameters=WRITE_PARAMETERS,
        handler=lambda arguments: workspace.write(arguments.get("path", ""), arguments.get("content", "")),
    )
    return [read_tool, write_tool]
