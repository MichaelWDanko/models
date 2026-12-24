"""Drive real Hermes over a PTY. Use only the ephemeral, loopback, synthetic profile."""
from contextlib import contextmanager, nullcontext
import fcntl
import json
from itertools import islice
import os
from pathlib import Path
import pty
import re
import select
import shutil
import signal
import struct
import subprocess as sp
import tempfile
import termios
import time

from experiments.agents import bridge
from experiments.runtime import checkpoints as cp
from experiments.agents import cove
from experiments.agents import cove_catalog
from experiments.agents.mail_cases import scenarios, same_arguments

clock = time.perf_counter
ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07')


def stripped(data):
    # A cursor reset plus erase-to-end separates the old prompt-toolkit status
    # row from the rendered answer, even if there is no literal newline.
    text = data.decode('utf-8','replace').replace('\x1b[J','\n')
    return ANSI.sub('',text).replace('\r','\n')


def answer_line(text, value):
    """Ignore command echoes, status text and longer identifiers."""
    return re.search(r'(?m)^[ \t]*' + re.escape(value) + r'[ \t]*$', text)


def drain(master, process, timeout=.08):
    if process.poll() is not None:
        raise RuntimeError('interactive Hermes exited')
    if select.select([master], [], [], timeout)[0]:
        return os.read(master, 65536)
    return b''


@contextmanager
def terminal(params, check):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 44, 180, 0, 0))
    cmd = params['args']
    cmd = cmd[:cmd.index('chat')] + ['chat', '--cli', '--max-turns', '8']
    env = dict(params['env'], TERM='xterm-256color', PROMPT_TOOLKIT_NO_CPR='1')
    child = None
    start = clock()
    try:
        child = sp.Popen(cmd, env=env, cwd=params['cwd'], stdin=slave, stdout=slave,
                         stderr=slave, start_new_session=True)
        os.close(slave)
        slave = None
        output = b''
        while clock()-start < 65:
            check()
            output += drain(master,child)
            if cove.NAME + ' ❯' in stripped(output):
                break
        else:
            raise RuntimeError('Hermes input prompt missing')
        cp.emit(hermes_ready=round(clock()-start,3))
        yield master,child
    finally:
        if child and child.poll() is None:
            try:
                os.write(master,b'\x04')
                child.wait(timeout=4)
            except (OSError,sp.TimeoutExpired):
                if child.poll() is None:
                    os.killpg(child.pid,signal.SIGTERM)
                    try:
                        child.wait(timeout=4)
                    except sp.TimeoutExpired:
                        child.kill()
                        child.wait()
        if child:
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if slave is not None:
            os.close(slave)
        os.close(master)


def turn(io, server, home, case, index, check):
    master, child = io
    params = dict(case, turn=index)
    (home/'next.json').write_text(json.dumps(params))
    (home/'next.json').replace(home/'case.json')
    offset = len(server.calls)
    received = b''
    response_index = -1
    start, wall = clock(), time.time()
    os.write(master,case['prompt'].encode()+b'\r')
    rendered = ended = None
    while clock()-start < 210:
        check()
        if server.denied:
            raise RuntimeError('model or tool allowlist mismatch')
        part = drain(master, child)
        arrived = clock()
        rows = server.calls[offset:]
        if not rows:
            continue
        last = rows[-1]
        if len(rows) != response_index:
            received = b''
            response_index = len(rows)
        # Start a fresh output window at the model's first visible event. Discard command echo.
        if last.get('visible',float('inf')) <= arrived:
            received += part
        if not last['done'] or last['names'] or not last['answer'].strip():
            continue
        text = stripped(received)
        value = last['answer'].strip()
        matched = answer_line(text, value)
        if matched and rendered is None:
            rendered = clock()
        if matched and cove.NAME + ' ❯' in text[matched.end():]:
            ended = clock()
            break
        if not matched and cove.NAME + ' ❯' in text and clock()-last['end'] > .5:
            ended = clock()
            break
        if clock()-last['end'] > 5:
            ended = clock()
            break
    else:
        raise RuntimeError('no verified final response from Hermes within the turn limit')
    if server.denied:
        raise RuntimeError('unexpected tool or model')
    log = home/'events.jsonl'
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    calls = [r for r in calls if r['turn']==index]
    requested = [name for row in rows for name in bridge.targets(row)]
    expected = ['mcp__cove_mail__'+s['name'] for s in case['steps']]
    outside = sum(name not in server.allowed - bridge.BRIDGES for name in requested)
    exact = requested == expected and len(calls)==len(case['steps']) and all(
        r['name']==s['name'] and same_arguments(r['name'],r['args'],s['arguments']) and r['error']==s['error'] and r['valid']
        for r,s in zip(calls,case['steps']))
    model_exact = last['answer'].strip()==case['answer']
    answer = model_exact and rendered is not None
    def seconds(timestamp):
        return round(timestamp-start,3) if timestamp is not None else None
    return dict(task=case['id'], ordinal=index, elapsed=seconds(ended), rendered=seconds(rendered),
                exact=exact, model_exact=model_exact, correct=answer, ok=answer and exact and not outside, model_calls=len(rows),
                functions=[r['names'] for r in rows], unapproved=outside,
                requested=len(requested), planned=requested==expected,
                attempts=len(calls), rejected=sum(not c['valid'] for c in calls),
                explicit_defaults=sum(r['valid'] and r['args']!=s['arguments']
                                      for r,s in zip(calls,case['steps'])),
                rejected_keys=[sorted(c['args']) for c in calls if not c['valid']],
                tools=[c['name'] for c in calls], expected=[s['name'] for s in case['steps']],
                tool_start=round(calls[0]['wall']-wall,3) if calls else None,
                model_tool=seconds(next((r['tool'] for r in rows if 'tool' in r),None)),
                tool_count=rows[0]['count'], streamed=all(r['stream'] for r in rows),
                model_visible=seconds(last.get('visible')), model_done=seconds(last['end']),
                submit_to_model=seconds(rows[0]['start']),
                model_time=round(sum(r['end']-r['start'] for r in rows),3),
                tokens=[[r.get(k) for k in ('cached','new','generated')] for r in rows])


