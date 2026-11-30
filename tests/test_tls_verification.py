# Local TLS verification tests for the shared request helper.

import logging
import ssl
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest
import requests

from videotrans.util import _secure_request


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'ok'
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def _run_openssl(*args):
    subprocess.run(['openssl', *args], check=True, capture_output=True)


@pytest.fixture()
def ca_and_cert(tmp_path):
    ca_key = tmp_path / 'ca.key'
    ca_pem = tmp_path / 'ca.crt'
    server_key = tmp_path / 'server.key'
    server_csr = tmp_path / 'server.csr'
    server_pem = tmp_path / 'server.crt'
    ext = tmp_path / 'server.ext'
    _run_openssl('req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                 '-keyout', str(ca_key), '-out', str(ca_pem), '-days', '1',
                 '-subj', '/CN=Local Test CA')
    _run_openssl('req', '-newkey', 'rsa:2048', '-nodes',
                 '-keyout', str(server_key), '-out', str(server_csr),
                 '-subj', '/CN=127.0.0.1')
    ext.write_text('subjectAltName=IP:127.0.0.1\n', encoding='utf-8')
    _run_openssl('x509', '-req', '-in', str(server_csr), '-CA', str(ca_pem),
                 '-CAkey', str(ca_key), '-CAcreateserial', '-days', '1',
                 '-extfile', str(ext), '-out', str(server_pem))
    return ca_pem, server_pem, server_key


@pytest.fixture()
def server(ca_and_cert):
    _, cert, key = ca_and_cert
    httpd = HTTPServer(('127.0.0.1', 0), _Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f'https://127.0.0.1:{httpd.server_port}/'
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


@pytest.fixture(autouse=True)
def _local_only(monkeypatch):
    monkeypatch.setenv('NO_PROXY', '127.0.0.1,localhost')
    monkeypatch.setenv('no_proxy', '127.0.0.1,localhost')
    monkeypatch.delenv('REQUESTS_CA_BUNDLE', raising=False)
    monkeypatch.delenv('CURL_CA_BUNDLE', raising=False)


@pytest.fixture()
def stub_settings(monkeypatch):
    state = SimpleNamespace(tls_ca_bundle='', allow_insecure_tls='')
    monkeypatch.setattr(_secure_request, '_settings', lambda: state)
    return state


def test_default_verification_rejects_untrusted_certificate(server, stub_settings):
    with pytest.raises(requests.exceptions.SSLError) as exc:
        _secure_request.secure_request('GET', 'test_endpoint', server)
    assert 'CERTIFICATE_VERIFY_FAILED' in str(exc.value)


def test_custom_ca_bundle_accepts_local_certificate(server, stub_settings, ca_and_cert):
    stub_settings.tls_ca_bundle = str(ca_and_cert[0])
    response = _secure_request.secure_request('GET', 'test_endpoint', server)
    assert response.status_code == 200
    assert response.content == b'ok'


def test_warned_opt_out_accepts_local_certificate(server, stub_settings, caplog):
    stub_settings.allow_insecure_tls = 'test_endpoint'
    with caplog.at_level(logging.WARNING):
        response = _secure_request.secure_request('GET', 'test_endpoint', server)
    assert response.content == b'ok'
    assert 'test_endpoint' in caplog.text


def test_request_arguments_pass_through_unchanged(monkeypatch, stub_settings):
    seen = {}

    class _Response:
        status_code = 200

    def _fake_request(method, url, **kwargs):
        seen['method'] = method
        seen['url'] = url
        seen['kwargs'] = kwargs
        return _Response()

    monkeypatch.setattr(_secure_request.requests, 'request', _fake_request)
    headers = {'X-Test': '1'}
    files = {'file': ('name.bin', b'data')}
    payload = {'k': 'v'}
    data = 'raw'
    proxies = {'https': 'http://127.0.0.1:9'}
    response = _secure_request.secure_request('POST', 'test_endpoint', 'https://example.invalid/path',
                                              headers=headers, files=files, json=payload,
                                              data=data, timeout=7, proxies=proxies)
    assert response.status_code == 200
    assert seen['method'] == 'POST'
    assert seen['url'] == 'https://example.invalid/path'
    assert seen['kwargs']['verify'] is True
    assert seen['kwargs']['headers'] is headers
    assert seen['kwargs']['files'] is files
    assert seen['kwargs']['json'] is payload
    assert seen['kwargs']['data'] is data
    assert seen['kwargs']['timeout'] == 7
    assert seen['kwargs']['proxies'] is proxies
