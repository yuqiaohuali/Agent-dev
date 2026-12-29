import os
from typing import Annotated

from docutils import examples
from pydantic import Field
from mcp.server.fastmcp import FastMCP

from agent_test.mcp.rag.rag_tools import create_client, retrieve_index, upload_rag_file_to_bailian, \
    add_document_to_index, get_index_job_status
from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP(log_level="WARNING")

@mcp.tool(name="query_rag", description="从百炼平台查询知识库信息")
def query_rag_from_bailian(query: Annotated[str, Field(description="访问知识库查询的内容", examples=["终端的操作规范"])]) -> str:
    """
    MCP 工具：query_rag。

    根据用户的问题查询百炼知识库，将命中的知识片段拼接成一个字符串返回，
    供大模型作为回答问题的上下文。

    注意：这里写死了要查询的索引 ID，切换知识库时需要修改 index_id。
    """
    workspace_id = os.getenv("WORKSPACE_ID")
    bailian_client = create_client()
    index_id = 'w2g3a76ioz'
    rag = retrieve_index(bailian_client, workspace_id, index_id, query)

    result = ""

    # 把命中的每个知识片段用分隔线拼接到一起
    for data in rag.body.data.nodes:
        result += f"""{data.text}
---"""

    return result


@mcp.tool(name="upload_local_file_to_bailian_rag", description="将本地的知识文件上传到百炼平台知识库")
def upload_rag_to_bailian(file_path: Annotated[str, Field(description="本地知识文件的路径，需要传入绝对路径", examples=["D:/AiCode/ProAgent/agent_test/src/agent_test/mcp/rag/powershell.txt"])]):
    bailian_client = create_client()
    workspace_id = os.getenv("WORKSPACE_ID")
    category_id = "cate_1939138174564f8593a6e9272ea7caf2_18025810"
    index_id = 'w2g3a76ioz'

    file_id = upload_rag_file_to_bailian(bailian_client, workspace_id, category_id, file_path)

    return add_document_to_index(bailian_client, workspace_id, index_id, file_id)

@mcp.tool(name="query_balian_rag_job_status", description="查询上传到百炼知识库中的知识文件的处理状态")
def query_balian_rag_job_status(job_id: str):
    bailian_client = create_client()
    workspace_id = os.getenv("WORKSPACE_ID")
    index_id = 'w2g3a76ioz'

    job_status = get_index_job_status(bailian_client, workspace_id, index_id, job_id)
    return job_status.body.data


if __name__ == '__main__':
    mcp.run(transport="stdio")

    # rag_file_path = "D:/AiCode/ProAgent/agent_test/src/agent_test/mcp/rag/powershell.txt"
    # res = upload_rag_to_bailian(rag_file_path)
    # print(res)
    #
    # rag_job_id = "7ecec93a24264a58ad7aed6bcbce5c0e"
    # rag_job_status = query_balian_rag_job_status(rag_job_id)
    # print(rag_job_status)