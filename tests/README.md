# 测试说明

## 安装测试依赖

```bash
pip install -e ".[test]"
```

## 运行测试

### 运行所有测试
```bash
pytest tests/
```

### 运行指定测试文件
```bash
pytest tests/test_rpc_client.py
```

### 运行指定测试类
```bash
pytest tests/test_rpc_client.py::TestMasterRpcClient
```

### 运行指定测试方法
```bash
pytest tests/test_rpc_client.py::TestMasterRpcClient::test_add_worker_task_success
```

### 显示详细输出
```bash
pytest tests/ -v
```

### 显示测试覆盖率
```bash
pytest tests/ --cov=src/lsyzwm_master_sdk --cov-report=html
```

## 测试覆盖范围

### test_rpc_client.py
测试 `MasterRpcClient` 类的所有功能：

#### RPC 鉴权
- 验证传入 `api_key` 时请求包含 `X-API-Key`，省略时不发送该请求头，两种情况下均保留 `default_who`。
- 验证无效密钥参数在本地被拒绝，HTTP 401 和 503 状态码可通过异常数据读取。

#### Worker 任务管理
- ✓ 添加 worker 任务（成功/失败）
- ✓ 添加 worker 任务（指定 worker_sid）
- ✓ 移除 worker 任务
- ✓ 移除指定 worker 实例的任务
- ✓ 获取 worker 实例的任务值

#### 定时作业管理
- ✓ 添加 cron 定时作业
- ✓ 添加间隔执行作业
- ✓ 添加延迟作业
- ✓ 移除作业

#### 异常处理
- ✓ 连接被拒绝异常（-1001）
- ✓ 协议错误异常（-1000）
- ✓ XMLRPC Fault 异常
- ✓ 超时异常（-1002）
- ✓ JSON 解析错误（-1003）
- ✓ 业务逻辑错误（code != 200）

#### 参数测试
- ✓ default_who 参数
- ✓ 自定义 who 参数覆盖 default_who

### test_zoo_client.py

默认运行凭据传递、启动失败清理、重复启动和监听器测试。受限 chroot 集成测试需要本机 Java 及 ZooKeeper 服务端依赖。设置 `ZWM_TEST_ZK_CLASSPATH` 指向包含全部依赖 JAR 的类路径，`ZWM_TEST_JAVA` 默认为 `java`。

```bash
ZWM_TEST_ZK_CLASSPATH="/opt/zookeeper/lib/*" python -m pytest -q tests/test_zoo_client.py
```

测试在临时目录启动独立的 ZooKeeper，仅监听本机随机端口。验证受限路径的正确、缺失和错误凭据，再重启临时服务验证自动重连。测试结束后关闭服务。未设置类路径时跳过该集成测试。

## 注意事项

1. 测试使用 mock 模拟 RPC 服务器，不需要真实的服务器运行
2. RPC_SERVER_URL 设置为 `http://localhost:9020`
3. 所有测试都是独立的，互不影响
