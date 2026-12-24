"""Single-use, loopback-only Gemma 4 text server for the matched Hermes study.

The caller owns a running pressure.Guard and the Hermes process. Enter only
after preflight. Do not stop the guard until the server context has exited.
"""
from contextlib import contextmanager
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time

from experiments.runtime.pressure import read


MODEL = 'gemma-4-26b-a4b-it-4bit'
WEIGHTS = Path.home() / 'Models/mlx/gemma4' / MODEL
RUNTIME = Path.home() / '.local/opt/omlx-0.8.7'
HOST, PORT = '127.0.0.1', 19856
CONTEXT = 65536
TEMPLATE_SHA256 = '2dfbfc7d538912f4ea11d29d85b4e25d7bc26386e53f57529f1d707c28b5828c'
SHARD_BYTES = (5275612587, 5296718232, 5036507755)


def _prepare(home, thinking):
    """Expose only the model inputs, with a fresh settings and cache directory."""
    if type(thinking) is not bool:
        raise ValueError('explicit thinking mode required')
    if hashlib.sha256((WEIGHTS / 'chat_template.jinja').read_bytes()).hexdigest() != TEMPLATE_SHA256:
        raise RuntimeError('review changed Gemma template before rerunning')
    if not (RUNTIME / 'bin/python').is_file() or shutil.disk_usage(home).free < 60 * 2**30:
        raise RuntimeError('missing oMLX runtime or disk headroom')
    base = home / 'state'
    model = home / 'models' / MODEL
    base.mkdir()
    model.mkdir(parents=True)
    cache = home / 'ssd'
    cache.mkdir()
    names = ['config.json', 'generation_config.json', 'chat_template.jinja',
             'model.safetensors.index.json', 'tokenizer.json', 'tokenizer_config.json',
             'processor_config.json']
    for i, size in enumerate(SHARD_BYTES, 1):
        name = f'model-{i:05d}-of-00003.safetensors'
        if (WEIGHTS / name).stat().st_size != size:
            raise RuntimeError('unexpected Gemma shard size')
        names.append(name)
    for name in names:
        source = WEIGHTS / name
        if not source.is_file() or source.is_symlink():
            raise RuntimeError(f'expected local Gemma file: {name}')
        (model / name).symlink_to(source)
    settings = dict(model_type_override='llm', max_context_window=CONTEXT,
                    enable_thinking=thinking, forced_ct_kwargs=['enable_thinking'],
                    trust_remote_code=False)
    (base / 'model_settings.json').write_text(json.dumps(dict(version=4, models={MODEL: settings})))
    (base / 'settings.json').write_text(json.dumps(dict(
        server=dict(cors_origins=['http://localhost']), usage=dict(usage_history=False))))
    # Network defaults exclude outbound traffic. Permit only the owned listener
    # and process-local UNIX sockets. The model folder remains read-only.
    def q(path):
        return json.dumps(str(path))

    inputs = ' '.join(f'(literal {q(WEIGHTS / name)})' for name in names)
    policy = home / 'server.sb'
    policy.write_text(f"""(version 1)
(allow default)
(deny network*)
(allow network-bind network-inbound (local ip "localhost:{PORT}"))
(allow network-bind network-inbound (local unix-socket (subpath {q(home)})))
(allow network-outbound (remote unix-socket (subpath {q(home)})))
(deny file-write*)
(allow file-write* (subpath {q(home)}) (literal "/dev/null") (literal "/dev/tty"))
(deny file-read-data (subpath "/Users") (subpath "/private/tmp") (subpath "/private/var/folders"))
(allow file-read-data (subpath {q(home)}) (subpath {q(RUNTIME)}) {inputs})
(deny appleevent-send)
""")
    env = dict(PATH='/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin',
               HOME=str(home), TMPDIR=str(home), HF_HUB_OFFLINE='1',
               TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
               NO_PROXY='127.0.0.1,localhost', TOKENIZERS_PARALLELISM='false')
    cmd = ['/usr/bin/sandbox-exec', '-f', str(policy), str(RUNTIME / 'bin/python'),
           '-I', '-B', '-m', 'omlx.cli', 'serve', '--headless', '--no-hf-cache',
           '--base-path', str(base), '--model-dir', str(model.parent),
           '--host', HOST, '--port', str(PORT), '--max-concurrent-requests', '1',
           '--memory-guard', 'balanced', '--paged-ssd-cache-dir', str(cache),
           '--paged-ssd-cache-max-size', '9GB', '--hot-cache-max-size', '512MB',
           '--hot-cache-write-through']
    return cmd, env


def _api(path, payload=None):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=5)
    try:
        if payload is None:
            conn.request('GET', path)
        else:
            conn.request('POST', path, json.dumps(payload).encode(), {'Content-Type': 'application/json'})
        reply = conn.getresponse()
        if path == '/health' and reply.status == 503:
            raise ConnectionError('oMLX starting')
        if reply.status != 200:
            raise RuntimeError(f'oMLX {path} HTTP {reply.status}')
        return json.loads(reply.read())
    finally:
        conn.close()