@contextmanager
def isolated_home(root=None):
    if root is None:
        with tempfile.TemporaryDirectory(prefix='mail-test-',dir='/private/tmp') as target:
            yield Path(target)
        return
    # Only the new empty child of this trial's private parent is ever removed.
    child = root/'session'
    child.mkdir(mode=0o700)
    try:
        yield child
    finally:
        shutil.rmtree(child)


def verified_replay(server,score,answer):
    if not score['ok'] or not score['attempts'] or not server.last_prompt or server.denied:
        raise RuntimeError('refuse unverified replay')
    row,raw=server.last_prompt
    if (row is not server.calls[-1] or not row['done'] or row['names'] or row['status']!=200
            or not row['stream'] or row['answer'].strip()!=answer or row.get('finish')!='stop'):
        raise RuntimeError('unverified final inference')
    return raw,answer


def switchback(guard,trace,raw,expected):
    """Replay a verified final inference, never a tool. No prompt bytes leave memory here."""
    for cycle in range(3):
        for key,messages,wanted,_ in islice(cp.cases(5),3):
            guard.quiet()
            guard.phase='away_'+key
            result,text,fn,_=cp.stream(messages,False)
            cp.emit(case=guard.phase,cycle=cycle,ok=text==wanted and not fn,**result,**cp.direct_evidence(trace,result))
            guard.check()
        guard.quiet()
        guard.phase='return_mail'
        result,text,fn,_=cp.send_chat(raw)
        cp.emit(case=guard.phase,cycle=cycle,ok=text==expected and not fn,**result,**cp.direct_evidence(trace,result))
        guard.check()


def repeated(guard, trace, args, metadata=None, shared=None, formatted=None):
    parent = (tempfile.TemporaryDirectory(prefix='hermes-repeat-',dir='/private/tmp')
              if args.stable_home else nullcontext())
    if shared is not None:
        parent=nullcontext(shared)
    initial = args.seed
    reference = None
    capture=[] if args.return_check else None
    with parent as folder:
        for session in range(args.rounds):
            args.seed = initial + session
            if session:
                guard.settle('between sessions')
            cp.emit(session=session,seed=args.seed)
            fingerprint=run(guard,trace,args,metadata,Path(folder) if folder else None,
                            capture if session==args.rounds-1 else None,formatted=formatted)
            if session==0:
                reference=fingerprint
            else:
                identical = fingerprint==reference if fingerprint and reference else None
                cp.emit(session=session,identical_first_prompt=identical)


    if capture is not None:
        raw,expected=capture
        switchback(guard,trace,raw,expected)


