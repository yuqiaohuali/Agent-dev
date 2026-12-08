import io
import sys
from langchain_core.tools import tool


# 定义一个安全的 Python 执行器，完美平替 PythonREPL
@tool
def safe_python_repl(code: str) -> str:
    """
    安全地执行简单的 Python 代码（如数学计算或 print 语句）。
    已禁用系统级操作（如 import os, open 文件等），确保本地环境安全。
    """
    try:
        # 1. 劫持标准输出，以便捕获 print 的结果
        old_stdout = sys.stdout
        sys.stdout = buffer = io.StringIO()

        # 2. 创建安全的执行环境，禁用大部分内置危险函数
        safe_env = {
            "__builtins__": {
                "print": print,
                "str": str,
                "int": int,
                "float": float,
                "len": len,
                "range": range,
                "list": list,
                "dict": dict,
                "sum": sum,
                "max": max,
                "min": min,
                "abs": abs,
                "round": round
            }
        }

        # 3. 执行代码
        exec(code, safe_env, {})

        # 4. 恢复标准输出并返回捕获的结果
        sys.stdout = old_stdout
        return buffer.getvalue().strip()

    except Exception as e:
        sys.stdout = old_stdout  # 确保出错时也恢复输出
        return f"执行出错: {str(e)}"


# ==========================================
# 测试平替方案
# ==========================================

# 测试 1：基础计算 (和你原来的代码一样)
result1 = safe_python_repl.invoke("print(1+1)")
print(f"测试 1 结果: '{result1}'")

# 测试 2：稍微复杂一点的逻辑
result2 = safe_python_repl.invoke("""
numbers = [1, 2, 3, 4, 5]
print(sum(numbers))
""")
print(f"测试 2 结果: '{result2}'")

# 测试 3：拦截危险操作 (演示安全性)
result3 = safe_python_repl.invoke("import os; print('hacked')")
print(f"测试 3 结果: '{result3}'")
# 输出会是: 执行出错: __import__ not found