def counters():
    """Process totals for comparison with sums of chat stream usage records."""
    status = _api('/api/status')
    if (status['version'] != '0.8.7' or status['models_discovered'] != 1
            or status['default_model'] != MODEL
            or status['loaded_models'] != ([MODEL] if status['total_requests'] else [])):
        raise RuntimeError('unexpected oMLX server or model')
    return dict(requests=status['total_requests'], prompt=status['total_prompt_tokens'],
                cached=status['total_cached_tokens'], generated=status['total_completion_tokens'])


def _verify(health, pid, home, thinking):
    listeners = read('/usr/sbin/lsof', '-nP', '-a', '-p', str(pid), '-iTCP',
                     '-sTCP:LISTEN', '-Fn').splitlines()
    if (health['pid'] != pid or health['mcp'] or health['engine_pool']['final_ceiling'] <= 0
            or [s for s in listeners if s.startswith('n')] != [f'n{HOST}:{PORT}']):
        raise RuntimeError('unexpected listener, MCP configuration or memory policy')
    rows = _api('/v1/models/status')['models']
    model, = [m for m in rows if m['id'] == MODEL]
    if (model['model_type'] != 'llm' or model['engine_type'] != 'batched'
            or model['max_context_window'] != CONTEXT
            or Path(model['model_path']).resolve() != home / 'models' / MODEL):
        raise RuntimeError('wrong oMLX engine, model or context')
    base = home / 'state'
    settings = json.loads((base / 'settings.json').read_text())
    cache = settings['cache']
    ms = json.loads((base / 'model_settings.json').read_text())['models'][MODEL]
    if (ms['enable_thinking'] is not thinking or 'enable_thinking' not in ms['forced_ct_kwargs']
            or ms.get('trust_remote_code') or ms.get('max_tool_result_tokens')
            or settings['scheduler']['max_concurrent_requests'] != 1
            or settings['memory']['memory_guard_tier'] != 'balanced'
            or not settings['memory']['prefill_memory_guard']
            or Path(cache['ssd_cache_dir']) != home / 'ssd' or not cache['enabled']
            or cache['ssd_cache_max_size'] != '9GB' or cache['hot_cache_max_size'] != '512MB'
            or not cache['hot_cache_write_through'] or any(counters().values())):
        raise RuntimeError('unexpected oMLX settings or initial counters')


def verify_template(thinking):
    """Check markers rendered by the loaded engine without generating any tokens."""
    probe = dict(model=MODEL, messages=[dict(role='user', content='Look up the sample.')],
                 tools=[dict(type='function', function=dict(
                     name='lookup', description='Look up a sample',
                     parameters=dict(type='object', properties={})))],
                 return_token_strs=True, chat_template_kwargs=dict(enable_thinking=thinking))
    result = _api('/v1/tokenize', probe)
    tokens = result['token_strs']
    if (result['max_model_len'] != CONTEXT or not tokens or '<|tool>' not in tokens
            or ('<|think|>' in tokens) != thinking
            or (tokens[-1] == '<channel|>') == thinking):
        raise RuntimeError('oMLX thinking or tool template verification failed')


@contextmanager
def serve(guard, root: Path, thinking: bool):
    """Yield a Gemma model ID. Only this context's child and temporary files are owned."""
    if guard.child is not None:
        raise RuntimeError('guard already owns a process')
    with tempfile.TemporaryDirectory(prefix='study-omlx-', dir=root) as folder:
        home = Path(folder).resolve()
        command, env = _prepare(home, thinking)
        guard.quiet(10)
        guard.phase = 'omlx-startup'
        with (home / 'startup.log').open('wb') as log:
            start = time.monotonic()
            child = sp.Popen(command, cwd=home, env=env, stdin=sp.DEVNULL,
                             stdout=log, stderr=sp.STDOUT, start_new_session=True)
            guard.child = child
            try:
                deadline = start + 100
                while time.monotonic() < deadline:
                    if child.poll() is not None and not guard.failure:
                        # Keep raw process logs temporary even when the host rejects startup.
                        data = (home / 'startup.log').read_bytes()
                        tags = ('sandbox-exec:', 'Operation not permitted', 'Permission denied',
                                'Configuration error', 'ModuleNotFoundError', 'ImportError',
                                'ValueError', 'AttributeError', 'RuntimeError', 'Metal',
                                'Address already in use', 'FileNotFoundError')
                        hints = [tag for tag in tags if tag.encode() in data]
                        raise RuntimeError(f'oMLX exited during startup ({child.returncode}): {hints}')
                    guard.check()
                    try:
                        health = _api('/health')
                    except (OSError, http.client.HTTPException):
                        time.sleep(.2)
                        continue
                    if health.get('status') != 'healthy':
                        raise RuntimeError('oMLX failed health check')
                    _verify(health, child.pid, home, thinking)
                    guard.startup_s = round(time.monotonic() - start, 3)
                    break
                else:
                    raise RuntimeError('oMLX readiness timeout')
                guard.quiet()
                yield MODEL
                guard.quiet()
                if counters()['requests']:
                    # Tokenization would otherwise warm the lazily loaded model.
                    verify_template(thinking)
                guard.check()
            finally:
                guard.child = None
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=10)
                    except sp.TimeoutExpired:
                        child.kill()
                        child.wait()
