"""One local study server. No profile changes, no online inference or raw output."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import tempfile
import time

from experiments.runtime import checkpoints as cp
from experiments.runtime import pressure

EXPERIMENTS_DIR = Path(__file__).resolve().parents[1]
PORT = 19856
LIMIT = 1536
HOST = '127.0.0.1'


def settings(data, thinking, model, *, limit=LIMIT):
    if data.get('model') != model or not data.get('stream'):
        raise ValueError('unexpected model or transport')
    body = {k: data[k] for k in ('messages','tools','model','tool_choice','stream') if k in data}
    body.update(chat_template_kwargs={'enable_thinking': bool(thinking)}, max_tokens=limit,
                temperature=0, seed=719, stream_options={'include_usage': True})
    return body


def preflight():
    pressure.self_test()
    if not cp.WEIGHTS.is_file() or not cp.WRAPPER.is_file() or shutil.disk_usage(EXPERIMENTS_DIR).free < 60*2**30:
        raise RuntimeError('missing runtime, model or disk headroom')
    listening = pressure.read('/usr/sbin/lsof', '-nP', '-iTCP', '-sTCP:LISTEN', '-Fpcn')
    if re.search(r'^c(llama-server|omlx)|^n.*:(808[0-9]|8090|11434|18473|1984[34]|1985[67]|19866)$', listening, re.M):
        raise RuntimeError('existing listener, leave it alone')
    if 'AC Power' not in pressure.read('/usr/bin/pmset', '-g', 'batt'):
        raise RuntimeError('AC power required for matched trials')


def stop(child):
    if child and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=6)
        except sp.TimeoutExpired:
            child.kill()
            child.wait()


def ready(guard, *, model, ctx):
    start = time.monotonic()
    while time.monotonic()-start < 100:
        guard.check()
        try:
            if cp.api('/health').get('status') == 'ok':
                break
        except (OSError, http.client.HTTPException):
            pass
        time.sleep(.2)
    else:
        raise RuntimeError('owned server readiness timeout')
    listen = pressure.read('/usr/sbin/lsof','-a','-p', str(guard.child.pid), '-nP',
                           '-iTCP:'+str(PORT),'-sTCP:LISTEN','-Fn')
    if [s for s in listen.splitlines() if s.startswith('n')] != [f'n{HOST}:{PORT}']:
        raise RuntimeError('wrong server owner or interface')
    if cp.api('/v1/models')['data'][0]['id'] != model or cp.api('/props')['default_generation_settings']['n_ctx'] != ctx:
        raise RuntimeError('model ID or context mismatch')


@contextmanager
def llama(guard, root, thinking):
    env = dict(PATH='/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin', HOME=str(root),
               USER=os.environ['USER'], LLAMA_OFFLINE='1', LLAMA_HOST=HOST, LLAMA_PORT=str(PORT),
               LLAMA_CTX_SIZE='65536', LLAMA_REASONING='on' if thinking else 'off')
    cmd = [str(cp.WRAPPER), '-m', str(cp.WEIGHTS), '-a', cp.MODEL, '--cache-ram','1024',
           '--cache-type-k','q8_0','--cache-type-v','q8_0','--n-cpu-moe','12',
           '--no-repack','--ctx-checkpoints','4','--offline','--perf','--metrics',
           '--cors-origins','localhost','--no-cors-credentials','--verbose']
    with (root/'runtime.log').open('wb') as writer, (root/'runtime.log').open('rb') as trace:
        guard.phase = 'load'
        start = time.monotonic()
        guard.child = sp.Popen(cmd, env=env, stdin=sp.DEVNULL, stdout=writer, stderr=sp.STDOUT)
        ready(guard,model=cp.MODEL,ctx=65536)
        startup = trace.read()
        if b'MTL0 KV buffer size' not in startup or b'size limit: 1024 MiB' not in startup:
            raise RuntimeError('Metal or RAM setting unverified')
        guard.startup_s = round(time.monotonic()-start,3)
        guard.settle('post-load')
        guard.trace = trace
        yield cp.MODEL


def strict(guard):
    guard.check()
    if guard.history[-1].mask != 1 or guard.history[-1].out != guard.history[0].out:
        raise RuntimeError('pressure or paging during active study')
    if not guard.history[-1].external_power:
        raise RuntimeError('power source changed')


@contextmanager
def session(runtime, thinking, report, factory=None):
    if factory is None:
        if runtime == 'llama':
            factory = llama
        elif runtime == 'omlx':
            from experiments.runtime.study_omlx import serve
            factory = serve
        else:
            raise ValueError('unknown runtime')
    preflight()
    guard = pressure.Guard()
    guard.trace = None
    started = time.monotonic()
    guard.thread.start()
    with tempfile.TemporaryDirectory(prefix='agent-study-',dir='/private/tmp') as scratch:
        try:
            guard.quiet(10)
            strict(guard)
            guard.phase='load'
            start=time.monotonic()
            with factory(guard,Path(scratch),thinking) as model:
                guard.quiet()
                strict(guard)
                report['ready_s'] = getattr(guard, 'startup_s', round(time.monotonic()-start,3))
                guard.phase = 'tasks'
                yield guard, model
                guard.settle('finish')
                strict(guard)
        finally:
            guard.stop.set()
            guard.thread.join(timeout=3)
            stop(guard.child)
            report['elapsed_s'] = round(time.monotonic()-started,3)
            if guard.history:
                report['memory'] = pressure.summary(guard.history)
            if guard.failure:
                raise RuntimeError(guard.failure)
    if report['memory']['swapout_MiB'] or report['memory']['peak_mask'] != 1:
        raise RuntimeError('resource condition exceeded for comparable trial')


def smoke(guard, model, thinking):
    """Require both a tool selection and a separately observable reasoning channel when on."""
    request = settings(dict(model=model,stream=True,tools=cp.TOOLS,messages=[
        {'role':'user','content':'Use lookup_record for the ticket numbered R followed by the sum of 17 and 25. Return no prose.'}]),
        thinking,model)
    from experiments.runtime.study_proxy import row_start, exchange, proposals
    row=row_start()
    exchange(request,row,lambda:strict(guard))
    strict(guard)
    success=proposals([row])==[dict(name='lookup_record',arguments={'ticket':'R42'})]
    info={k:row.get(k) for k in ('prompt','cached','generated','reason_chars','think_marker','thought_tokens','finish')}
    print(json.dumps(dict(tool_match=success,thinking_signal='reasoning' in row,
                          elapsed=round(row['end']-row['start'],3),**info)),flush=True)
    if not success or thinking!=('reasoning' in row):
        raise RuntimeError('preflight tool or reasoning mismatch')
    if guard.trace:
        cp.evidence(guard.trace,[row['call_id']])
    else:
        from experiments.runtime.study_omlx import counters
        print(json.dumps(counters()),flush=True)


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('runtime',choices=['llama','omlx'])
    cli.add_argument('mode',choices=['off','on'])
    args=cli.parse_args()
    signal.signal(signal.SIGTERM,lambda *_:exit(143))
    report={}
    try:
        with session(args.runtime,args.mode=='on',report) as (guard,model):
            smoke(guard,model,args.mode=='on')
    finally:
        print(json.dumps(report),flush=True)
