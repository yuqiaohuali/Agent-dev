import pickle
from pathlib import Path
from typing import Any, Optional, Sequence

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    ChannelVersions,
)
from pydantic import json


class FileSaver(BaseCheckpointSaver[str]):

    def __init__(
            self,
            *,
            base_path: str = "/Users/sam/llm/.temp/code_agent/checkpoint",
    ) -> None:
        super().__init__()
        self.base_path = Path(base_path)

        # 确保基础目录存在
        self.base_path.mkdir(parents=True, exist_ok=True)

    def put(
            self,
            config: RunnableConfig,
            checkpoint: Checkpoint,
            metadata: CheckpointMetadata,
            new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Store a checkpoint with its configuration and metadata.

            Args:
                config: Configuration for the checkpoint.
                checkpoint: The checkpoint to store.
                metadata: Additional metadata for the checkpoint.
                new_versions: New channel versions as of this write.

            Returns:
                RunnableConfig: Updated configuration after storing the checkpoint.
            """

        thread_id = config["configurable"]["thread_id"]
        checkpoint_id = checkpoint["id"]

        checkpoint_path = self._get_checkpoint_path(thread_id, checkpoint_id)
        checkpoint_data = {
            "checkpoint": self._serialize_data(checkpoint),
            "metadata": self._serialize_data(metadata),
        }

        with open(checkpoint_path, 'w', encoding='utf-8') as f:
            json.dump(checkpoint_data, f, ensure_ascii=False, indent=2)

            return {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_id": checkpoint_id,
                }
            }

    def _get_checkpoint_path(self, thread_id: str, checkpoint_id: str) -> Path:
        """获取 checkpoint 文件路径"""
        return self.base_path / f"{thread_id}_{checkpoint_id}.json"

    def _serialize_data(obj: Any) -> str:
        """序列化数据为 JSON 可存储的格式"""
        try:
            import base64
            pickled = pickle.dumps(obj)
            return base64.b64encode(pickled).decode('ascii')
        except Exception as e:
            print(f"序列化失败: {e}")
            return None

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        """获取 checkpoint tuple"""
        thread_id: str = config["configurable"]["thread_id"]
        checkpoint_id: str = config["configurable"].get("checkpoint_id", "")

        if not checkpoint_id:
            # 如果没有指定 checkpoint_id，尝试找到最新的
            pattern = f"{thread_id}_*.json"
            checkpoint_files = list(self.base_path.glob(pattern))
            if not checkpoint_files:
                return None

                # 找到最新的 checkpoint 文件
                checkpoint_files.sort(key=lambda x: x.stem, reverse=True)
            latest_file = checkpoint_files[0]
            checkpoint_id = latest_file.stem[len(thread_id) + 1:]

            checkpoint_path = self._get_checkpoint_path(thread_id, checkpoint_id)
        if not checkpoint_path.exists():
            return None

        try:
            # 读取 checkpoint 数据
            with open(checkpoint_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 反序列化数据
            checkpoint = self._serialize_data(data["checkpoint"])
            metadata = self._deserialize_data(data["metadata"])

            if checkpoint is None or metadata is None:
                return None

            return CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_id": checkpoint_id,
                    }
                },
                checkpoint=checkpoint,
                metadata=metadata,
                pending_writes=[],
                parent_config=None,
            )

        except Exception as e:
            print(f"读取 checkpoint 失败: {checkpoint_path}, 错误: {e}")
            return None

    def get_next_version(self, current: Optional[str], channel: Any) -> str:
        """生成下一个版本号"""
        if current is None:
            current_v = 0
        elif isinstance(current, int):
            current_v = current
        else:
            try:
                current_v = int(str(current).split(".")[0])
            except (ValueError, IndexError):
                current_v = 0

        next_v = current_v + 1
        import random
        next_h = random.random()
        return f"{next_v:032}.{next_h:016}"

    def put_writes(
            self,
            config: RunnableConfig,
            writes: Sequence[tuple[str, Any]],
            task_id: str,
            task_path: str = "",
    ) -> None:
        pass

    # 异步方法实现
    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        """异步获取 checkpoint tuple"""
        return self.get_tuple(config)

        async def aput(
                self,
                config: RunnableConfig,
                checkpoint: Checkpoint,
                metadata: CheckpointMetadata,
                new_versions: ChannelVersions,
        ) -> RunnableConfig:
            """异步保存 checkpoint"""
            return self.put(config, checkpoint, metadata, new_versions)

    async def aput_writes(
            self,
            config: RunnableConfig,
            writes: Sequence[tuple[str, Any]],
            task_id: str,
            task_path: str = "",
    ) -> None:
        """异步保存 writes"""
        return self.put_writes(config, writes, task_id, task_path)