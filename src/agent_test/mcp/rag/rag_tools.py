import os
import sys
from typing import Annotated

import hashlib

import alibabacloud_bailian20231229.client as bailian
import requests
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_bailian20231229 import models as bailian_models
from alibabacloud_tea_util import models as utils_models
from mcp.server.fastmcp import FastMCP

from dotenv import load_dotenv
from pydantic import Field

load_dotenv()

mcp = FastMCP(log_level="WARNING")

# 百炼业务空间 ID，所有百炼接口调用都需要通过它定位所属的工作空间
WORKSPACE_ID = os.getenv("WORKSPACE_ID")


def create_client() -> bailian.Client:
    """
    创建百炼 SDK 客户端。

    从环境变量（.env）读取 ACCESS_KEY_ID / ACCESS_KEY_SECRET 完成鉴权，
    并将接口地址固定为北京区域的百炼 OpenAPI 网关。

    返回:
        bailian.Client: 已配置好鉴权信息与 endpoint 的百炼客户端
    """
    config = open_api_models.Config(
        access_key_id=os.getenv("ACCESS_KEY_ID"),
        access_key_secret=os.getenv("ACCESS_KEY_SECRET"),
    )
    config.endpoint = 'bailian.cn-beijing.aliyuncs.com'
    return bailian.Client(config)

def retrieve_index(client, workspace_id, index_id, query):
    """
    在指定知识索引中按自然语言问题检索相关的文本切片。

    参数:
        client: 百炼客户端
        workspace_id: 业务空间 ID
        index_id: 知识索引 ID（注意不是文档 ID）
        query: 用户查询语句

    返回:
        RetrieveResponse: 检索响应对象，其中 rag.body.data.nodes 为命中的切片列表，
        每个节点可以通过 data.text 取出文本内容
    """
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
    """
    MCP 工具：query_rag。

    根据用户的问题查询百炼知识库，将命中的知识片段拼接成一个字符串返回，
    供大模型作为回答问题的上下文。

    注意：这里写死了要查询的索引 ID，切换知识库时需要修改 index_id。
    """
    bailian_client = create_client()
    index_id = '7dnd2wq4nv'
    rag = retrieve_index(bailian_client, WORKSPACE_ID, index_id, query)

    result = ""

    # 把命中的每个知识片段用分隔线拼接到一起
    for data in rag.body.data.nodes:
        result += f"""{data.text}
        ---"""
    return result



def calculate_md5(file_path: str) -> str:
    """
    计算文件的 MD5 哈希值。

    参数:
        file_path (str): 文件路径。

    返回:
        str: 文件的 MD5 哈希值。
    """
    hash_md5 = hashlib.md5()
    # 分块读取文件，避免一次性把大文件读入内存
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def get_file_info(file_path):
    """
    获取指定文件的名称、MD5哈希值和大小。

    参数:
        file_path (str): 文件的完整路径。

    返回:
        tuple: (file_name, file_md5, file_size)
            - file_name: 文件名
            - file_md5: 文件内容的 MD5（十六进制字符串）
            - file_size: 文件大小（字节数）
    """
    # 获取文件名
    file_name = os.path.basename(file_path)
    # 获取文件大小（字节）
    file_size = os.path.getsize(file_path)
    # 计算MD5哈希值
    file_md5 = calculate_md5(file_path)
    return file_name, file_md5, file_size

