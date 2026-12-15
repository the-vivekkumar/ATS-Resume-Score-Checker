"""Starts the real production server the way the Procfile does, and talks to it over HTTP."""
import http.client
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

import test_engine as e

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def multipart(data, filename, job):
    boundary = uuid.uuid4().hex
    parts = (f'--{boundary}\r\nContent-Disposition: form-data; name="jobdesc"\r\n\r\n{job}\r\n'.encode()
             + f'--{boundary}\r\nContent-Disposition: form-data; name="resume"; filename="{filename}"\r\n'
               f"Content-Type: application/octet-stream\r\n\r\n".encode() + data + f"\r\n--{boundary}--\r\n".encode())
    return parts, {"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Requested-With": "fetch"}


def request(port, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, response.read(), dict(response.getheaders())
    finally:
        connection.close()


class Running:
    def __init__(self, command, env, port, tmp):
        self.port, self.tmp = port, tmp
        self.process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("server exited early:\n" + self.process.stdout.read().decode(errors="replace"))
            try:
                if request(port, "GET", "/healthz")[0] == 200:
                    return
            except OSError:
                time.sleep(0.2)
        raise AssertionError("server did not start in 30 seconds")

    def stop(self):
        self.process.terminate()
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.process.stdout.close()


def environment(tmp_path, port):
    env = {k: v for k, v in os.environ.items() if k not in ("FLASK_DEBUG", "TRUST_PROXY", "RATE_LIMIT_PER_MINUTE")}
    env.update(PORT=str(port), TMPDIR=str(tmp_path), TEMP=str(tmp_path), TMP=str(tmp_path), PYTHONDONTWRITEBYTECODE="1")
    return env


def procfile_command(port):
    """The command in the Procfile, run with this Python so it works inside any virtual environment."""
    line = (ROOT / "Procfile").read_text(encoding="utf-8").strip()
    assert line.startswith("web: waitress-serve ")
    args = shlex.split(line[len("web: waitress-serve "):].replace("$PORT", str(port)))
    args = [a.replace("--host=0.0.0.0", "--host=127.0.0.1") for a in args]  # same server, but not open to the network in a test
    return [sys.executable, "-m", "waitress", *args]


@pytest.fixture
def production(tmp_path):
    port = free_port()
    tmp = tmp_path / "tmp"
    tmp.mkdir()
    server = Running(procfile_command(port), environment(tmp, port), port, tmp)
    yield server
    server.stop()


def test_procfile_command_serves_the_site_and_scores_real_uploads(production):
    port = production.port
    status, body, headers = request(port, "GET", "/")
    assert status == 200 and b"ATS Resume Score Checker" in body
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert "Python" not in headers.get("Server", "")  # no framework banner is needed
    for name, data in (("cv.txt", e.SAMPLE_RESUME.encode()), ("cv.docx", e.make_docx(e.SAMPLE_RESUME.splitlines())),
                       ("cv.pdf", e.make_pdf([e.SAMPLE_RESUME.splitlines()]))):
        payload, head = multipart(data, name, e.SAMPLE_JOB)
        status, body, _ = request(port, "POST", "/result", payload, head)
        assert status == 200 and re.search(rb'data-score="75"', body), name
    assert list(production.tmp.iterdir()) == []  # nothing was written to the temp folder


def test_large_and_broken_uploads_do_not_hurt_the_server(production):
    port = production.port
    payload, head = multipart(b"x" * (5 * 1024 * 1024 + 100), "cv.txt", "job")
    status, body, _ = request(port, "POST", "/result", payload, head)
    assert status == 400 and "too large" in json.loads(body)["error"]
    payload, head = multipart(b"x" * (6 * 1024 * 1024 + 500_000), "cv.txt", "job")
    assert request(port, "POST", "/result", payload, head)[0] == 413
    payload, head = multipart(b"x" * (9 * 1024 * 1024), "cv.txt", "job")
    try:
        assert request(port, "POST", "/result", payload, head)[0] == 413
    except (ConnectionError, http.client.HTTPException):
        pass  # the server may close the connection on a body this far over the limit
    payload, head = multipart(b"%PDF-1.4 broken", "cv.pdf", "job")
    assert request(port, "POST", "/result", payload, head)[0] == 400
    assert request(port, "GET", "/healthz")[0] == 200  # still healthy
    assert list(production.tmp.iterdir()) == []


def other_address():
    """An address of this computer that is not the loopback one, if it has any."""
    try:
        found = [info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        return None
    return next((ip for ip in found if not ip.startswith("127.")), None)


def test_python_app_py_starts_locally_on_this_computer_only(tmp_path):
    port = free_port()
    (tmp_path / "tmp").mkdir()
    server = Running([sys.executable, "app.py"], environment(tmp_path / "tmp", port), port, tmp_path / "tmp")
    try:
        assert request(port, "GET", "/healthz")[0] == 200
        proc = Path("/proc/net/tcp")
        if proc.exists():  # Linux: read the address the server is really listening on
            rows = [line.split() for line in proc.read_text().splitlines()[1:]]
            listening = {row[1] for row in rows if row[3] == "0A" and int(row[1].split(":")[1], 16) == port}
            assert listening == {"0100007F:%04X" % port}, listening  # 127.0.0.1 only, not 0.0.0.0
            return
        address = other_address()
        if address is None:
            pytest.skip("cannot tell which address the server listens on here")
        with pytest.raises(OSError):  # the default HOST=127.0.0.1 must not answer on the network address
            socket.create_connection((address, port), timeout=2).close()
    finally:
        server.stop()
