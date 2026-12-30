# SDK 测试

在仓库根目录运行以下命令。

```bash
python -m pip install -e ".[test]"
python -m pytest -q tests
```

RPC 测试覆盖 API 密钥、操作人、任务分发与删除、作业参数和错误处理。ZooKeeper 测试覆盖连接认证、监听、广播部分失败、实例匹配及离线策略。

受限 chroot 集成测试会启动独立的本地 ZooKeeper，验证首次认证、断线重连及访问控制。设置 `ZWM_TEST_ZK_CLASSPATH` 指向服务器依赖 JAR 的类路径，可用 `ZWM_TEST_JAVA` 指定 Java 可执行文件。未设置类路径时跳过该项。

```bash
ZWM_TEST_ZK_CLASSPATH="/opt/zookeeper/lib/*" python -m pytest -q tests/test_zoo_client.py
```
