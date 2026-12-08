from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Math Tools")

# 使用装饰器
@mcp.tool()
def add(a : int, b : int) -> int:
    """Add two numbers"""
    return a + b

@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two numbers"""
    return a * b

if __name__ == "__main__":
    print(add(1, 2))
    mcp.run(transport="stdio")