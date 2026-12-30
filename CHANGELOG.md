# Changelog

## [0.0.13] - 2026-12-30

- 即时任务按指定 SID、在线随机或在线广播投递，返回逐实例结果。
- `remove_worker_task(worker_name, task_id)` 和 `remove_task_node(worker_name, task_id)` 只清理目标 Worker 的同名任务副本。
- RPC 和 ZooKeeper 作业接口支持 `offline_policy`。周期作业默认 `skip`，延迟作业默认 `queue`。

## [0.0.12] - 2026-12-28

- 修复 `MasterZooClient` 使用 digest 凭据连接受限 chroot 时，Kazoo 在认证前检查路径导致的 `NoAuthError`。首次连接和自动重连均使用建连时配置的凭据。
- 连接失败时释放会话，重新启动客户端时重新注册状态监听器。启动阶段的 chroot 权限错误通过 `LsyzwmZooError`（`-2001`）报告。
- 新增受限路径、凭据校验、会话清理及 ZooKeeper 重启后自动重连测试。

## [0.0.11] - 2026-12-28

- 更新 PyPI 项目说明，补充 API 密钥接入、全部 8 个 RPC 方法、任务与作业示例、异常处理和 ZooKeeper 多实例配置。
- 本次仅更新文档，SDK 接口、运行逻辑和依赖保持不变。

## [0.0.10] - 2026-12-27

- `MasterRpcClient` 新增可选的关键字参数 `api_key`。配置后每次 XML-RPC 请求均发送 `X-API-Key`，原有方法签名和 `default_who` 的用途保持不变。
- 兼容未开启 RPC 鉴权的 Master。启用鉴权前请先为每个调用系统配置密钥。HTTP 401 和 503 仍通过 `LsyzwmRpcError` 的 `data["errcode"]` 区分。

## [0.0.9] - 2026-01-22

### Changed
- `_get_node_value` 方法返回值从 `Optional[str]` 改为 `tuple (value, stat)`，支持获取节点元数据
- `get_worker_instance_task`、`get_worker_cache_value`、`get_worker_instance_cache_value` 方法在返回 JSON 时自动注入 `_ctime` 字段（节点创建时间，毫秒级时间戳）

## [0.0.5] - 2026-01-05

### Added
- `create_cron_job_node` 方法：创建 cron 定时任务节点
- `create_interval_job_node` 方法：创建间隔任务节点
- `create_remove_job_node` 方法：创建移除作业节点
- 新增路径常量：`INTERVAL_JOBS_PATH`、`CRON_JOBS_PATH`、`REMOVE_JOBS_PATH`

### Changed
- `create_delay_job_node`、`create_cron_job_node`、`create_interval_job_node` 的节点路径简化，移除 worker_name 路径段

## [0.0.4] - 2025-12-26

### Added
- `get_worker_instances(worker_name)` 方法：获取指定 worker 的所有在线实例

### Changed
- `add_task_node` 方法：当 `worker_sid` 为空时，自动从已注册的 worker 实例中随机选择一个
  - 如果没有在线实例，默认使用 `{worker_name}-1`

### Removed
- 移除冗余的 `get_workers()` 方法（与 `get_registered_workers()` 功能重复）

## [0.0.3] - 2025-12-25

### Added
- 初始发布
- `MasterZooClient` ZooKeeper 客户端
- `MasterRpcClient` RPC 客户端
- Worker 注册与任务管理功能
- 缓存节点管理功能
- 延时任务节点支持
