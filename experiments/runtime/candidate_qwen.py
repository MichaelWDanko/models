"""Restricted Qwen3.6 35B partial-residency candidates for phase2.batch.

Use factory('Q3') or factory('Q4') in study_runtime.session, thinking off.
The caller owns the pressure monitor, preflight and single-server constraint.
"""
from contextlib import contextmanager
import hashlib
import http.client
import inspect
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile
import time

from experiments.runtime import candidate_server
from experiments.runtime import study_omlx as server
from experiments.runtime import study_runtime as runtime


WEIGHTS = Path.home() / 'Models/mlx/qwen3.6'
METADATA = ('chat_template.jinja', 'config.json', 'generation_config.json', 'merges.txt',
            'model.safetensors.index.json', 'preprocessor_config.json',
            'tokenizer.json', 'tokenizer_config.json', 'vocab.json')
# Metadata and tensor header SHA-256, shard lengths, expected expert bytes saved.
# These identify a layout. They are not full payload checksums.
PINS = {
    'Q3': ('6e540f3379271fe7f551ef5033054c5a3a03c1a4b4bc7941c3ba9380408a1999',
           (5298857587, 5324908982, 5355518986, 2524723996), 6933708800),
    'Q4': ('d0377c31f1fcf292f9bd21437ca351502da1963c70c8e9bda29b548aed9c54cb',
           (5211989445, 5254772279, 5249333242, 5249333112, 1889516649), 8742502400),
}
SETTINGS = dict(model_type_override='llm', max_context_window=65536,
                enable_thinking=False, forced_ct_kwargs=['enable_thinking'],
                trust_remote_code=False, moe_expert_offload_enabled=True,
                moe_expert_offload_resident_fraction=0.55)


def _inputs(source, precision):
    expected, sizes, _ = PINS[precision]
    shards = {f'model-{i:05d}-of-{len(sizes):05d}.safetensors': size
              for i, size in enumerate(sizes, 1)}
    digest = hashlib.sha256()
    paths = []
    for name in sorted((*METADATA, *shards)):
        path = source / name
        if path.resolve() != path or not path.is_file():
            raise RuntimeError('expected original local Qwen files')
        digest.update(name.encode() + b'\0')
        if name in shards:
            with path.open('rb') as stream:
                length = int.from_bytes(stream.read(8), 'little')
                if not 0 < length < 2**22 or path.stat().st_size != shards[name]:
                    raise RuntimeError('Qwen shard size or header mismatch')
                stream.seek(0)
                digest.update(stream.read(8 + length))
        else:
            if path.stat().st_size > 2**24:
                raise RuntimeError('oversized Qwen metadata')
            digest.update(path.read_bytes())
        paths.append(path)
    if digest.hexdigest() != expected:
        raise RuntimeError('Qwen metadata or tensor header changed')
    return paths


def _install_checks(engine, offload, model_dir, savings):
    """Child process only. Abort a silent fallback before weight materialization."""
    from pathlib import Path
    start = engine.start
    wrap = offload.apply_moe_expert_offload

    async def checked_start(self):
        ms = self._model_settings
        if (Path(self._model_name) != model_dir or self._trust_remote_code
                or not ms.moe_expert_offload_enabled or ms.moe_expert_offload_resident_fraction != .55
                or ms.enable_thinking is not False or ms.max_context_window != 65536
                or ms.max_tool_result_tokens or ms.mtp_enabled):
            raise RuntimeError('Qwen settings rejected before load')
        return await start(self)

    def checked_wrap(model, path, fraction, **kwargs):
        if Path(path) != model_dir or fraction != .55:
            raise RuntimeError('unexpected expert offload request')
        layers = wrap(model, path, fraction, **kwargs)
        caches = offload.moe_offload_caches(model)
        if (layers != 40 or len(caches) != 40
                or any((c.capacity, c.n_experts) != (141, 256) for c in caches)
                or sum(c.expert_bytes * (256 - 141) for c in caches) != savings):
            raise RuntimeError('refusing incomplete Qwen expert offload')
        return layers

    engine.start = checked_start
    offload.apply_moe_expert_offload = checked_wrap


