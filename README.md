# lsyzwm_master_sdk
LSYZWM Master - 分布式任务管理系统主节点 SDK

## 安装与升级

```bash
python -m pip install --upgrade lsyzwm-master-sdk
```

支持 Python 3.8 及以上版本。RPC 客户端通过 Master 读写任务和管理调度作业。直连 ZooKeeper 时使用 `MasterZooClient`。

## RPC 密钥

管理员在 Master 控制台的「系统设置 → API 密钥」中创建密钥。把完整密钥安全注入调用方的环境变量，避免写入代码、URL 和日志。

```python
import os
from lsyzwm_master_sdk import MasterRpcClient

client = MasterRpcClient(
    "https://zwm.example.com/rpc",
    default_who="stock",
    api_key=os.environ["ZWM_RPC_API_KEY"],
)
# 用已有任务做只读验证，替换为现场的 Worker 名称、实例编号和任务 ID。
result = client.get_worker_instance_task("inventory", 1, "task_001")
print(result.code, result.message)
```

示例使用 HTTPS 代理地址，请替换为实际 RPC 地址。每个有效密钥均可调用全部 RPC 方法。`default_who` 用于记录业务操作人，不参与鉴权。

SDK 会在每次 XML-RPC 请求的 `X-API-Key` 头中携带密钥，原有方法参数保持不变。服务端未开启鉴权时可以省略 `api_key`。HTTP 401 表示密钥缺失、无效或已禁用，503 表示服务暂不可用。密钥轮换时先创建新密钥，更新所有客户端并确认调用成功后再禁用旧密钥。直连 ZooKeeper 的客户端仍使用 ZooKeeper 的权限机制。
