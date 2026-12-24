"""Adapter for pinned text-only GGUF candidates on the isolated study port."""
from contextlib import contextmanager
import io
import json
import os
import re
import subprocess
import time
from unittest.mock import patch

from experiments.runtime import checkpoints
from experiments.runtime import study_runtime as runtime
from experiments.runtime import study_proxy as proxy

# Explicit chat template parameters for supported native reasoning models.
EFFORT = {'muse': 'low', 'oss-low': 'low', 'oss-medium': 'medium'}


def inputs(model_key, filename, thinking, root, context=65536, ram=1024):
    effort = EFFORT.get(model_key)
    if bool(effort) != thinking:
        raise ValueError('wrong mode for candidate')
    env = dict(PATH='/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin', HOME=str(root),
               USER=os.environ['USER'], LLAMA_OFFLINE='1', LLAMA_HOST=runtime.HOST,
               LLAMA_PORT=str(runtime.PORT), LLAMA_CTX_SIZE=str(context),
               LLAMA_REASONING='on' if thinking else 'off')
    cmd = [str(checkpoints.WRAPPER), '-m', str(filename), '-a', filename.stem,
           '--cache-ram', str(ram), '--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0',
           '--no-repack', '--ctx-checkpoints', '4', '--offline', '--perf', '--metrics',
           '--cors-origins', 'localhost', '--no-cors-credentials', '--verbose']
    if effort:
        cmd.extend(['--reasoning-effort', effort])
    return cmd, env


def factory(key, filename, context=65536, ram=1024):
    @contextmanager
    def launch(guard, root, thinking):
        cmd, env = inputs(key, filename, thinking, root, context, ram)
        with (root / 'server.log').open('wb') as writer, (root / 'server.log').open('rb') as trace:
            start = time.monotonic()
            guard.child = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL,
                                           stdout=writer, stderr=subprocess.STDOUT)
            try:
                runtime.ready(guard, model=filename.stem, ctx=context)
            except BaseException:
                # Only known error categories are safe to report.
                log = trace.read().lower()
                issues = [word.decode() for word in (b'failed to allocate', b'unknown model',
                          b'unsupported', b'unknown argument', b'cache type', b'flash attention',
                          b'out of memory', b'invalid argument', b'error loading model') if word in log]
                print('Startup indicators', issues, flush=True)
                raise
            log = trace.read()
            if b'MTL0' not in log or f'size limit: {ram} MiB'.encode() not in log:
                raise RuntimeError('Metal or RAM setting unverified')
            guard.startup_s = round(time.monotonic() - start, 3)
            guard.settle('post-load')
            guard.trace = trace
            allocation = {}
            for backend, kind, value in re.findall(
                    rb'(MTL0|CPU(?:_Mapped)?)\s+(model|KV|compute) buffer size\s*=\s*([\d.]+) MiB', log):
                name = backend.decode() + '_' + kind.decode()
                allocation[name] = round(allocation.get(name, 0) + float(value), 3)
            print('Buffer sizes MiB', allocation, flush=True)
            with native(key):
                yield filename.stem
    return launch


class FixedMedium(proxy.Relay):
    """Keep the experimental treatment constant across Hermes retry suggestions."""
    def do_POST(self):
        length = int(self.headers.get('Content-Length', '0'))
        if self.path != '/v1/chat/completions' or not 0 < length < 2**22:
            return super().do_POST()
        body = json.loads(self.rfile.read(length))
        hint = body.get('reasoning_effort')
        if hint is not None and hint != 'medium':
            if hint not in ('none', 'minimal', 'low', 'high', 'xhigh'):
                self.server.denied = 'unsupported reasoning preference'
                self.send_error(403)
                return
            print('Hermes suggested', hint, 'for a fixed medium request', flush=True)
            body['reasoning_effort'] = 'medium'
        stream = self.rfile
        try:
            raw = json.dumps(body).encode()
            self.rfile = io.BytesIO(raw)
            self.headers.replace_header('Content-Length', str(len(raw)))
            super().do_POST()
        finally:
            self.rfile = stream


@contextmanager
def native(key):
    """Apply native controls only for this one isolated server. Leave all counters intact."""
    effort = EFFORT.get(key)
    if not effort and key not in ('qwen38', 'qwen36'):
        yield
        return
    original = proxy.observe
    forward = proxy.exchange

    def settings(data, thinking, model):
        if data.get('model') != model:
            raise RuntimeError('unexpected candidate model')
        single = not data.get('stream') and key in ('oss-medium', 'qwen38', 'qwen36')
        body = runtime.settings(dict(data, stream=True) if single else data, thinking, model)
        if single:
            body['_single_reply'] = True
        if effort:
            body['chat_template_kwargs'] = dict(reasoning_effort=effort)
            body['reasoning_effort'] = effort
        return body

    def exchange(request, row, check, sink=None):
        if not request.pop('_single_reply', False):
            return forward(request, row, check, sink)
        # Same streamed upstream request, identity, cap, tool list and counter validation.
        # Translate the completed public answer for a nonstreaming Hermes retry.
        print('Single response requested for the same model', flush=True)
        forward(request, row, check)
        check()
        data = single_reply(request['model'], row)
        sink.send_response(200)
        sink.send_header('Content-Type', 'application/json')
        sink.send_header('Content-Length', str(len(data)))
        sink.end_headers()
        sink.wfile.write(data)

    def observe(row, event):
        original(row, event)
        if not effort:
            return
        prompt = (event.get('__verbose') or {}).get('prompt')
        # The Gemma marker has no meaning in Harmony or Muse templates.
        row.pop('think_marker', None)
        if isinstance(prompt, str):
            marker = 'Reasoning strength: 8.' if key == 'muse' else 'Reasoning: ' + effort
            if marker not in prompt:
                raise RuntimeError('unexpected effort in formatted input')
            row['effort_confirmed'] = True
        usage = event.get('usage') or {}
        details = usage.get('prompt_tokens_details') or {}
        for field, count in (('generated', usage.get('completion_tokens')),
                           ('cached', details.get('cached_tokens'))):
            if count is not None and field in row and count != row[field]:
                raise RuntimeError('usage and timing counts differ')

    handler = FixedMedium if key == 'oss-medium' else proxy.Relay
    with (patch.object(proxy, 'settings', settings), patch.object(proxy, 'observe', observe),
          patch.object(proxy, 'exchange', exchange), patch.object(proxy, 'Relay', handler)):
        yield


def single_reply(model, row):
    """Assemble the public portions of a complete streamed response. No tool execution."""
    if not row.get('done'):
        raise ValueError('incomplete response')
    message = dict(role='assistant', content=row['answer'])
    if row.get('requests'):
        message['tool_calls'] = [
            dict(id=f"call_{row['call_id']}_{i}", type='function',
                 function=dict(name=name, arguments=args))
            for i, (name, args) in row['requests'].items()]
    obj = dict(id=row['call_id'], model=model, object='chat.completion', created=int(time.time()),
               choices=[dict(index=0, message=message, finish_reason=row['finish'])],
               usage=dict(prompt_tokens=row['prompt'], completion_tokens=row['generated'],
                          total_tokens=row['prompt'] + row['generated']))
    return json.dumps(obj).encode()
