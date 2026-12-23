from pathlib import Path
from langchain_core.tools import tool


def create_file_tools(root_dir: str | Path) -> list:
    """创建一组被 root_dir 约束的文件读写工具。"""
    root = Path(root_dir).resolve()

    root.mkdir(parents=True, exist_ok=True)

    def _resolve(file_path: str) -> Path:
        path = (root / file_path).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"路径越界：'{file_path}' 不在允许的目录 {root} 内，请使用相对路径")
        return path

    @tool
    def read_file(file_path: str) -> str:
        """读取 root_dir 下指定文件的内容。file_path 使用相对 root_dir 的路径。"""
        try:
            path = _resolve(file_path)
        except ValueError as e:
            return f"错误：{e}"
        if not path.exists():
            return f"错误：文件 '{file_path}' 不存在。"
        return path.read_text(encoding="utf-8")

    @tool
    def write_file(file_path: str, text: str) -> str:
        """把文本写入 root_dir 下的指定文件，覆盖或新建，父目录会自动创建。file_path 使用相对 root_dir 的路径。"""
        try:
            path = _resolve(file_path)
        except ValueError as e:
            return f"错误：{e}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return f"已写入 {path}"

    @tool
    def list_directory(dir_path: str = ".") -> str:
        """列出 root_dir 下某个目录的内容，子目录以 / 结尾。dir_path 使用相对 root_dir 的路径，默认列出根目录。"""
        try:
            path = _resolve(dir_path)
        except ValueError as e:
            return f"错误：{e}"

        # 👇 核心修复 2：增加容错判断，防止目录不存在时程序崩溃
        if not path.exists():
            return f"错误：目录 '{dir_path}' 不存在。"
        if not path.is_dir():
            return f"错误：'{dir_path}' 是一个文件，不是目录。"

        try:
            entries = [p.name + "/" if p.is_dir() else p.name for p in sorted(path.iterdir())]
            return "\n".join(entries) if entries else "(空目录)"
        except PermissionError:
            return f"错误：没有权限访问目录 '{dir_path}'。"

    return [read_file, write_file, list_directory]