def _entry(model_name, savings):
    from pathlib import Path
    from omlx import __version__, cli
    from omlx.engine import BatchedEngine
    from omlx.patches import moe_expert_offload as offload
    from omlx.patches.moe_offload_compat import moe_offload_compatibility
    folder = Path.cwd() / 'models' / model_name
    full = sum(p.stat().st_size for p in folder.glob('*.safetensors'))
    if (__version__ != '0.8.7' or not moe_offload_compatibility(folder)[0]
            or offload.estimate_offload_admission_bytes(folder, full, .55) != full - savings):
        raise RuntimeError('incompatible Qwen offload estimate')
    _install_checks(BatchedEngine, offload, folder, savings)
    cli.main()


def _prepare(home, model, precision):
    if not (server.RUNTIME / 'bin/python').is_file() or shutil.disk_usage(home).free < 60 * 2**30:
        raise RuntimeError('missing oMLX runtime or disk headroom')
    base, cache, folder = home / 'state', home / 'ssd', home / 'models' / model
    base.mkdir()
    cache.mkdir()
    folder.mkdir(parents=True)
    paths = _inputs(WEIGHTS / model, precision)
    for path in paths:
        (folder / path.name).symlink_to(path)
    (base / 'model_settings.json').write_text(json.dumps(dict(version=4, models={model: SETTINGS})))
    (base / 'settings.json').write_text(json.dumps(dict(
        server=dict(cors_origins=['http://localhost']), usage=dict(usage_history=False))))
    script = home / 'checked_start.py'
    script.write_text(inspect.getsource(_install_checks) + inspect.getsource(_entry)
                      + f"\nif __name__ == '__main__':\n    _entry({model!r}, {PINS[precision][2]})\n")
    inputs = ' '.join(f'(literal {json.dumps(str(p))})' for p in paths)
    root = json.dumps(str(home))
    policy = home / 'server.sb'
    policy.write_text(f"""(version 1)
(allow default)
(deny network*)
(allow network-bind network-inbound (local ip "localhost:{server.PORT}"))
(allow network-bind network-inbound (local unix-socket (subpath {root})))
(allow network-outbound (remote unix-socket (subpath {root})))
(deny file-write*)
(allow file-write* (subpath {root}) (literal "/dev/null") (literal "/dev/tty"))
(deny file-read-data (subpath "/Users") (subpath "/private/tmp") (subpath "/private/var/folders"))
(allow file-read-data (subpath {root}) (subpath {json.dumps(str(server.RUNTIME))}) {inputs})
(deny appleevent-send)
""")
    env = dict(PATH='/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin',
               HOME=str(home), TMPDIR=str(home), HF_HUB_OFFLINE='1', OMLX_HEADLESS='1',
               TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
               NO_PROXY='127.0.0.1,localhost', TOKENIZERS_PARALLELISM='false')
    cmd = ['/usr/bin/sandbox-exec', '-f', str(policy), str(server.RUNTIME / 'bin/python'),
           '-I', '-B', str(script), 'serve', '--headless', '--no-hf-cache',
           '--base-path', str(base), '--model-dir', str(folder.parent),
           '--host', server.HOST, '--port', str(server.PORT), '--max-concurrent-requests', '1',
           '--memory-guard', 'aggressive', '--paged-ssd-cache-dir', str(cache),
           '--paged-ssd-cache-max-size', '3GB', '--hot-cache-max-size', '512MB',
           '--hot-cache-write-through']
    return cmd, env


def _verify(health, pid, home, model, precision):
    listeners = server.read('/usr/sbin/lsof', '-nP', '-a', '-p', str(pid), '-iTCP',
                            '-sTCP:LISTEN', '-Fn').splitlines()
    if (health['status'] != 'healthy' or health['pid'] != pid or health['mcp']
            or [s for s in listeners if s.startswith('n')] != [f'n{server.HOST}:{server.PORT}']):
        raise RuntimeError('unexpected oMLX server, listener or MCP configuration')
    row, = [r for r in server._api('/v1/models/status')['models'] if r['id'] == model]
    if (row['model_type'] != 'llm' or row['engine_type'] != 'batched'
            or row['max_context_window'] != 65536 or row['loaded']
            or Path(row['model_path']).resolve() != home / 'models' / model):
        raise RuntimeError('wrong Qwen engine, model or context')
    base = home / 'state'
    settings = json.loads((base / 'settings.json').read_text())
    cache = settings['cache']
    ms = json.loads((base / 'model_settings.json').read_text())['models'][model]
    if (any(ms.get(k) != v for k, v in SETTINGS.items()) or ms.get('max_tool_result_tokens')
            or settings['scheduler']['max_concurrent_requests'] != 1
            or settings['memory']['memory_guard_tier'] != 'aggressive'
            or not settings['memory']['prefill_memory_guard']
            or Path(cache['ssd_cache_dir']) != home / 'ssd' or not cache['enabled']
            or cache['ssd_cache_max_size'] != '3GB' or cache['hot_cache_max_size'] != '512MB'
            or not cache['hot_cache_write_through'] or any(server.counters().values())):
        raise RuntimeError('unexpected Qwen settings or initial counters')
    ceiling = health['engine_pool']['final_ceiling']
    estimate = (row['text_only_size'] or row['estimated_size']) - PINS[precision][2]
    if not 0 < estimate < ceiling:
        raise RuntimeError(f'Qwen admission exceeds ceiling ({estimate} vs {ceiling} bytes)')
    return dict(admission_bytes=estimate, ceiling_bytes=ceiling)


