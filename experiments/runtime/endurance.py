"""Two-hour supervised workload on one owned instance. No keep-awake or power changes."""
from copy import copy
from pathlib import Path
import tempfile
from itertools import islice
import time

from experiments.runtime import checkpoints as cp
from experiments.runtime import document
from experiments.agents import interactive
from experiments.runtime.pressure import summary

PLAN = [(0,'short'), (4,'mail'), (10,'fresh'), (20,'short'), (30,'report'),
        (42,'short'), (55,'mail'), (65,'fresh'), (80,'short'), (95,'report'),
        (108,'mail'), (119,'short'), (120,'end')]


def run(guard, trace, args, initial_probe=None):
    with tempfile.TemporaryDirectory(prefix='session-control-',dir='/private/tmp') as folder:
        root=Path(folder) if getattr(args,'stable_home',False) else None
        schedule(guard,trace,args,initial_probe,root)


def mail_options(args,minute,kind):
    opts=copy(args)
    opts.seed=args.seed+minute
    opts.greeting=True
    opts.limit=9 if kind=='mail' else 5
    if getattr(args,'mixed_mail',False) and kind=='mail':
        opts.interleave=True
        if minute==55:
            opts.alternate_accounts=True
            opts.limit=23
    return opts


def schedule(guard,trace,args,initial_probe,root):
    first_mail = None
    origin = time.monotonic()
    next_report = 0
    index = 0
    pid = guard.child.pid

    def check():
        nonlocal next_report,index
        guard.check()
        if guard.child.pid!=pid or guard.history[-1].out!=guard.history[0].out:
            raise RuntimeError('trial identity changed or new swap-outs')
        elapsed = time.monotonic()-origin
        if elapsed >= next_report:
            values = guard.history[index:]
            if values:
                index += len(values)
                cp.emit(resident_s=round(elapsed,1), interval=summary(values))
            next_report=elapsed+60

    for minute, kind in PLAN:
        guard.phase='idle'
        while time.monotonic()-origin < minute*60:
            check()
            time.sleep(.5)
        check()
        guard.quiet()
        if cp.api('/v1/models')['data'][0]['id'] != cp.MODEL:
            raise RuntimeError('server identity changed')
        cp.emit(minute=minute,workload=kind,pid=pid)
        if kind=='end':
            break
        if kind in ('mail','fresh'):
            opts=mail_options(args,minute,kind)
            cp.emit(planned_turns=opts.limit,interleave=bool(getattr(opts,'interleave',False)),
                    alternate_accounts=bool(getattr(opts,'alternate_accounts',False)))
            fingerprint=interactive.run(guard,trace,opts,root=root)
            if kind=='mail' and minute==4:
                first_mail=fingerprint
            else:
                same=fingerprint==first_mail if fingerprint and first_mail else None
                cp.emit(minute=minute,identical_first_prompt=same)
        else:
            series = document.workload(16384,guard) if kind=='report' else islice(cp.cases(5),3)
            for key,messages,expected,_ in series:
                guard.quiet()
                check()
                guard.phase=key
                result,answer,name,_=cp.stream(messages,False)
                cp.emit(case=key, minute=minute,ok=answer==expected and not name,**result,**cp.direct_evidence(trace,result))
                check()
        if minute==0 and initial_probe:
            cp.emit(workload='metadata fixture')
            native=copy(args)
            native.greeting=False
            native.limit=4
            initial_probe(guard,trace,native)
        check()
    cp.emit(completed_minutes=round((time.monotonic()-origin)/60,3))
