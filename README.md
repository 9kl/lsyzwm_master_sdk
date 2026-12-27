# LSYZWM Master Python SDK

业务系统通常使用 `MasterRpcClient` 向 Master 下发任务、查询任务和管理调度作业。需要注册 Worker、监听任务或读写缓存时，使用 `MasterZooClient` 直接连接 ZooKeeper。

[安装与接入](#安装与接入) · [任务管理](#任务管理) · [调度作业](#调度作业) · [响应与异常](#响应与异常) · [直连 ZooKeeper](#直连-zookeeper)

## 安装与接入

支持 Python 3.8 及以上版本。安装包名用连字符，Python 导入名用下划线。

```bash
python -m pip install --upgrade lsyzwm-master-sdk
```

### 首次调用

1. 向管理员获取 **XML-RPC 服务地址**。本机直连示例为 `http://127.0.0.1:9020`，跨主机建议使用 HTTPS 代理地址，例如 `https://rpc.example.com/rpc`。Web 控制台使用独立端口。
2. 管理员在 Master 控制台「系统设置 → API 密钥」为调用系统创建密钥。完整密钥只显示一次，请立即保存到密钥管理工具。
3. 在调用方环境中设置 `ZWM_RPC_URL` 和 `ZWM_RPC_API_KEY`。以下示例显式读取这两个变量。把 `inventory`、`1` 和 `task_001` 换成已有的 Worker 名称、实例编号和任务 ID，先做只读验证。

```python
import os
from lsyzwm_master_sdk import MasterRpcClient

client = MasterRpcClient(
    os.environ["ZWM_RPC_URL"],
    default_who="stock-service",
    api_key=os.environ["ZWM_RPC_API_KEY"],
)
result = client.get_worker_instance_task("inventory", 1, "task_001")
print(result.code, result.message)
if result.data is None:
    print("该实例上没有此任务")
```

### 密钥与兼容性

- 从 SDK 0.0.10 起，构造客户端时可用关键字参数 `api_key`。SDK 在每次请求中发送一个 `X-API-Key` 请求头。每把启用的密钥均可调用全部 RPC 方法。请勿将密钥放入 URL、代码、任务内容或日志。
- Master 未开启鉴权时可省略 `api_key`。升级已有系统时，先为所有调用方配置密钥，再将主备的 `rpc_conf.auth_enable` 设为 `true` 并重启。验证有效密钥能调用、无密钥请求返回 HTTP 401。
- `default_who` 默认为 `"system"`，每个 RPC 方法都可用 `who` 覆盖业务操作人。身份校验只使用请求头。
- 轮换时先创建新密钥，用新密钥重新构造客户端并验证，再禁用旧密钥。确认所有调用方都已切换后再删除旧密钥。

## 任务管理

后续 RPC 示例复用上面的 `client`。写操作会修改目标系统，请先在测试环境使用独立的任务和作业 ID。

```python
from uuid import uuid4

task_id = f"stock-{uuid4().hex}"
client.add_worker_task(
    task_id=task_id,
    worker_name="inventory",
    payload={"warehouse": "A01", "action": "sync"},
    worker_sid=1,
)
task = client.get_worker_instance_task("inventory", 1, task_id)
print(task.code, task.message)
```

| 方法与主要参数 | 用途 |
| --- | --- |
| `add_worker_task(task_id, worker_name, payload)` | 提交任务，`payload` 为字典。成功表示 Master 已接受请求，Worker 的处理结果需另行确认。 |
| `get_worker_instance_task(worker_name, worker_sid, task_id)` | 默认解析 JSON，传 `as_json=False` 获取原文。任务节点不存在时 `result.data` 为 `None`。 |
| `remove_worker_instance_task(worker_name, worker_sid, task_id)` | 删除指定实例上的任务节点。例如 `client.remove_worker_instance_task("inventory", 1, task_id)`。 |
| `remove_worker_task(task_id)` | 按 ID 查找并删除首个匹配项。清理广播任务时应逐个指定目标实例。 |

**分发规则**适用于添加任务和创建作业。指定 `worker_sid` 时只发给该实例。省略时，默认 `task_type="random"` 随机选择一个在线实例，`task_type="broadcast"` 发给该 Worker 的所有在线实例。

## 调度作业

`job_id` 标识调度规则，`task_id` 标识具体任务。当前 Master 会替换同 ID 的已有作业。下面分别创建三种作业，示例使用不同的 ID 以免相互覆盖。

```python
from uuid import uuid4

prefix = f"stock-{uuid4().hex}"
payload = {"warehouse": "A01"}

# 每天 02:00 触发
client.add_cron_job(f"{prefix}-daily", "inventory", payload, cron="0 2 * * *")
# 每 15 分钟触发
client.add_interval_job(f"{prefix}-poll", "inventory", payload, minutes=15)
# 60 秒后触发一次
client.add_delay_job(f"{prefix}-once", "inventory", payload, delay_ts=60)
```

| 方法 | 时间参数 |
| --- | --- |
| `add_cron_job` | `cron` 使用五段表达式，依次为分、时、日、月、周。当前 Master 调度时区为 `Asia/Shanghai`。 |
| `add_interval_job` | 可组合 `weeks`、`days`、`hours`、`minutes`、`seconds`，请设置正的间隔。 |
| `add_delay_job` | `delay_ts` 是从提交起等待的秒数。 |
| `remove_job(job_id)` | 移除尚在调度的作业。已经下发的任务需单独处理。 |

Cron 和间隔作业还可设置 `start_date_ts`、`end_date_ts`，均为秒级 Unix 时间戳。若只想验证创建和删除，可在延迟作业触发前执行以下清理代码。

```python
for suffix in ("daily", "poll", "once"):
    client.remove_job(f"{prefix}-{suffix}")
```

## 响应与异常

成功时 RPC 方法返回 `RpcResponse`。使用 `result.code`、`result.message`、`result.data` 读取结果，`result.to_dict()` 获取字典副本，`result.raw` 获取原始 JSON 字符串。业务失败或通信异常时抛出 `LsyzwmRpcError`。

```python
from lsyzwm_master_sdk import LsyzwmRpcError

try:
    result = client.get_worker_instance_task("inventory", 1, "task_001")
except LsyzwmRpcError as exc:
    status = (exc.data or {}).get("errcode") if exc.code == -1000 else None
    if status == 401:
        print("检查密钥、启用状态和代理转发的 X-API-Key 请求头")
    elif status == 503:
        print("检查代理、Master 和 ZooKeeper 密钥目录权限")
    else:
        raise
```

| 现象 | 建议处理 |
| --- | --- |
| 构造客户端时抛出 `ValueError` | 检查密钥是否为空或含空格、换行、非 ASCII 字符。免鉴权时省略参数。 |
| `-1000` | HTTP 协议错误，从 `exc.data["errcode"]` 读取 HTTP 状态码。404 时核对 RPC 端口和代理路径。 |
| `-1001`、`-1002` | 连接失败或超时。重发写请求前先确认原任务或作业是否已经创建。 |
| `-1003` | 响应无法解析为 JSON。检查服务地址及返回内容。 |
| `-1` | 查看 `exc.message`，核对参数、Worker 在线状态和任务标识。 |

## 直连 ZooKeeper

`MasterZooClient` 使用 ZooKeeper 的节点权限。请为客户端配置独立的最小权限账号，勿分发 Master 专用凭据。RPC API 密钥在这里不生效。

将 `ZWM_ZK_HOSTS` 设为实际连接串。使用 digest 认证时，在环境变量 `ZWM_ZK_CREDENTIAL` 中注入调用方的 `用户名:密码`。允许匿名读取的测试环境可以省略该变量。

```python
import os
from lsyzwm_master_sdk import MasterZooClient

credential = os.environ.get("ZWM_ZK_CREDENTIAL")
auth = ("digest", credential) if credential else None
with MasterZooClient(os.environ["ZWM_ZK_HOSTS"], auth_data=auth) as zk:
    instances = zk.get_worker_instances("inventory")
    print(instances)
    if "inventory-1" in instances:
        task_data = zk.get_worker_instance_task("inventory", 1, "task_001")
        print("任务存在", task_data is not None)
```

`with` 会在进入时连接、退出时释放连接。直连接口返回数据本身，无需访问 `result.data`。任务默认解析 JSON，缓存默认返回原文。设置 `as_json=True` 且解析结果为字典时，SDK 会加入节点创建时间 `_ctime`，单位为毫秒。

### 共用 ZooKeeper 时如何填写地址

当前 SDK 的业务路径固定以 `/lsyzwm` 开头。多套系统共用一个集群时，先启动 Master 创建路径，再把 **父路径** 加到连接串末尾。

| Master 的 `zoo_conf.root` | SDK 的 `ZWM_ZK_HOSTS` |
| --- | --- |
| `/lsyzwm` | `zk1.example.com:2181` |
| `/alpha/lsyzwm` | `zk1.example.com:2181/alpha` |
| `/beta/lsyzwm` | `zk1.example.com:2181,zk2.example.com:2181/beta` |

若根路径不以 `/lsyzwm` 结尾，当前直连客户端无法通过上述方式匹配。只使用 RPC 时，调用方只需连接对应的 Master 地址。

### 常用直连接口

| 场景 | 方法与行为 |
| --- | --- |
| 实例发现 | `get_registered_workers()` 返回所有已注册实例，`get_worker_instances(worker_name)` 按名称筛选。 |
| Worker 注册与监听 | `register_worker(worker_name, worker_sid)` 创建临时节点。`watch_worker_tasks(worker_name, worker_sid, callback)` 将任务 ID 列表传给回调，监听期间需保持连接。 |
| 任务操作 | `add_task_node(worker_name, task_id, payload)`、`get_worker_instance_task`、`remove_worker_instance_task`、`remove_task_node`。注意直连添加任务时先传 Worker 名，再传任务 ID。 |
| 共享缓存 | `set_worker_cache_value(worker_name, cache_id, payload)`、`get_worker_cache_value(worker_name, cache_id)`。 |
| 实例缓存 | `set_worker_instance_cache_value(worker_name, worker_sid, cache_id, payload)`、`get_worker_instance_cache_value(worker_name, worker_sid, cache_id)`。 |
| 提交 Master 操作 | `create_cron_job_node`、`create_interval_job_node`、`create_delay_job_node`、`create_remove_job_node` 和 `delete_client_task` 返回 Master 任务 ID。提交后需另行确认处理结果。 |

直连失败时捕获 `LsyzwmZooError`。注册冲突可先捕获其子类 `LsyzwmZooNodeExistsError`，检查是否有实例占用同一编号。

[错误码参考](https://github.com/9kl/lsyzwm_master_sdk/blob/main/docs/error_codes.md) · [更新日志](https://github.com/9kl/lsyzwm_master_sdk/blob/main/CHANGELOG.md) · [测试说明](https://github.com/9kl/lsyzwm_master_sdk/blob/main/tests/README.md)
