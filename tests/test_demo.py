import subprocess
import sys
import threading

import pytest

from scripts import demo


def test_real_http_demo_and_restart():
    result = demo.run()
    assert result["counts"] == {
        "references": 3,
        "reports": 8,
        "alerts": 4,
        "incomplete": 2,
        "ok": 3,
        "insufficient": 1,
    }
    assert result["persistence_verified"] is True
    assert result["errors_verified"] == [400, 404, 413, 415, 422, 503]
    assert not any(t.name == "shiftledger-demo-server" for t in threading.enumerate())


def test_demo_control_failure_still_stops_server(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("synthetic test failure")

    monkeypatch.setattr(demo, "request", fail)
    with pytest.raises(RuntimeError, match="synthetic test failure"):
        demo.run()
    assert not any(t.name == "shiftledger-demo-server" for t in threading.enumerate())


def test_optimized_python_executes_demo_verification_requests():
    code = """
from scripts import demo
calls=[]
original=demo.request
def recording(port,method,path,*args,**kwargs):
    calls.append((method,path,kwargs.get('expected',200)))
    return original(port,method,path,*args,**kwargs)
demo.request=recording
demo.run()
if ('GET','/health',200) not in calls:
    raise SystemExit('health check skipped')
if sum(method=='GET' and path.startswith('/v1/reports/') and status==200
       for method,path,status in calls)!=8:
    raise SystemExit('restart reads skipped')
if not any(status==503 for _,_,status in calls):
    raise SystemExit('storage failure check skipped')
"""
    result = subprocess.run(
        [sys.executable, "-O", "-c", code], capture_output=True, text=True, timeout=20
    )
    assert result.returncode == 0, result.stdout + result.stderr