def apply_rag_lease(client, category_id, file_name, file_md5, file_size, workspace_id):
    """
    向百炼申请文件上传租约（ApplyFileUploadLease）。

    申请成功后会返回一个租约信息，其中包含：
        - FileUploadLeaseId: 租约 ID，后续调用 AddFile 建立文件记录时需要用到
        - Param.Url: OSS 预签名上传地址
        - Param.Headers: 上传时必须要携带的请求头
        - Param.Method: 上传使用的 HTTP 方法（PUT）

    参数:
        client: 百炼客户端
        category_id: 数据中心分类 ID
        file_name: 文件名
        file_md5: 文件内容的 MD5（十六进制字符串）
        file_size: 文件大小（字节数），必须是数字类型
        workspace_id: 业务空间 ID

    返回:
        ApplyFileUploadLeaseResponse: 租约响应对象
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()
    request = bailian_models.ApplyFileUploadLeaseRequest(
        file_name=file_name,
        md_5=file_md5,
        size_in_bytes=file_size,
    )
    # SDK 参数顺序：category_id 在前，workspace_id 在后
    return client.apply_file_upload_lease_with_options(category_id, workspace_id, request, headers, runtime)

def apply_lease_by_file_path(client, category_id, workspace_id, file_path):
    """
    根据本地文件路径自动读取文件信息并申请上传租约的便捷封装。

    参数:
        client: 百炼客户端
        category_id: 数据中心分类 ID
        workspace_id: 业务空间 ID
        file_path: 本地文件路径

    返回:
        ApplyFileUploadLeaseResponse: 租约响应对象
    """
    file_name, file_md5, file_size = get_file_info(file_path)
    return apply_rag_lease(client, category_id, file_name, file_md5, file_size, workspace_id)

def upload_file_to_bailian(upload_url, headers, file_path):
    """
    把本地文件上传到租约返回的 OSS 预签名地址。

    必须使用租约返回的 headers（包含 Content-Type 和 X-bailian-extra）
    以及 PUT 方法上传；如果自行改成 POST 或 application/octet-stream，
    文件不会被正确识别，后续 AddFile 会报 DataCenter.AccessFileFailed。

    参数:
        upload_url: 租约返回的预签名上传 URL
        headers: 租约返回的上传请求头
        file_path: 本地文件路径
    """
    with open(file_path, "rb") as f:
        file_content = f.read()

    response = requests.put(upload_url, data=file_content, headers=headers)
    response.raise_for_status()

def add_file_to_bailian_category(client, lease_id, parser, category_id, workspace_id):
    """
    将已经上传到临时存储的文件导入百炼数据中心指定分类（AddFile）。

    参数:
        client: 百炼客户端
        lease_id: 上一步申请租约得到的 FileUploadLeaseId
        parser: 文档解析器名称，例如 "DASHSCOPE_DOCMIND"
        category_id: 数据中心分类 ID
        workspace_id: 业务空间 ID

    返回:
        AddFileResponse: 导入响应，其中 body.data.file_id 为百炼数据中心的文件 ID
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()

    request = bailian_models.AddFileRequest(
        lease_id=lease_id,
        parser=parser,
        category_id=category_id,
    )
    return client.add_file_with_options(workspace_id, request, headers, runtime)

