"""Connection lifecycle tests and an optional disposable ZooKeeper integration test."""
import os
import secrets
import socket
import subprocess
import threading
import time
from unittest.mock import Mock, patch

import pytest
from kazoo.client import KazooClient, KazooState
from kazoo.exceptions import NoAuthError
from kazoo.security import make_digest_acl

from lsyzwm_master_sdk import LsyzwmZooError, MasterZooClient


@pytest.mark.parametrize("auth", [None, ("digest", "worker:test")])
def test_session_auth_and_restart(auth):
    with patch("lsyzwm_master_sdk.zoo_client.KazooClient") as factory:
        first, second = Mock(connected=True), Mock(connected=True)
        factory.side_effect = [first, second]
        listener = Mock()
        client = MasterZooClient("zk:2181/site", auth_data=auth, connection_listener=listener)
        client.start()
        client.start()
        assert factory.call_count == 1
        assert factory.call_args.kwargs["auth_data"] == ({auth} if auth else None)
        first.start.assert_called_once()
        first.add_auth.assert_not_called()
        client.stop()
        first.stop.assert_called_once()
        first.close.assert_called_once()
        with client:
            assert factory.call_count == 2
            assert factory.call_args.kwargs["auth_data"] == ({auth} if auth else None)
            second.add_listener.call_args.args[0]("CONNECTED")
            listener.assert_called_once_with("CONNECTED")
        assert not client.is_connected()


def test_chroot_failure_releases_session_and_allows_retry():
    with patch("lsyzwm_master_sdk.zoo_client.KazooClient") as factory:
        first, second = Mock(), Mock()
        first.start.side_effect = NoAuthError()
        factory.side_effect = [first, second]
        client = MasterZooClient("zk:2181/site", auth_data=("digest", "worker:test"))
        with pytest.raises(LsyzwmZooError) as err:
            client.start()
        assert err.value.code == -2001
        assert "ACL" in err.value.message
        assert "worker:test" not in str(err.value.data)
        assert client.zk is None
        first.stop.assert_called_once()
        first.close.assert_called_once()
        with client:
            second.start.assert_called_once()
            second.add_listener.assert_called_once()


@pytest.mark.parametrize("auth", [(), ("digest", ""), ("digest", b"not-a-string"), "bad"])
def test_invalid_credentials_never_start_an_anonymous_session(auth):
    with patch("lsyzwm_master_sdk.zoo_client.KazooClient") as factory:
        client = MasterZooClient("zk:2181/site", auth_data=auth)
        with pytest.raises(LsyzwmZooError) as err:
            client.start()
        assert err.value.code == -2001
        factory.assert_not_called()


@pytest.fixture
def local_zk(tmp_path):
    classpath = os.getenv("ZWM_TEST_ZK_CLASSPATH")
    if not classpath:
        pytest.skip("Set ZWM_TEST_ZK_CLASSPATH to run a local ZooKeeper server")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    config = tmp_path / "zoo.cfg"
    config.write_text(
        f"tickTime=2000\nclientPortAddress=127.0.0.1\nclientPort={port}\n"
        "admin.enableServer=false\ndataDir=data\n",
        encoding="ascii",
    )
    cmd = [os.getenv("ZWM_TEST_JAVA", "java"), "-Xmx128m", "-cp", classpath,
           "org.apache.zookeeper.server.quorum.QuorumPeerMain", config.name]
    with (tmp_path / "zk.log").open("ab") as log:
        server = None

        def stop():
            if server is not None and server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()

        def start():
            nonlocal server
            server = subprocess.Popen(cmd, cwd=tmp_path, stdout=log, stderr=subprocess.STDOUT)
            for _ in range(150):
                if server.poll() is not None:
                    pytest.fail(f"ZooKeeper stopped during startup, see {log.name}")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        return
                except OSError:
                    time.sleep(0.1)
            pytest.fail(f"ZooKeeper startup timed out, see {log.name}")

        try:
            start()
            yield f"127.0.0.1:{port}", stop, start
        finally:
            stop()


def test_restricted_chroot(local_zk):
    address, stop_server, start_server = local_zk
    password = secrets.token_urlsafe(24)
    auth = ("digest", "worker:" + password)
    acl = [make_digest_acl("worker", password, all=True)]
    hosts = address + "/tenant"
    admin = KazooClient(hosts=address, auth_data={auth})
    try:
        admin.start(timeout=5)
        admin.ensure_path("/tenant/lsyzwm/workers", acl=acl)
        with MasterZooClient(address) as public:
            assert public.exists("/")
        with MasterZooClient(hosts, auth_data=auth) as client:
            client.register_worker("sample", 1)
            assert client.get_registered_workers() == ["sample-1"]
            assert admin.exists("/tenant/lsyzwm/workers/sample-1")
            assert not admin.exists("/lsyzwm")
        assert not admin.exists("/tenant/lsyzwm/workers/sample-1")
        with client:
            assert client.get_registered_workers() == []

        for invalid in (None, ("digest", "worker:wrong")):
            denied = MasterZooClient(hosts, auth_data=invalid)
            with pytest.raises(LsyzwmZooError) as err:
                with denied:
                    denied.get_registered_workers()
            assert err.value.code == -2001
            assert isinstance(err.value.__cause__, NoAuthError)
            assert denied.zk is None
        assert admin.get_acls("/tenant")[0] == acl
    finally:
        admin.stop()
        admin.close()

    disconnected = threading.Event()
    reconnected = threading.Event()

    def on_state(state):
        if state == KazooState.SUSPENDED:
            disconnected.set()
        elif state == KazooState.CONNECTED and disconnected.is_set():
            reconnected.set()

    with MasterZooClient(hosts, auth_data=auth, connection_listener=on_state) as client:
        stop_server()
        assert disconnected.wait(5)
        start_server()
        assert reconnected.wait(15)
        assert client.exists("/")
        assert client.get_registered_workers() == []


def test_broadcast_scopes_and_missing_workers():
    client = MasterZooClient("localhost")
    client.zk = Mock(connected=True)
    client.zk.get_children.return_value = ["a-b-1", "a-b-77", "a-b-archive-2", "a-b-foo"]
    client.zk.create.side_effect = [OSError("failed"), None]
    with pytest.raises(LsyzwmZooError) as issue:
        client.add_task_node("a-b", "t", {}, task_type="broadcast")
    assert issue.value.data["success"] == [77]
    assert issue.value.data["failed"] == [1]
    assert client.zk.create.call_count == 2
    client.zk.get_children.return_value = []
    with pytest.raises(LsyzwmZooError) as issue:
        client.add_task_node("a-b", "t2", {})
    assert issue.value.data["total"] == 0
    assert client.zk.create.call_count == 2


def test_job_offline_policy_and_worker_scoped_delete():
    import json

    client = MasterZooClient("localhost")
    client.zk = Mock(connected=True)
    client.create_interval_job_node("job", "demo", {}, "test", minutes=1, offline_policy="latest")
    assert json.loads(client.zk.create.call_args.kwargs["value"])["offline_policy"] == "latest"
    with pytest.raises(ValueError):
        client.create_cron_job_node("job", "demo", {}, "* * * * *", "test", offline_policy="unknown")
    client.zk.get_children.return_value = ["demo-77", "demo-8", "demo-other-1"]
    assert client.remove_task_node("demo", "t")["success"] == [8, 77]
    assert client.zk.delete.call_count == 2