def _finish(home, model):
    counts = server.counters()
    if not counts['requests']:
        raise RuntimeError('no Qwen requests observed')
    # Probe only after the cold request. Qwen closes the empty think block when off.
    probe = dict(model=model, messages=[dict(role='user', content='Look up the sample.')],
                 tools=[dict(type='function', function=dict(
                     name='lookup', description='Look up a sample',
                     parameters=dict(type='object', properties={})))],
                 chat_template_kwargs=dict(enable_thinking=False))
    result = server._api('/v1/tokenize', probe)
    tokens = result['tokens']
    if (result['max_model_len'] != 65536 or 248058 not in tokens
            or tokens[-7:] != [248045, 74455, 198, 248068, 271, 248069, 271]):
        raise RuntimeError('wrong Qwen thinking or tool template')
    log = (home / 'state/logs/server.log').read_text(errors='replace')
    if log.count('moe expert offload: wrapped 40 layers at 55.0% residency') != 1:
        raise RuntimeError('unverified Qwen layer count or expert fraction')
    events = re.findall(r'MoE offload: request=\S+ hit_rate=\S+ hits=(\d+) misses=(\d+) '
                        r'fetched=([\d.]+) MB prompt=\d+ output=\d+', log)
    if len(events) != counts['requests'] or not any(int(m) for _, m, _ in events):
        raise RuntimeError('incomplete Qwen expert telemetry')
    return dict(**counts, expert_hits=sum(int(h) for h, _, _ in events),
                expert_misses=sum(int(m) for _, m, _ in events),
                fetched_MB=round(sum(float(b) for _, _, b in events), 1))


def factory(precision, *, telemetry=None):
    """Provide a phase2.batch factory. Optional telemetry receives a numeric summary."""
    if precision not in PINS:
        raise ValueError('use Q3 or Q4')
    model = f'Qwen3.6-35B-A3B-UD-{precision}_K_XL-mlx'

    @contextmanager
    def serve(guard, root, thinking):
        if thinking is not False or guard.child is not None or guard.trace is not None:
            raise RuntimeError('Qwen requires thinking off and an idle server guard')
        with tempfile.TemporaryDirectory(prefix='study-qwen-', dir=root) as folder:
            home = Path(folder).resolve()
            command, env = _prepare(home, model, precision)
            guard.quiet(10)
            runtime.strict(guard)
            guard.phase = 'omlx-startup'
            with (home / 'startup.log').open('wb') as log:
                start = time.monotonic()
                child = sp.Popen(command, cwd=home, env=env, stdin=sp.DEVNULL,
                                 stdout=log, stderr=sp.STDOUT, start_new_session=True)
                guard.child = child
                # phase1.verify and runtime.smoke both use this single-server ID.
                previous = server.MODEL
                try:
                    server.MODEL = model
                    while time.monotonic() - start < 100:
                        runtime.strict(guard)
                        try:
                            health = server._api('/health')
                        except (OSError, http.client.HTTPException):
                            time.sleep(.2)
                            continue
                        stats = _verify(health, child.pid, home, model, precision)
                        guard.startup_s = round(time.monotonic() - start, 3)
                        break
                    else:
                        raise RuntimeError('Qwen readiness timeout')
                    guard.quiet()
                    runtime.strict(guard)
                    with candidate_server.native("qwen36"):
                        yield model
                    guard.quiet()
                    runtime.strict(guard)
                    stats.update(_finish(home, model))
                    runtime.strict(guard)
                    if telemetry:
                        telemetry(stats)
                finally:
                    server.MODEL = previous
                    guard.child = None
                    runtime.stop(child)
    return serve