def describe_file(client, workspace_id, file_id):
    """
    查询百炼数据中心中某个文件的状态和解析进度（DescribeFile）。

    参数:
        client: 百炼客户端
        workspace_id: 业务空间 ID
        file_id: AddFile 返回的文件 ID

    返回:
        DescribeFileResponse: 文件状态响应
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()

    return client.describe_file_with_options(workspace_id, file_id, headers, runtime)

def upload_rag_file_to_bailian(client, workspace_id, category_id, file_path):
    """
    上传文件到百炼数据中心，并添加到指定分类

    完整流程：
        1. 申请文件上传租约，获取上传地址、请求头和租约 ID
        2. 按租约要求把文件上传到 OSS 预签名地址
        3. 调用 AddFile 把文件导入百炼数据中心指定分类，得到 file_id
        4. 调用 DescribeFile 查询文件状态和解析进度

    参数：
        client: 百炼客户端
        workspace_id: 业务空间ID
        category_id: 分类ID
        file_path: 文件路径

    返回：
        str: 导入后得到的文件 ID（file_id）
    """
    # 这些日志输出到 stderr，避免作为 MCP stdio server 运行时污染 stdout 的 JSON-RPC 数据
    print("=" * 100, file=sys.stderr)
    # 1. 申请文件租约
    lease = apply_lease_by_file_path(client, category_id, workspace_id, file_path)
    headers = lease.body.data.param.headers
    lease_id = lease.body.data.file_upload_lease_id
    upload_url = lease.body.data.param.url
    print("-" * 60, file=sys.stderr)
    print("文件租约申请成功", file=sys.stderr)
    print("headers: ", headers, file=sys.stderr)
    print("lease_id: ", lease_id, file=sys.stderr)
    print("upload_url: ", upload_url, file=sys.stderr)
    print("-" * 60, file=sys.stderr)

    # 2. 上传文件到百炼数据中心（实际是上传到租约给出的 OSS 地址）
    upload_file_to_bailian(upload_url, headers, file_path)

    # 3. 将文件添加到指定分类，建立数据中心的文件记录
    add_file_response = add_file_to_bailian_category(client, lease_id, "DASHSCOPE_DOCMIND", category_id, WORKSPACE_ID)
    file_id = add_file_response.body.data.file_id
    print("-" * 60, file=sys.stderr)
    print("文件分类添加成功", file=sys.stderr)
    print("file_id: ", file_id, file=sys.stderr)
    print("-" * 60, file=sys.stderr)
    print(file=sys.stderr)

    # 4. 获取文件上传的状态（可从中查看解析状态等信息）
    describe_file_response = describe_file(client, workspace_id, file_id)
    print("-" * 60, file=sys.stderr)
    print("获取文件状态成功", file=sys.stderr)
    print("describe_file_response: ", describe_file_response.body, file=sys.stderr)
    print("-" * 60, file=sys.stderr)
    print(file=sys.stderr)
    print("=" * 100, file=sys.stderr)
    return file_id

def create_index(client, workspace_id, name, file_id, structure_type='unstructured', source_type='DATA_CENTER_FILE', sink_type='BUILT_IN'):
    """
    创建知识索引（CreateIndex），将数据中心里的文件绑定到一个可检索的知识库。

    参数:
        client: 百炼客户端
        workspace_id: 业务空间 ID
        name: 索引名称
        file_id: 已导入百炼数据中心的文件 ID
        structure_type: 文档切分方式，unstructured 表示非结构化文档自动切分
        source_type: 数据来源类型，DATA_CENTER_FILE 表示来自数据中心文件
        sink_type: 向量存储类型，BUILT_IN 表示使用百炼内置向量库

    返回:
        CreateIndexResponse: 创建响应，其中 body.data.id 为新建的索引 ID
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()

    request = bailian_models.CreateIndexRequest(
        structure_type=structure_type,
        source_type=source_type,
        sink_type=sink_type,
        name=name,
        document_ids=[file_id],
    )

    return client.create_index_with_options(workspace_id, request, headers, runtime)

def submit_index(client, workspace_id, index_id):
    """
    提交索引任务（SubmitIndexJob），对索引绑定的文档进行解析、切分和向量化。

    参数:
        client: 百炼客户端
        workspace_id: 业务空间 ID
        index_id: 索引 ID

    返回:
        SubmitIndexJobResponse: 提交响应，其中 body.data.id 为任务 ID，可用于查询进度
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()
    submit_index_job_request = bailian_models.SubmitIndexJobRequest(index_id=index_id)

    return client.submit_index_job_with_options(workspace_id, submit_index_job_request, headers, runtime)

def get_index_job_status(client, workspace_id, index_id, job_id):
    """
    查询索引任务的执行状态（GetIndexJobStatus）。

    参数:
        client: 百炼客户端
        workspace_id: 业务空间 ID
        index_id: 索引 ID
        job_id: submit_index 返回的任务 ID

    返回:
        GetIndexJobStatusResponse: 任务状态响应，包含任务进度及各文档的处理结果
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()

    get_index_job_status_request = bailian_models.GetIndexJobStatusRequest(
        index_id=index_id,
        job_id=job_id,
    )
    return client.get_index_job_status_with_options(workspace_id, get_index_job_status_request, headers, runtime)

