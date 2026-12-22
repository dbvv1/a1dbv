"""Fail closed on real socket connects while replaying approved public cassettes."""
import socket
import threading
import pytest
attempts = []
_orig_connect = socket.socket.connect
_orig_socketpair = socket.socketpair
_state = threading.local()
def denied(*args, **kwargs):
    attempts.append('socket_connect')
    raise RuntimeError('offline replay prohibits real socket connections')
def guarded_connect(self, *args, **kwargs):
    if getattr(_state, 'allow_socketpair', False):
        return _orig_connect(self, *args, **kwargs)
    return denied(self, *args, **kwargs)
def guarded_socketpair(*args, **kwargs):
    # On Windows, CPython emulates socketpair() (used by asyncio self-pipe) via loopback connect().
    prev = getattr(_state, 'allow_socketpair', False)
    _state.allow_socketpair = True
    try:
        return _orig_socketpair(*args, **kwargs)
    finally:
        _state.allow_socketpair = prev
socket.socket.connect = guarded_connect
socket.socket.connect_ex = denied
socket.getaddrinfo = denied
socket.socketpair = guarded_socketpair
@pytest.fixture(autouse=True)
def reject_network_attempts():
    start = len(attempts)
    yield
    assert len(attempts) == start, 'unexpected real socket connection attempt'
