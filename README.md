# LSYZWM Master Python SDK

使用 `MasterRpcClient` 提交和查询任务、管理调度作业。开发 Worker 时，可通过 `MasterZooClient` 直连 ZooKeeper，注册实例、监听任务和读写缓存。

## 安装

需要 Python 3.8 或更高版本。

```bash
python -m pip install -U lsyzwm-master-sdk
```

## 快速开始

使用 Master 的 XML-RPC 地址和 API 密钥，查询 `inventory` 实例 `1` 上的任务 `task_001`。

```python
from lsyzwm_master_sdk import MasterRpcClient

client = MasterRpcClient("http://localhost:9020", api_key="your-api-key")
result = client.get_worker_instance_task("inventory", 1, "task_001")
print(result.data)
```

API 密钥可在 Master 控制台的「系统设置 → API 密钥」中创建。未启用 RPC 鉴权时可省略 `api_key`。请勿将真实密钥提交到代码仓库。

RPC 调用成功时返回 `RpcResponse`，包含 `code`、`message` 和 `data`。指定实例上没有该任务时，`result.data` 为 `None`。调用失败时抛出 `LsyzwmRpcError`。

## 任务管理

```python
payload = {"warehouse": "A01", "action": "sync"}
client.add_worker_task("task_001", "inventory", payload, worker_sid=1)
```

提交成功表示 Master 已接受任务。任务和调度作业使用相同的分发规则。

| 参数 | 分发方式 |
| --- | --- |
| `worker_sid=1` | 仅发送给实例 1 |
| 省略 `worker_sid` | 默认随机选择一个在线实例 |
| 省略 `worker_sid` 并设置 `task_type="broadcast"` | 发送给该 Worker 的所有在线实例 |

使用 `client.remove_worker_instance_task("inventory", 1, "task_001")` 删除指定实例上的任务。`client.remove_worker_task("task_001")` 只删除首个匹配项，广播任务需按实例逐一删除。

## 调度作业

以下示例复用上面的 `client` 和 `payload`。使用相同的 `job_id` 创建作业会覆盖原作业。

| 调度方式 | 调用示例 |
| --- | --- |
| 每天 02:00（上海时间） | `client.add_cron_job("daily", "inventory", payload, cron="0 2 * * *")` |
| 每 15 分钟 | `client.add_interval_job("poll", "inventory", payload, minutes=15)` |
| 60 秒后执行一次 | `client.add_delay_job("once", "inventory", payload, delay_ts=60)` |
| 移除作业，保留已下发的任务 | `client.remove_job("poll")` |

## 直连 ZooKeeper

SDK 自动追加 `/lsyzwm`。使用默认根路径时，连接串只需填写主机和端口。若 Master 的 `zoo_conf.root` 为 `/alpha/lsyzwm`，则在连接串末尾加上 `/alpha`。

```python
from lsyzwm_master_sdk import MasterZooClient

with MasterZooClient(
    "zk.example.com:2181/alpha",
    auth_data=("digest", "username:password"),
) as zk:
    print(zk.get_worker_instances("inventory"))
```

`auth_data` 使用 ZooKeeper 凭据。SDK 在检查 chroot 前发送凭据，重连时自动重新认证。允许匿名访问时可省略 `auth_data`。

查询结果无需通过 `.data` 读取。直连操作失败时抛出 `LsyzwmZooError`。

| 操作 | 方法 |
| --- | --- |
| 注册实例 | `register_worker(worker_name, worker_sid)` |
| 监听任务 ID 列表 | `watch_worker_tasks(worker_name, worker_sid, callback)` |
| 读取任务 | `get_worker_instance_task(worker_name, worker_sid, task_id)` |
| 读写共享缓存 | `get_worker_cache_value`、`set_worker_cache_value` |
| 读写实例缓存 | `get_worker_instance_cache_value`、`set_worker_instance_cache_value` |

[错误码参考](https://github.com/9kl/lsyzwm_master_sdk/blob/main/docs/error_codes.md) · [更新日志](https://github.com/9kl/lsyzwm_master_sdk/blob/main/CHANGELOG.md) · [测试说明](https://github.com/9kl/lsyzwm_master_sdk/blob/main/tests/README.md)
