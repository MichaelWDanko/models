"""Loopback-only streaming timing proxy for isolated, synthetic Hermes conversations."""
import contextlib
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time

HOST = '127.0.0.1'
PROXY = 19866
TARGET = 19856
BRIDGES = {'tool_call', 'tool_search', 'tool_describe'}


class Relay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != '/v1/models':
            self.send_error(404)
            return
        payload = json.dumps({'object': 'list', 'data': [
            {'id': self.server.model, 'object': 'model', 'context_length': 65536}]}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        t = time.perf_counter
        started = t()
        length = int(self.headers.get('Content-Length', '0'))
        if self.path != '/v1/chat/completions' or not 0 < length < 2**22:
            self.send_error(400)
            return
        raw = self.rfile.read(length)
        data = json.loads(raw)
        offered = {tool['function']['name'] for tool in data.get('tools') or []}
        if (data.get('model') != self.server.model or offered - self.server.allowed or
                (not self.server.calls and offered != self.server.initial)):
            self.server.denied = True
            self.send_error(403)
            return
        row = dict(start=started, stream=bool(data.get('stream')), count=len(offered),
                   bridges=sorted(offered & BRIDGES), names=[], answer='', done=False)
        if self.server.capture:
            self.server.last_prompt = (row, raw)
        self.server.calls.append(row)
        upstream = http.client.HTTPConnection(HOST, TARGET, timeout=220)
        try:
            self.server.check()
            upstream.request('POST', self.path, raw, {'Content-Type': 'application/json'})
            r = upstream.getresponse()
            row.update(headers=t(), status=r.status)
            self.send_response(r.status)
            self.send_header('Content-Type', r.getheader('Content-Type', 'application/json'))
            self.send_header('Connection', 'close')
            self.end_headers()
            if row['stream'] and r.status == 200:
                for line in r:
                    if line.startswith(b'data:') and line[5:].strip() != b'[DONE]':
                        observe(row, json.loads(line[5:]), t())
                    self.wfile.write(line)
            else:
                payload = r.read()
                if r.status == 200:
                    observe(row, json.loads(payload), t())
                self.wfile.write(payload)
            if unauthorized(row,self.server.allowed):
                self.server.denied = True
            row.update(end=t(), done=True)
        finally:
            upstream.close()


def targets(row):
    """Resolve the model's requested MCP names, including the installed tool_call batch envelope."""
    names = []
    for name, raw in row.get('requests',{}).values():
        if name in ('tool_search','tool_describe'):
            continue
        if name != 'tool_call':
            names.append(name)
            continue
        try:
            body = json.loads(raw,strict=False)
            calls = body.get('calls') or body
            if isinstance(calls,str):
                calls = json.loads(calls,strict=False)
            if isinstance(calls,dict):
                calls = [calls]
            if not isinstance(calls,list) or not calls:
                raise ValueError()
            for call in calls:
                if not isinstance(call.get('name'),str) or not call['name'].strip():
                    raise ValueError()
                names.append(call['name'].strip())
        except (TypeError,ValueError,AttributeError):
            names.append('invalid tool call')
    return names


def unauthorized(row, allowed):
    return (bool(set(row['names']) - allowed)
            or bool(set(targets(row)) - (allowed - BRIDGES)))


def observe(row, event, now):
    if event.get('id'):
        if row.setdefault('call_id',event['id'])!=event['id']:
            raise RuntimeError('model stream identity changed')
    # Only keep an in-memory fingerprint of the server-formatted synthetic prompt.
    prompt = (event.get('__verbose') or {}).get('prompt')
    if prompt and isinstance(prompt,str):
        encoded = prompt.encode()
        row['fingerprint'] = hashlib.sha256(encoded).digest()
        row['prompt_bytes'] = len(encoded)
    for choice in event.get('choices', []):
        d = choice.get('delta') or choice.get('message') or {}
        text = d.get('content') or ''
        if text.strip():
            row.setdefault('visible', now)
        row['answer'] += text
        if (d.get('reasoning_content') or d.get('reasoning') or '').strip():
            row.setdefault('reasoning', now)
        for tool in d.get('tool_calls') or []:
            fn = tool.get('function', {})
            if fn.get('name') or fn.get('arguments'):
                row.setdefault('tool', now)
            if fn.get('name'):
                row['names'].append(fn['name'])
            call = row.setdefault('requests',{}).setdefault(tool.get('index',0), ['', ''])
            call[0] += fn.get('name') or ''
            arg = fn.get('arguments') or ''
            call[1] += arg if isinstance(arg,str) else json.dumps(arg)
        if choice.get('finish_reason'):
            row['finish'] = choice['finish_reason']
    ts = event.get('timings')
    if ts:
        row.update(cached=ts.get('cache_n'), new=ts.get('prompt_n'), generated=ts.get('predicted_n'),
                   prefill_ms=ts.get('prompt_ms'), decode_ms=ts.get('predicted_ms'))


@contextlib.contextmanager
def relay(model, allowed, check, direct=False, capture=False):
    with ThreadingHTTPServer((HOST, PROXY), Relay) as server:
        server.model = model
        server.allowed = set(allowed) | BRIDGES
        server.initial = set(allowed) if direct else BRIDGES
        server.check = check
        server.capture = capture
        server.last_prompt = None
        server.denied = False
        server.calls = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join(timeout=2)