def alternate_accounts(cases):
    # Change account scope, keeping the topic and IDs the same, so copying prior scope fails.
    # Preserve the intentional same-account refresh and the ambiguous account choice.
    revised=[]
    for index,case in enumerate(cases):
        if index>=2 and index%2==0 and case['id']!='ambiguous':
            if 'A17' not in case['prompt']:
                raise ValueError('unrecognized account in scenario')
            case=json.loads(json.dumps(case).replace('A17','A82'))
        revised.append(case)
    return revised


def interrupt_mail(case,guard,trace,check):
    """Run one unrelated short request between real, sequential Hermes turns."""
    if case['id'] not in ('refresh','page','recovery'):
        return
    guard.quiet()
    check()
    guard.phase='away_'+case['id']
    _,messages,expected,_=next(cp.cases(5))
    stats,text,fn,_=cp.stream(messages,False)
    cp.emit(case=guard.phase,ok=text==expected and not fn,**stats,**cp.direct_evidence(trace,stats))
    check()


def run(guard, trace, args, metadata=None, root=None, capture=None, formatted=None):
    def check():
        guard.check()
        if guard.history[-1].mask != 1 or guard.history[-1].out != guard.history[0].out:
            raise RuntimeError('resource gate during Hermes')
    guard.phase = 'hermes'
    busy = sp.run(['/usr/sbin/lsof','-nP','-iTCP:19843-19844','-sTCP:LISTEN'],capture_output=True)
    if busy.returncode != 1 or busy.stdout:
        raise RuntimeError('isolated gateway ports unavailable')
    spec = json.loads(Path(args.mail).read_text())
    catalog = cove_catalog.verify(spec['tools'])
    cases = scenarios(args.seed)
    if args.alternate_accounts:
        cases=alternate_accounts(cases)
    if metadata:
        catalog,cases,_=metadata
    if not catalog or not all(s['annotations']['readOnlyHint'] for s in catalog):
        raise ValueError('expected read-only definitions only')
    allowed = ['mcp__cove_mail__'+s['name'] for s in catalog]
    if args.greeting:
        cases = [dict(id='hello'+str(i), prompt='Greet me with only the word Hello', answer='Hello',
                      steps=[]) for i in range(3)] + cases
    with isolated_home(root) as home:
        params=cove.configure(home,cp.MODEL,bridge.PROXY,args.ctx,args.direct_tools,False)
        if metadata:
            from experiments.agents.metadata_probe import TRANSPORT
            (home/'synthetic_mail.py').write_text(TRANSPORT)
            fixture=metadata[2](home)
        else:
            shutil.copyfile(Path(__file__).with_name('mail_cases.py'),home/'synthetic_mail.py')
            (home/'catalog.json').write_text(json.dumps(dict(tools=catalog)))
            fixture=nullcontext()
        try:
            with fixture, bridge.relay(cp.MODEL,allowed,check,args.direct_tools,capture is not None) as server, terminal(params,check) as io:
                for i,case in enumerate(cases[:args.limit]):
                    if args.interleave:
                        interrupt_mail(case,guard,trace,check)
                    guard.phase = case['id']
                    check()
                    score=turn(io,server,home,case,i,check)
                    pending=server.calls[-score['model_calls']:]
                    trace_stats=cp.evidence(trace,[r.get('call_id') for r in pending])
                    counts=[[v[0],v[1],v[3]] for v in trace_stats['server_calls']]
                    if counts!=score['tokens']:
                        raise RuntimeError('relay and server token counts disagree')
                    if len(trace_stats['server_calls']) != score['model_calls']:
                        raise RuntimeError('Hermes and model call counts disagree')
                    cp.emit(**score,**trace_stats)
                    check()
                if capture is not None:
                    capture.extend(verified_replay(server,score,case['answer']))
                if formatted is not None:
                    formatted.extend(r.get('fingerprint') for r in server.calls)
                first=server.calls[0]
                cp.emit(first_task=cases[0]['id'],request_index=0,formatted_bytes=first.get('prompt_bytes'),
                        fingerprint_available=bool(first.get('fingerprint')),cached=first.get('cached'),
                        processed=first.get('new'))
                return first.get('fingerprint')
        finally:
            cove.teardown(home)
            for _ in range(25):
                check_ports = sp.run(['/usr/sbin/lsof','-nP','-iTCP:19843-19844','-iTCP:19866',
                                      '-sTCP:LISTEN'],capture_output=True)
                if check_ports.returncode == 1 and not check_ports.stdout:
                    break
                time.sleep(.2)
            else:
                raise RuntimeError('isolated gateway or relay still listening')
