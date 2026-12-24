"""Compare a small, synthetic local Swift type check while idle or during a test report."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import signal
import statistics
import subprocess as sp
import tempfile
import time

from experiments.runtime.pressure import Guard, read, summary

PORT = 19856
HOST = '127.0.0.1'


def fixture():
    return ''.join(f"""
struct Snapshot{n}: Codable, Hashable {{
    var identifier: Int
    var folder: String
    var tags: [String]
    var size: Int
    var unread: Bool
    var details: [String: String]
    func matches(_ key: String) -> Bool {{
        unread && (tags.contains(key) || folder == key) && size > 0
    }}
    static func recent(_ rows: [Self], key: String) -> [Int] {{
        rows.filter {{ $0.matches(key) }}.sorted {{ $0.size > $1.size }}.map {{ $0.identifier }}
    }}
}}
""" for n in range(64))


def state(phase,pid):
    listeners = sp.run(['/usr/sbin/lsof','-nP','-iTCP:'+str(PORT),'-sTCP:LISTEN','-Fpn'],
                       text=True,capture_output=True,timeout=3)
    if phase=='unloaded':
        if listeners.returncode!=1 or listeners.stdout or listeners.stderr:
            raise RuntimeError('trial port is not idle')
        return
    addresses=[s for s in listeners.stdout.splitlines() if s.startswith(('p','n'))]
    if listeners.returncode or addresses!=['p'+str(pid),'n'+HOST+':'+str(PORT)]:
        raise RuntimeError('test listener mismatch')
    conn=http.client.HTTPConnection(HOST,PORT,timeout=18)
    try:
        conn.request('GET','/metrics')
        response=conn.getresponse()
        body=response.read().decode()
        count=re.search(r'^llamacpp:requests_processing (\S+)',body,re.M)
        if response.status!=200 or not count or float(count[1])!=float(phase=='busy'):
            raise RuntimeError('test activity mismatch')
    finally:
        conn.close()


def probe(phase,pid=None):
    compiler=read('/usr/bin/xcrun','--find','swiftc')
    sdk=read('/usr/bin/xcrun','--sdk','macosx','--show-sdk-path')
    version=read(compiler,'--version').splitlines()[0]
    guard=Guard()
    guard.thread.start()
    try:
        guard.quiet(10)
        def check():
            guard.check()
            if guard.history[-1].mask!=1 or guard.history[-1].out!=guard.history[0].out:
                raise RuntimeError('resource change during the build probe')
        with tempfile.TemporaryDirectory(prefix='swift-check-') as name:
            path=Path(name)
            env=dict(SDKROOT=sdk,HOME=name,TMPDIR=name,PATH='/usr/bin:/bin:/usr/sbin:/sbin',
                     CLANG_MODULE_CACHE_PATH=str(path/'clang'),SWIFT_MODULECACHE_PATH=str(path/'swift'))
            (path/'Example.swift').write_text(fixture())
            cmd=[compiler,'-typecheck','-j','1','-module-name','Example','-module-cache-path',
                 str(path/'swift'),'Example.swift']
            elapsed=[]
            state(phase,pid)
            for _ in range(6):
                check()
                started=time.perf_counter()
                child=sp.Popen(cmd,env=env,cwd=path,start_new_session=True,stdin=sp.DEVNULL,
                               stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                try:
                    while child.poll() is None:
                        check()
                        if time.perf_counter()-started>20:
                            raise RuntimeError('compiler time limit')
                        time.sleep(.01)
                    duration=time.perf_counter()-started
                    if child.returncode:
                        raise RuntimeError('type check failed')
                finally:
                    if child.poll() is None:
                        os.killpg(child.pid,signal.SIGKILL)
                        child.wait()
                check()
                elapsed.append(round(duration,4))
            state(phase,pid)
            guard.settle('finish')
            check()
            print(json.dumps(dict(phase=phase,version=version,warmup=elapsed[0],seconds=elapsed[1:],
                                  median=statistics.median(elapsed[1:]),resource=summary(guard.history))))
    finally:
        guard.stop.set()
        guard.thread.join(timeout=3)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['unloaded','idle','busy'])
    parser.add_argument('--pid',type=int,help='verified test PID from the trial preflight')
    args=parser.parse_args()
    if (args.phase=='unloaded')!=(args.pid is None):
        parser.error('give the test PID only when the test server is running')
    probe(args.phase,args.pid)
