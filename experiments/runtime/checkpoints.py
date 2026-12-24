"""Run one local Gemma trial on an idle Mac. See ../../Docs/Runtime-Audit/BENCHMARKS.md for usage."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time

from experiments.runtime.pressure import Guard, clock, read, self_test, summary

HOST, PORT = '127.0.0.1', 19856
MODEL = 'gemma-4-26B-A4B-it-Q4_K_M'
WEIGHTS = Path.home() / 'Models/gguf/gemma4' / MODEL / (MODEL + '.gguf')
WRAPPER = Path.home() / '.local/opt/llama-1.2.0-local/start-llama-stable.sh'
TOOLS = [{'type': 'function', 'function': {'name': 'lookup_record',
          'description': 'Get the current status for a ticket.',
          'parameters': {'type': 'object', 'properties': {'ticket': {'type': 'string'}},
                         'required': ['ticket'], 'additionalProperties': False}}}]


def emit(**data):
    print(json.dumps(data, separators=(',', ':')), flush=True)


def api(path):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=3)
    try:
        conn.request('GET', path)
        response = conn.getresponse()
        return json.loads(response.read()) if response.status == 200 else {}
    finally:
        conn.close()


def verify_full_window(args, startup=None):
    """Keep full sliding-window storage inside the screened shapes on this 32 GiB host."""
    if not args.swa_full:
        return
    if not (args.no_repack and args.cpu_moe>=12 and args.count=='4' and not args.e4b
            and ((args.ctx==16384 and (args.q8 or args.q4))
                 or (args.ctx==65536 and args.q4 and args.cpu_moe>=18))):
        raise ValueError('full SWA requires a screened partial CPU shape and quantized KV')
    if startup is not None:
        kv = 'q4_0' if args.q4 else 'q8_0'
        if (not re.search(r'creating +SWA KV cache, size = '+str(args.ctx)+r' cells',startup)
                or f'K ({kv})' not in startup or f'V ({kv})' not in startup):
            raise RuntimeError('full sliding-window allocation or KV type unverified')


def serve(guard, log, args):
    env = dict(PATH='/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin',
               HOME=str(Path.home()), USER=os.environ['USER'], LLAMA_OFFLINE='1',
               LLAMA_HOST=HOST, LLAMA_PORT=str(PORT), LLAMA_CTX_SIZE=str(args.ctx))
    command = [str(WRAPPER), '-m', str(WEIGHTS), '-a', MODEL, '--cache-ram', str(args.ram),
               '--perf', '--metrics', '--offline', '--cors-origins', 'localhost',
               '--no-cors-credentials', '--verbose']
    if args.no_repack:
        command += ['--no-repack']
    if args.cpu_moe:
        command += ['--n-cpu-moe', str(args.cpu_moe)]
    if args.swa_full:
        command += ['--swa-full']
    if args.q4:
        command += ['--cache-type-k', 'q4_0', '--cache-type-v', 'q4_0']
    if args.q8:
        command += ['--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0']
    if args.count != 'default':
        command += ['--ctx-checkpoints', args.count]
    guard.phase = 'load'
    start = clock()
    guard.child = sp.Popen(command, env=env, stdout=log, stderr=sp.STDOUT, stdin=sp.DEVNULL)
    while clock() - start < 100:
        guard.check()
        try:
            if api('/health').get('status') == 'ok':
                break
        except (OSError, http.client.HTTPException):
            pass
        time.sleep(.2)
    else:
        raise RuntimeError('readiness timeout')
    pid = guard.child.pid
    listeners = read('/usr/sbin/lsof', '-nP', '-a', '-p', str(pid),
                     '-iTCP:' + str(PORT), '-sTCP:LISTEN', '-Fn').splitlines()
    if [s for s in listeners if s.startswith('n')] != ['n%s:%d' % (HOST, PORT)]:
        raise RuntimeError('unexpected listener')
    if api('/v1/models')['data'][0]['id'] != MODEL or (
            api('/props')['default_generation_settings']['n_ctx'] != args.ctx):
        raise RuntimeError('wrong model or context')
    emit(verified_pid=pid, load_s=round(clock() - start, 3))
    guard.settle('post-load')


def stream(messages, tools):
    body = dict(model=MODEL, messages=messages, temperature=0, seed=42,
                max_tokens=48 if tools else 12, stream=True, stream_options={'include_usage': True})
    if tools:
        body['tools'] = TOOLS
    return send_chat(json.dumps(body).encode())


def send_chat(raw):
    # The bytes may only originate here or in the isolated loopback relay.
    body = json.loads(raw)
    if not body.get('stream') or body.get('model') != MODEL:
        raise ValueError('unexpected synthetic replay target')
    conn = http.client.HTTPConnection(HOST, PORT, timeout=450)
    text = name = arguments = ''
    usage, timing, times = {}, {}, {}
    call_id = None
    start = clock()
    try:
        conn.request('POST', '/v1/chat/completions', raw, {'Content-Type': 'application/json'})
        response = conn.getresponse()
        times['headers'] = round(clock() - start, 4)
        if response.status != 200:
            raise RuntimeError('HTTP %d' % response.status)
        for line in response:
            if not line.startswith(b'data:'):
                continue
            if line[5:].strip() == b'[DONE]':
                break
            event = json.loads(line[5:])
            if 'error' in event:
                raise RuntimeError('stream error')
            if event.get('id'):
                if call_id and call_id!=event['id']:
                    raise RuntimeError('response identity changed')
                call_id=event['id']
            usage.update(event.get('usage') or {})
            timing.update(event.get('timings') or {})
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                visible = delta.get('content') or ''
                text += visible
                tool = ''
                for part in delta.get('tool_calls') or []:
                    fn = part.get('function', {})
                    if part.get('index', 0) != 0:
                        raise RuntimeError('unexpected extra call')
                    name += fn.get('name') or ''
                    arguments += fn.get('arguments') or ''
                    tool += (fn.get('name') or '') + (fn.get('arguments') or '')
                for key, value in [('visible', visible), ('tool', tool),
                                   ('reasoning', delta.get('reasoning_content') or delta.get('reasoning') or '')]:
                    if value.strip():
                        now = round(clock() - start, 4)
                        times.setdefault(key, now)
                        times.setdefault('first', now)
                        times['last'] = now
        times['total'] = round(clock() - start, 4)
    finally:
        conn.close()
    if 'first' not in times:
        raise RuntimeError('no generated output')
    cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens', timing.get('cache_n'))
    if not call_id:
        raise RuntimeError('missing local response ID')
    result=ChatTimings(**times, tokens=usage.get('prompt_tokens',cached+timing['prompt_n']
                      if cached is not None and 'prompt_n' in timing else None), cached=cached,
                processed=timing.get('prompt_n'), prefill_ms=timing.get('prompt_ms'),
                output=usage.get('completion_tokens',timing.get('predicted_n')))
    result.call_id=call_id
    return result,text.strip(),name,arguments


class ChatTimings(dict):
    # Exclude the ephemeral correlation ID from emitted test results.
    call_id=None


def direct_evidence(trace, result):
    measured=evidence(trace,[result.call_id])
    call=measured['server_calls'][0]
    if [call[0],call[1],call[3]]!=[result['cached'],result['processed'],result['output']]:
        raise RuntimeError('trace and API token counts differ')
    return measured


def trace_calls(raw):
    # Both the final generated chunk and the usage chunk may carry the same timings.
    calls = {}
    for line in raw.splitlines():
        if '"timings":' not in line:
            continue
        identifier = re.search(r'"id":"(chatcmpl-[^"]+)"', line)
        payload = re.search(r'"timings":(\{[^}]+\})', line)
        if identifier and payload:
            t = json.loads(payload[1])
            calls[identifier[1]] = [t.get(k) for k in (
                'cache_n', 'prompt_n', 'prompt_ms', 'predicted_n', 'predicted_ms')]
    return calls


def evidence(log,expected=None,timeout=2.0):
    """Wait for the exact loopback completions, allowing for a delayed server log flush."""
    prior=getattr(log,'_seen_calls',set())
    if expected is not None and (not expected or not all(expected) or len(set(expected))!=len(expected)
                                 or set(expected)&prior):
        raise RuntimeError('missing, duplicate or stale request identity')
    raw=''
    deadline=clock()+timeout
    while True:
        raw+=log.read().decode('utf-8','replace')
        calls={key:value for key,value in trace_calls(raw).items() if key not in prior}
        if expected is None or list(calls)==expected:
            break
        if set(calls)-set(expected) or clock()>=deadline:
            raise RuntimeError(f'trace identity mismatch, expected {len(expected)}, saw {len(calls)}, '
                               f'matched {len(set(expected)&set(calls))}')
        time.sleep(.02)
    log._seen_calls=prior|set(calls)
    created = re.findall(r'created context checkpoint (\d+) of (\d+).*?size = ([.\d]+) MiB', raw)
    return dict(server_calls=list(calls.values()), created=len(created), held=max((int(x[0]) for x in created), default=0),
                limit=max((int(x[1]) for x in created), default=None),
                largest=max((float(x[2]) for x in created), default=0),
                restored=raw.count('restored context checkpoint'),
                evicted=raw.count('erasing old context checkpoint'),
                reprocessed=raw.count('forcing full prompt re-processing'),
                ram_restore_ms=[float(v) for v in re.findall(r'prompt cache restore took ([.0-9]+) ms',raw)],
                too_large=len(re.findall(r'prompt state size .* exceeds cache size limit', raw)),
                skipped_MiB=[float(v) for v in re.findall(r'prompt state size ([.0-9]+) MiB exceeds cache size limit',raw)])


def message(role, text):
    return {'role': role, 'content': text}


def records(start, count):
    return ''.join('Item %04d has a routine review pending.\n' % i for i in range(start, start + count))


def cases(turns):
    base = [message('system', 'Use the records below. Reply only with the requested value.\n'
                    'Owner: LIME. Site: ROME.\n' + records(0, 43))]
    first = base + [message('user', 'Give only the owner.')]
    yield 'cold', first, 'LIME', False
    yield 'repeat', first, 'LIME', False
    yield 'ending', base + [message('user', 'Give only the site.')], 'ROME', False
    history = first + [message('assistant', 'LIME')]
    branch = None
    for i, code in enumerate(('BLUE', 'SALT', 'FIRE', 'RAIN', 'FROST', 'PINE', 'RED', 'SUN', 'OAK', 'LAKE')[:turns]):
        if i == 2:
            branch = history
        prompt = records(100 + 30*i, 25) + 'Amendment. New owner is %s. Give only the new owner.' % code
        history = history + [message('user', prompt)]
        yield 'grow%d' % (i+1), history, code, False
        history = history + [message('assistant', code)]
    yield 'follow', history + [message('user', 'Repeat the latest owner only.')], code, False
    yield 'branch', branch + [message('user', 'Return just the latest amended owner.')], 'SALT', False
    yield 'early_edit', [message('system', base[0]['content'].replace('LIME', 'GOLD')), first[-1]], 'GOLD', False
    request = base + [message('user', 'Call lookup_record for ticket R42 now.')]
    yield 'lookup', request, None, True
    call = dict(role='assistant', content='', tool_calls=[dict(id='sim42', type='function',
                function=dict(name='lookup_record', arguments='{"ticket":"R42"}'))])
    for status in ('OPEN', 'CLOSED'):
        result = dict(role='tool', tool_call_id='sim42', content='{"status":"%s"}' % status)
        yield 'result_' + status, request + [call, result, message('user', 'Only the ticket status.')], status, True


def long_cases(rows):
    base = [message('system', 'Read this report. Output the requested word only.'),
            message('user', 'Original owner: MOSS. Site: LIMA.\n' + records(0, rows)
                    + 'Final revision supersedes the original. The owner is now RUBY.\n')]
    for key, question, answer in [('long', 'Who is the final owner?', 'RUBY'),
                                  ('long_site', 'What is the site?', 'LIMA'),
                                  ('long_old', 'Which owner was replaced?', 'MOSS')]:
        yield key, base[:1] + [message('user', base[-1]['content'] + question)], answer, False


def trial(args, metadata=None, shared=None, formatted=None):
    self_test()
    verify_full_window(args)
    if (args.direct_tools or args.catalog) and not (args.cove or args.mail):
        raise ValueError('direct-tools and catalog require cove mode')
    if args.mail and (args.cove or args.rows or args.document or args.catalog):
        raise ValueError('choose one workload')
    if args.mail:
        from experiments.agents.cove_catalog import verify
        verify(json.loads(Path(args.mail).read_text())['tools'])
    if (args.cove or args.mail) and args.ctx < 64000:
        raise ValueError('installed Hermes requires >= 64000 tokens on this route')
    if args.cove and args.rows:
        raise ValueError('choose a document or Hermes')
    if (args.rows == 2800 and args.ctx < 65536) or (args.rows == 1450 and args.ctx < 32768):
        raise ValueError('increase context or use fewer rows')
    if not WRAPPER.is_file() or not WEIGHTS.is_file() or shutil.disk_usage(WEIGHTS).free < 60*2**30:
        raise RuntimeError('missing runtime, weights or free disk headroom')
    listeners = read('/usr/sbin/lsof', '-nP', '-iTCP', '-sTCP:LISTEN', '-Fpcn')
    if re.search(r'^cllama-server|^n.*:(8080|8081|8082|8090|19856|19857|11434)$', listeners, re.M):
        raise RuntimeError('another inference or test listener exists')
    guard = Guard()
    settings = vars(args).copy()
    for key in ('mail','metadata_repo'):
        settings[key] = bool(settings.get(key))
    emit(settings=settings)
    guard.thread.start()
    try:
        guard.quiet(10)
        emit(baseline=summary(guard.history))
        with tempfile.TemporaryDirectory(prefix='gemma-check-') as folder:
            path = Path(folder) / 'trace'
            with path.open('wb') as writer, path.open('rb') as trace:
                serve(guard, writer, args)
                startup = trace.read().decode('utf-8', 'replace')
                if 'MTL0 KV buffer size' not in startup:
                    raise RuntimeError('Metal KV allocation not verified')
                verify_full_window(args,startup)
                emit(metal_kv_MiB=[float(v) for v in re.findall(
                    r'MTL0 KV buffer size = +([.0-9]+) MiB', startup) if float(v)],
                     cache_MiB=re.findall(r'prompt cache is enabled, size limit: (\d+) MiB', startup))
                if args.endurance:
                    from experiments.runtime import endurance
                    from experiments.agents import interactive
                    from functools import partial
                    probe = partial(interactive.run,metadata=metadata) if metadata else None
                    endurance.run(guard,trace,args,probe)
                elif args.mail:
                    from experiments.agents import interactive
                    interactive.repeated(guard,trace,args,metadata,shared,formatted)
                if args.cove:
                    from experiments.agents import cove
                    guard.phase = 'hermes'
                    def ready():
                        guard.check()
                        if guard.history[-1].mask != 1:
                            raise RuntimeError('warning during autonomous CLI execution')
                    for result in cove.run(MODEL, PORT, args.ctx, ready, args.rounds, args.direct_tools, args.catalog):
                        counters = evidence(trace)
                        # Tool discovery/description can require extra rounds. Report separately.
                        result['two_calls'] = len(counters['server_calls']) == 2
                        result['ok'] = result['ok'] and len(counters['server_calls']) >= 2
                        emit(**result, **counters)
                for trial_no in range(0 if args.cove or args.mail else args.rounds):
                    workload = long_cases(args.rows) if args.rows else cases(args.turns)
                    if args.document:
                        from experiments.runtime import document
                        workload = document.workload(args.document, guard)
                    for key, messages, expect, tools in workload:
                        guard.quiet()
                        guard.phase = key
                        result, answer, name, arguments = stream(messages, tools)
                        if expect is None:
                            try:
                                ok = name == 'lookup_record' and json.loads(arguments) == {'ticket': 'R42'}
                            except ValueError:
                                ok = False
                        else:
                            ok = answer == expect and not name
                        emit(case=key, iteration=trial_no, ok=ok, **result, **direct_evidence(trace,result))
                        guard.check()
                guard.settle('finish')
    finally:
        guard.stop.set()
        if guard.child and guard.child.poll() is None:
            guard.child.terminate()
            try:
                guard.child.wait(timeout=6)
            except sp.TimeoutExpired:
                guard.child.kill()
                guard.child.wait()
        guard.thread.join(timeout=3)
        emit(resource=summary(guard.history), stop=guard.failure)
        if guard.failure:
            raise RuntimeError(guard.failure)
    return summary(guard.history)


def compare_ram(args):
    # The temporary parent is constant. Independent child homes and cold servers for every arm.
    with tempfile.TemporaryDirectory(prefix='mail-compare-',dir='/private/tmp') as parent:
        reference=None
        for ram in (512,768,1024):
            formatted=[]
            options=argparse.Namespace(**{**vars(args),'ram':ram})
            result=trial(options,shared=parent,formatted=formatted)
            if not formatted or not all(formatted):
                raise RuntimeError('incomplete formatted input comparison')
            if reference is None:
                reference=formatted
            emit(ram_MiB=ram,formatted_count=len(formatted),same_inputs=reference==formatted,
                 matching_prompts=sum(a==b for a,b in zip(reference,formatted)))
            if result['peak_mask']!=1 or result['swapout_MiB'] or result['battery']<30:
                raise RuntimeError('stop RAM comparison on resource signal')


if __name__ == '__main__':
    sys.modules[__spec__.name] = sys.modules[__name__]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('count', choices=['2', '4', '8', '16', 'default'])
    parser.add_argument('--mail', help='read-only Cove catalog JSON for interactive Hermes')
    parser.add_argument('--metadata-repo',type=Path,help='reviewed local Cove Mail checkout for the four-tool native fixture')
    parser.add_argument('--alternate-accounts',action='store_true',help='vary account IDs in the 20 synthetic read cases')
    parser.add_argument('--seed', type=int, default=318)
    parser.add_argument('--ram-sweep',action='store_true',help='512, 768 and 1024 MiB with fresh servers and one controlled path')
    parser.add_argument('--interleave',action='store_true',help='use a second synthetic client before three real Hermes lookups')
    parser.add_argument('--return-check',action='store_true',help='alternate the last exact synthetic mail input and an unrelated short prompt')
    parser.add_argument('--stable-home',action='store_true',help='use one pathname with clean, independent session state')
    parser.add_argument('--mixed-mail',action='store_true',help='add client interruptions and a 20-task multi-account mock during endurance')
    parser.add_argument('--endurance',action='store_true', help='supervised two-hour mixed trial with an interactive catalog')
    parser.add_argument('--limit', type=int, default=23)
    parser.add_argument('--greeting', action='store_true', help='prepend three tightly scored greeting turns')
    parser.add_argument('--document', type=int, choices=[16384,32768])
    parser.add_argument('--e4b', action='store_true', help='smaller Gemma control, separate from 26B')
    parser.add_argument('--no-repack', action='store_true', help='avoid CPU weight repacking')
    parser.add_argument('--catalog', action='store_true', help='use four synthetic Cove-compatible tool subsets')
    parser.add_argument('--direct-tools', action='store_true', help='disable tool deferral in the fixture')
    parser.add_argument('--cove', action='store_true', help='run Hermes with isolated synthetic mail')
    parser.add_argument('--cpu-moe', type=int, choices=[0, 6, 12, 18], default=0,
                        help='leave first N layers of expert weights on CPU')
    parser.add_argument('--swa-full',action='store_true',help='retain every sliding-window position on a screened shape')
    quantization = parser.add_mutually_exclusive_group()
    quantization.add_argument('--q4', action='store_true',help='Q4_0 keys and values, keeping weights fixed')
    quantization.add_argument('--q8', action='store_true', help='quantize keys and values, keeping weights fixed')
    parser.add_argument('--ctx', type=int, choices=[16384, 32768, 65536], default=65536)
    parser.add_argument('--ram', type=int, choices=[0, 256, 512, 768, 1024], default=512)
    parser.add_argument('--turns', type=int, choices=range(3, 11), default=8)
    parser.add_argument('--rounds', type=int, choices=range(1, 6), default=1)
    parser.add_argument('--rows', type=int, choices=[0, 900, 1450, 2800], default=0)
    signal.signal(signal.SIGTERM, lambda *args: sys.exit(143))
    options = parser.parse_args()
    if options.e4b:
        MODEL = 'gemma-4-e4b-it-Q4_K_M'
        WEIGHTS = Path.home() / 'Models/gguf/gemma4' / MODEL / (MODEL + '.gguf')
    if options.document and (options.ctx != 65536 or options.cove or options.rows):
        parser.error('mixed documents require a dedicated 65536 context trial')
    if options.ram_sweep and (not options.interleave or options.rounds!=1 or options.stable_home
                              or options.ram!=512 or options.swa_full):
        parser.error('RAM comparison needs one interleaved session per arm and standard SWA')
    if options.interleave and (not options.direct_tools or not options.mail or options.endurance
                                or options.metadata_repo or options.return_check or
                                options.limit < (9 if options.greeting else 6)):
        parser.error('interleaving requires at least six synthetic mail tasks with direct tools')
    if options.alternate_accounts and (not options.mail or options.metadata_repo or options.endurance):
        parser.error('alternate accounts requires a standalone simulated catalog run')
    if options.return_check and (not options.mail or not options.direct_tools or options.endurance
                                 or options.metadata_repo or options.limit <= (3 if options.greeting else 0)):
        parser.error('return-check requires a direct synthetic mail workload with a lookup')
    if options.stable_home and (not options.mail or (options.rounds<2 and not options.endurance)):
        parser.error('stable-home requires multiple independent mail rounds')
    if options.mixed_mail and not options.endurance:
        parser.error('mixed-mail requires the endurance schedule')
    if options.endurance and (not options.mail or not options.direct_tools or options.rounds!=1):
        parser.error('endurance requires --mail and --direct-tools with one round')
    if options.greeting and not options.mail:
        parser.error('greeting requires an interactive trial')
    if options.mail and options.limit < 1:
        parser.error('select one or more tasks')
    if options.ram_sweep:
        compare_ram(options)
    elif options.metadata_repo:
        if not (options.direct_tools and options.mail) or options.greeting:
            parser.error('metadata probe requires --mail and --direct-tools without --greeting')
        from experiments.agents.metadata_probe import prepare
        with prepare(options.metadata_repo) as fixture:
            trial(options,fixture)
    else:
        trial(options)
