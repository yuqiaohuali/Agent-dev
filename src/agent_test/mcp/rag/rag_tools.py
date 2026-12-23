import os
from typing import Annotated

import alibabacloud_bailian20231229.client as bailian
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_bailian20231229 import models as bailian_models
from alibabacloud_tea_util import models as utils_models
from mcp.server.fastmcp import FastMCP

from dotenv import load_dotenv
from pydantic import Field

load_dotenv()

mcp = FastMCP(log_level="WARNING")

ACCESS_KEY_ID = os.getenv("ACCESS_KEY_ID")
ACCESS_KEY_SECRET = os.getenv("ACCESS_KEY_SECRET")
WORKSPACE_ID = os.getenv("WORKSPACE_ID")

def create_client() -> bailian.Client:
    config = open_api_models.Config(
        access_key_id=ACCESS_KEY_ID,
        access_key_secret=ACCESS_KEY_SECRET,
    )
    config.endpoint = 'bailian.cn-beijing.aliyuncs.com'
    return bailian.Client(config)

def retrieve_index(client, workspace_id, index_id, query):
    retrieve_request = bailian_models.RetrieveRequest(
        index_id=index_id,
        query=query,
    )
    runtime = utils_models.RuntimeOptions()
    return client.retrieve_with_options(
        workspace_id,
        retrieve_request,
        {},
        runtime
    )

@mcp.tool(name="query_rag", description="从百炼平台查询知识库信息")
def query_rag_from_bailian(query: Annotated[str, Field(description="访问知识库查询的内容", examples=["终端的操作规范"])]) -> str:
    bailian_client = create_client()
    workspace_id = WORKSPACE_ID
    index_id = '7dnd2wq4nv'
    rag = retrieve_index(bailian_client, workspace_id, index_id, query)

    result = ""

    for data in rag.body.data.nodes:
        result += f"""{data.text}
        ---"""
    return result



if __name__ == '__main__':
    mcp.run(transport="stdio")
    # bailian_client = create_client()
    # print(bailian_client)
    # workspace_id = WORKSPACE_ID
    # index_id = '7dnd2wq4nv'
    # rag = retrieve_index(bailian_client, workspace_id, index_id, "终端操作规范")


    # print(rag.body.data.nodes[0].text)

