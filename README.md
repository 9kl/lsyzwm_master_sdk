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

每次投递使用唯一的任务 ID。即时任务和调度作业都按以下规则选择目标实例。

| 参数 | 分发方式 |
| --- | --- |
| `worker_sid=1` | 仅发送给实例 1 |
| 省略 `worker_sid` | 默认随机选择一个在线实例 |
| 省略 `worker_sid` 并设置 `task_type="broadcast"` | 发送给该 Worker 的所有在线实例 |

未指定 SID 时，即时任务只投递给在线实例。无实例在线时返回错误。指定 SID 时，即使实例离线也会写入其队列。

投递结果在 `result.data` 中。`total` 是本次目标数，`success` 和 `failed` 分别列出成功和未确认的 SID，`errors` 按 SID 记录错误。投递成功表示任务已入队。部分失败时已成功的副本会保留，先核对未确认的实例再决定是否补发。

```python
from lsyzwm_master_sdk import LsyzwmRpcError

try:
    result = client.add_worker_task("batch_001", "inventory", payload, task_type="broadcast")
    print(result.data["success"])
except LsyzwmRpcError as exc:
    print(exc.message, exc.data)
```

- `client.remove_worker_instance_task("inventory", 1, "task_001")` 删除指定实例的任务。
- `client.remove_worker_task("inventory", "batch_001")` 删除该 Worker 在线和离线实例中的同名副本。待投递记录在控制台单独管理。删除队列节点不会终止已经开始的业务。

## 调度作业

以下示例复用上面的 `client` 和 `payload`。使用相同的 `job_id` 创建作业会覆盖原作业。

| 调度方式 | 调用示例 |
| --- | --- |
| 每天 02:00（上海时间） | `client.add_cron_job("daily", "inventory", payload, cron="0 2 * * *")` |
| 每 15 分钟 | `client.add_interval_job("poll", "inventory", payload, minutes=15, offline_policy="skip")` |
| 60 秒后执行一次 | `client.add_delay_job("once", "inventory", payload, delay_ts=60)` |
| 移除作业，保留已下发的任务 | `client.remove_job("poll")` |

未指定 SID 时，`offline_policy` 决定无在线实例时的行为。周期作业默认 `skip`，延迟作业默认 `queue`。指定 SID 始终投递到该实例队列。

| 策略 | 行为 |
| --- | --- |
| `skip` | 跳过本次触发 |
| `queue` | 逐条保留，实例上线后分发 |
| `latest` | 同一 Worker 的同一作业只保留最后一次离线触发 |

周期作业的 `start_date_ts`、`end_date_ts` 使用 Unix 秒级时间戳。`delay_ts` 表示延迟秒数。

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

直连方法直接返回结果。参数校验失败时会抛出 `ValueError`。任务投递或批量删除未全部成功时，可从 `LsyzwmZooError.data` 查看各实例的处理结果。

`create_cron_job_node`、`create_interval_job_node`、`create_delay_job_node` 和 `create_remove_job_node` 返回管理请求 ID，由 Master 异步处理。创建作业时的分发方式和离线策略与 RPC 一致。

| 操作 | 方法 |
| --- | --- |
| 投递任务 | `add_task_node(worker_name, task_id, payload, worker_sid=None, task_type="random")` |
| 删除指定实例的任务 | `remove_worker_instance_task(worker_name, worker_sid, task_id)` |
| 删除同一 Worker 的全部同名副本 | `remove_task_node(worker_name, task_id)` |
| 注册实例 | `register_worker(worker_name, worker_sid)` |
| 监听任务 ID 列表 | `watch_worker_tasks(worker_name, worker_sid, callback)` |
| 读取任务 | `get_worker_instance_task(worker_name, worker_sid, task_id)` |
| 读写共享缓存 | `get_worker_cache_value`、`set_worker_cache_value` |
| 读写实例缓存 | `get_worker_instance_cache_value`、`set_worker_instance_cache_value` |

[错误码参考](https://github.com/9kl/lsyzwm_master_sdk/blob/main/docs/error_codes.md) · [更新日志](https://github.com/9kl/lsyzwm_master_sdk/blob/main/CHANGELOG.md) · [测试说明](https://github.com/9kl/lsyzwm_master_sdk/blob/main/tests/README.md)
