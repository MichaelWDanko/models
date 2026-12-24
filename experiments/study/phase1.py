"""Run the matched, offline Gemma study. No cloud or live account connections."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import tempfile
import time

from experiments.runtime import checkpoints
from experiments.agents import study_catalog as catalog
from experiments.agents import study_fixture as fixture
from experiments.agents import study_hermes as hermes
from experiments.runtime import study_runtime as runtime


def verify(guard,rows,prior):
    if not rows or any(not r['done'] for r in rows):
        raise RuntimeError('missing completion')
    if guard.trace:
        seen=checkpoints.evidence(guard.trace,[r['call_id'] for r in rows])
        expected=[[r[k] for k in ('cached','new','generated')] for r in rows]
        if [[r[0],r[1],r[3]] for r in seen['server_calls']] != expected:
            raise RuntimeError('llama.cpp counts differ')
    else:
        from experiments.runtime import study_omlx
        expected={k:prior.get(k,0)+sum(r[k] for r in rows) for k in ('prompt','cached','generated')}
        expected['requests']=prior.get('requests',0)+len(rows)
        for i in range(20):
            got=study_omlx.counters()
            if got==expected:
                break
            time.sleep(.1)
        else:
            raise RuntimeError(f'oMLX counter drift: {got} != {expected}')
        prior.update(got)


def metrics(rows):
    report={k:sum(r[k] for r in rows) for k in ('prompt','cached','new','generated')}
    for k in ('thought_tokens','prefill_ms','decode_ms'):
        values=[r.get(k) for r in rows]
        report[k]=round(sum(values),3) if None not in values else None
    report['max_input']=max(r['prompt'] for r in rows)
    report['reason_calls']=sum('reasoning' in r for r in rows)
    report['markers']=sum(r.get('think_marker') is True for r in rows)
    report['marker_checks']=sum('think_marker' in r for r in rows)
    return report


def emit(**data):
    print(json.dumps(data,separators=(',',':')),flush=True)


def batch(parent, tools, engine, thinking, repeat, groups, save, pilot=False):
    info=dict(engine=engine,thinking=thinking,repeat=repeat,groups=list(groups),pilot=pilot)
    seen={}
    try:
        with runtime.session(engine,thinking,info) as (guard,model):
            for label,cases in groups.items():
                with hermes.conversation(guard,parent,model,thinking,tools) as (ask,ready):
                    emit(session=label,ready=ready,engine=engine,thinking=thinking,repeat=repeat)
                    save(dict(type='chat',label=label,cli=ready))
                    for i,case in enumerate(cases):
                        stats,rows=ask(case,i)
                        verify(guard,rows,seen)
                        counts=metrics(rows)
                        if not thinking and (counts['reason_calls'] or counts['thought_tokens']):
                            raise RuntimeError('unexpected thinking with mode off')
                        if counts['markers'] != int(thinking)*counts['marker_checks']:
                            raise RuntimeError('thinking marker mismatch in server template')
                        for r in rows:
                            if r['count']!=41 or r['tool_hash']!=info.setdefault('schema',r['tool_hash']):
                                raise RuntimeError('rendered tool catalog drift')
                        efforts=sorted({str(r['effort']) for r in rows})
                        entry=dict(type='task',label=label,effort=efforts,**stats,**counts)
                        save(entry)
                        if pilot:
                            emit(**entry)
                        elif i==0 or (i+1)%5==0 or i==len(cases)-1:
                            emit(case=stats['task'],n=i+1,ok=stats['ok'],time=stats['elapsed'],generated=counts['generated'])
                runtime.strict(guard)
    except BaseException:
        emit(incomplete=info)
        save(dict(type='aborted',**info))
        raise
    save(dict(type='server',**info))
    emit(finished=list(groups),s=info['elapsed_s'],swapout=info['memory']['swapout_MiB'])


def plan(tools):
    """A repeat preserves the chat boundaries and case order across both modes."""
    for repeat in range(3):
        cases=fixture.sessions(repeat)
        for engine in (['llama','omlx'] if repeat!=1 else ['omlx','llama']):
            for thinking in ([False,True] if repeat!=1 else [True,False]):
                for keys in [('reads',),('actions1','actions2','challenge')]:
                    yield repeat,engine,thinking,{k:cases[k] for k in keys}


def recipe(tools):
    sha=hashlib.sha256()
    agents = runtime.EXPERIMENTS_DIR / 'agents'
    server = runtime.EXPERIMENTS_DIR / 'runtime'
    # Preserve the original filename order across the two packages.
    sources = sorted([*agents.glob('study_*.py'), *server.glob('study_*.py')], key=lambda p: p.name)
    for src in sources + [Path(__file__), agents/'mail_cases.py', agents/'mail_decisions.json',
                          agents/'bridge.py', agents/'cove.py', agents/'interactive.py',
                          server/'pressure.py', server/'checkpoints.py']:
        sha.update(src.read_bytes())
    return dict(type='study',inputs=sha.hexdigest(),catalog=catalog.digest(tools,ordered=True),
                temperature=0,seed=719,max_tokens=runtime.LIMIT,fixture=fixture.VERSION)


def run_study(args,tools):
    # Write only numeric counters, fixture labels, digests and correctness flags.
    # Each server block is atomic, so resuming never treats partial runs as complete.
    target=args.output.resolve()
    if target.parent!=Path('/private/tmp') or not target.name.startswith('gemma-study-'):
        raise ValueError('use a new /private/tmp/gemma-study-... directory')
    target.mkdir(mode=0o700,exist_ok=args.resume)
    if target.stat().st_uid!=os.getuid() or target.stat().st_mode & 0o077:
        raise RuntimeError('output directory must be private')
    metadata=target/'study.json'
    stamp=recipe(tools)
    if args.resume:
        if json.loads(metadata.read_text())!=stamp:
            raise RuntimeError('study inputs changed since the first block')
    else:
        with metadata.open('x') as f:
            json.dump(stamp,f)
    for n,(repeat,engine,mode,groups) in enumerate(plan(tools)):
        if args.through is not None and n > args.through:
            break
        final=target/f'block-{n:02d}.jsonl'
        if final.exists():
            if not args.resume:
                raise RuntimeError('existing result')
            continue
        partial=target/f'attempt-{n:02d}-{time.time_ns()}.jsonl'
        emit(start=n,engine=engine,thinking=mode,repeat=repeat,groups=list(groups))
        with partial.open('x') as out:
            def write(row):
                out.write(json.dumps(row,separators=(',',':'))+'\n')
                out.flush()
            batch(target,tools,engine,mode,repeat,groups,write)
        partial.rename(final)


def run(args):
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(SystemExit(143)))
    tools=catalog.load(args.catalog)
    if not args.pilot:
        return run_study(args,tools)
    with tempfile.TemporaryDirectory(prefix='study-home-',dir='/private/tmp') as folder:
        parent=Path(folder)
        if args.pilot:
            cases=fixture.sessions(0)
            subset=[cases['reads'][0],cases['actions1'][0],cases['actions2'][-2]]
            batch(parent,tools,args.runtime,args.thinking,0,{'pilot':subset},lambda r:None,True)
            return



if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',type=Path)
    which=parser.add_mutually_exclusive_group(required=True)
    which.add_argument('--pilot',action='store_true')
    which.add_argument('--output',type=Path)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--through',type=int,choices=range(24))
    parser.add_argument('--runtime',choices=['llama','omlx'],default='llama')
    parser.add_argument('--thinking',action='store_true')
    run(parser.parse_args())
