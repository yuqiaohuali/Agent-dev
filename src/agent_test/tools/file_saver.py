import base64
import os
import json
import pickle
from pathlib import Path

from typing import Optional, Sequence, Any, Tuple

from langchain.agents import create_agent
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver, CheckpointTuple, CheckpointMetadata, ChannelVersions
from langgraph_sdk.schema import Checkpoint

from agent_test.tools.common import com_llm, file_tools


class FileSaver(BaseCheckpointSaver[str]):
    def __init__(self, base_path: str = "D:/AiCode/ProAgent/agent_test/src/agent_test/tools/.temp/checkpoint"):
        super().__init__()
        self.base_path = base_path

        os.makedirs(self.base_path, exist_ok=True)

    def _get_checkpoint_path(self, thread_id, checkpoint_id):
        dir_path = os.path.join(self.base_path, thread_id)
        os.makedirs(dir_path, exist_ok=True)
        file_path = os.path.join(dir_path, checkpoint_id + ".json")
        return file_path

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        """Fetch a checkpoint tuple using the given configuration.
        Args:
            config (RunnableConfig): Configuration specifying which checkpoint to retrieve.

        Returns:
              Optional[CheckpointTuple]: The requested checkpoint tuple, or None if not found.

        """
        # 1. 找到正确的checkpoint文件路径
        thread_id = config["configurable"]["thread_id"]
        # checkpoint_id = config["configurable"].get("checkpoint_id")

        # 2. 读取checkpoint文件内容
        dir_path = os.path.join(self.base_path, thread_id)
        checkpoint_files = list(Path(dir_path).glob("*.json"))
        checkpoint_files.sort(key=lambda x:x.stem, reverse=True)
        if len(checkpoint_files) > 0:
            latest_checkpoint = checkpoint_files[0]
            checkpoint_id = latest_checkpoint.stem
            checkpoint_file_path = self._get_checkpoint_path(thread_id, checkpoint_id)

            # 3. 对文件内容进行反序列化
            with open(checkpoint_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            checkpoint = self._deserialize_checkpoint(data["checkpoint"])
            metadata = self._deserialize_checkpoint(data["metadata"])

            # 4. 返回checkpoint对象
            return CheckpointTuple(
                config={
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_id": checkpoint_id,
                    }
                },
                checkpoint=checkpoint,
                metadata=metadata,
            )
        else:
            return None

    def _serialize_checkpoint(self, data) -> str:
        pickled = pickle.dumps(data)
        return base64.b64encode(pickled).decode("utf-8")

    def _deserialize_checkpoint(self, data_str: str):
        pickled = base64.b64decode(data_str.encode("utf-8"))
        return pickle.loads(pickled)

    def put(
            self,
            config: RunnableConfig,
            checkpoint: Checkpoint,
            metadata: CheckpointMetadata,
            new_versions: ChannelVersions
    ) -> RunnableConfig:
        """Store a checkpoint with its configuration and metadata

        Args:
            config: Configuration for the checkpoint.
            checkpoint: The checkpoint to store.
            metadata: Additional metadata for the checkpoint.
            new_versions: New channel versions as of this write.

        Returns:
            RunnableConfig: Updated configuration after storing the checkpoint.
        """
        # 1. 生成存储的 JSON 文件路径
        thread_id = config["configurable"]["thread_id"]
        checkpoint_id = checkpoint["id"]

        checkpoint_path = self._get_checkpoint_path(thread_id, checkpoint_id)

        # # 注意：因为 checkpoint 里可能有 UUID 等复杂对象，加上 default=str 可以强制转为字符串防止报错
        # with open(checkpoint_path, "w", encoding="utf-8") as f:
        #     json.dump({
        #         "thread_id": thread_id,
        #         "checkpoint_id": checkpoint_id,
        #         "checkpoint": checkpoint,
        #         "metadata": metadata,
        #         "new_versions": new_versions
        #     }, f, ensure_ascii=False, indent=2, default=str)

        # 2. 将 Checkpoint 进行序列化
        checkpoint_data = {
            "checkpoint": self._serialize_checkpoint(checkpoint),
            "metadata": self._serialize_checkpoint(metadata),
        }

        # 3. 将 Checkpoint 存储到文件系统
        with open(checkpoint_path, "w", encoding="utf-8") as f:
            json.dump(checkpoint_data, f, ensure_ascii=False, indent=2, default=str)

        # 4. 生成返回值
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[Tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        """Store intermediate writes linked to a checkpoint.

        Args:
            config:  Configuration of the related checkpoint.
            writes: List of writes to store.
            task_id: Identifier for the task creating the writes.
            task_path: Path of the task creating the writes.
        """
        # print("put_writes")
        pass

    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        return self.get_tuple(config)

    async def aput(
            self,
            config: RunnableConfig,
            checkpoint: Checkpoint,
            metadata: CheckpointMetadata,
            new_versions: ChannelVersions
    ) -> RunnableConfig:
        return self.put(config, checkpoint, metadata, new_versions)

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[Tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        self.put_writes(config, writes, task_id, task_path)

if __name__ == "__main__":
    saver = FileSaver()

    agent = create_agent(
        model=com_llm,
        tools=file_tools,
        checkpointer=saver,
        debug=False
    )

    config = RunnableConfig(configurable={"thread_id": 2})

    while True:
        user_input = input("用户：")

        if user_input.lower() == "exit":
            break

        res = agent.invoke(
            input={"messages": [("user", user_input)]},
            config=config
        )

        print("=" * 60)
        print("助理：", res["messages"][-1].content)
        print("=" * 60)