# 查询知识库的信息
def list_indices(client, workspace_id):
    """
    分页查询当前业务空间下的所有知识索引（ListIndices）。

    参数:
        client: 百炼客户端
        workspace_id: 业务空间 ID（注意不是索引 ID）

    返回:
        ListIndicesResponse: 查询响应，body.data.indices 为索引列表，
        每个索引包含 Id、Name、DocumentIds、EmbeddingModelName 等信息
    """
    headers = {}
    runtime = utils_models.RuntimeOptions()
    list_indices_request = bailian_models.ListIndicesRequest(page_number="1", page_size="100")

    return client.list_indices_with_options(workspace_id, list_indices_request, headers, runtime)

def submit_index_add_documents_job(client, workspace_id, index_id, file_id, source_type='DATA_CENTER_FILE'):
    headers = {}
    runtime = utils_models.RuntimeOptions()
    submit_index_add_documents_job_request = bailian_models.SubmitIndexAddDocumentsJobRequest(
        index_id=index_id,
        document_ids=[file_id],
        source_type=source_type,
    )

    return client.submit_index_add_documents_job_with_options(workspace_id, submit_index_add_documents_job_request, headers, runtime)

def add_document_to_index(client, workspace_id, index_id, file_id):
    headers = {}
    runtime = utils_models.RuntimeOptions()

    job_response = submit_index_add_documents_job(client, workspace_id, index_id, file_id)
    job_id = job_response.body.data.id
    job_status = get_index_job_status(client, workspace_id, index_id, job_id)
    return job_status.body.data

if __name__ == '__main__':
    # 本地调试代码：
    # 直接运行本文件时执行下面的测试；作为 MCP server 被 agent 启动时需取消 mcp.run 的注释
    mcp.run(transport="stdio")
    # bailian_client = create_client()
    # print(bailian_client)
    # workspace_id = WORKSPACE_ID
    # index_id = '7dnd2wq4nv'
    # rag = retrieve_index(bailian_client, workspace_id, index_id, "终端操作规范")
    # print(rag.body.data.nodes[0].text)

    # rag_file_path = "D:/AiCode/ProAgent/agent_test/src/agent_test/mcp/rag/powershell.txt"
    # category_id = "cate_1939138174564f8593a6e9272ea7caf2_18025810"

    # upload_rag_file_to_bailian(bailian_client, WORKSPACE_ID, category_id, rag_file_path)

    # create_index_response = create_index(bailian_client, WORKSPACE_ID, "智能体控制的知识库", 'file_1baa4398187548d19a4fac0032255f57_18025810')
    # print(create_index_response)

    # rag_index_id = 'w2g3a76ioz'

    # job_response = submit_index(bailian_client, WORKSPACE_ID, rag_index_id)
    # job_id = job_response.body.data.id
    # print(job_id)

    # rag_job_id = 'f906806d155e4a91ade944a60e477b45'
    # job_status = get_index_job_status(bailian_client, WORKSPACE_ID, rag_index_id, rag_job_id)
    # print(job_status.body.data)

    # list_indices_response = list_indices(bailian_client, WORKSPACE_ID)
    # print(list_indices_response)

    # rag_file_id = 'file_fe08af926f314c61b738a695f72908ac_18025810'

    # response = submit_index_add_documents_job(bailian_client, WORKSPACE_ID, rag_index_id, rag_file_id)
    # print(response)

    # rag_job_id = '5d6d79cc301544ae86119303c55e3f51'
    # job_status = get_index_job_status(bailian_client, WORKSPACE_ID, rag_index_id, rag_job_id)
    # print(job_status.body.data)