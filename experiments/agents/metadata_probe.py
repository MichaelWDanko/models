"""Read four metadata tools from a synthetic in-memory Cove Mail fixture on macOS.

Use only with the reviewed local debug build. There is no package resolution,
app launch, login, real provider, HTTP listener or live mail configuration.
"""
import argparse
import contextlib
import hashlib
import json
from pathlib import Path
import select
import socket
import socketserver
import subprocess as sp
import tempfile
import threading
import time

from experiments.agents.mail_cases import same_arguments

ALLOWED = {'list_accounts','list_mailboxes','list_messages','get_message_metadata'}
SOURCES = 'e2762fef698c3c1a2ae6dbb351c5941c616a6b617f089940e2cbcd1422af6fe3'
FIXTURE = 'Tests/CoveMailTests/MCP/MCPTestFixtures.swift'
GATE = 'Tests/CoveMailTests/Shell/BodyFetchGate.swift'
PINS = {
    FIXTURE: '0c7b5be58df2259d390cdb784e199993721cbc4844a4e53586433eec34221b36',
    GATE: 'd336b35a31c2771a6cea8938179b817bc11a7d70802d3838085e78ca0d785f3c',
    'Package.swift': '62ef1981efcb11f1ba5129b538f22f431c292160a8f5bde0758dba0ecc8ec7d2',
    'Package.resolved': '479ee97a7a897e30b46e945f3e1e09b267119be142b8e994275472b2cfcab436',
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def inputs(repo):
    build = (repo/'.build/arm64-apple-macosx/debug').resolve()
    require(build.is_relative_to(repo) and build.is_dir(), 'expected local debug build')
    for name, digest in PINS.items():
        require(hashlib.sha256((repo/name).read_bytes()).hexdigest() == digest, 'fixture or package drift')
    files = sorted((repo/'Sources/CoveMail').rglob('*.swift'))
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(repo).as_posix().encode()+b'\0'+hashlib.sha256(path.read_bytes()).digest())
    require(digest.hexdigest() == SOURCES, 'review the changed Cove Mail source before rebuilding')
    linked = (build/'CoveMail.product/Objects.LinkFileList').read_text().splitlines()
    objects = []
    for raw in linked:
        path = Path(raw).resolve()
        require(path.parent.parent == build and path.is_file() and path.suffix == '.o', 'unexpected object path')
        if path.parent.name == 'CoveMailApp.build':
            continue
        require(path.parent.name in {'CoveMail.build','CuePulse.build','TelemetryDeck.build','ThinkingOrbs.build'},
                'unexpected linked target')
        objects.append(path)
    main = {p.name:p for p in objects if p.parent.name == 'CoveMail.build'}
    require(len(objects) == len(set(objects)) == 365 and len(main)==len(files)==273, 'unexpected object set')
    module = build/'Modules/CoveMail.swiftmodule'
    for source in files:
        obj = main.get(source.name+'.o')
        require(obj and min(obj.stat().st_mtime,module.stat().st_mtime)>=source.stat().st_mtime,
                'missing or stale debug objects')
    signature = hashlib.sha256()
    for path in [*objects,module,build/'Sparkle.framework/Versions/B/Sparkle']:
        require(path.resolve().is_relative_to(repo), 'unexpected dependency path')
        signature.update(path.relative_to(build).as_posix().encode()+b'\0'+hashlib.sha256(path.read_bytes()).digest())
    require(signature.hexdigest()=='bd746d8cad0e3bc219ed7ac312be99568887664850faec5f1c74959a54c044eb',
            'linked objects changed since the measured debug build')
    return build,objects


def compile_probe(repo, scratch):
    build,objects=inputs(repo)
    dev=Path(sp.check_output(['/usr/bin/xcode-select','-p'],text=True).strip())/'Platforms/MacOSX.platform/Developer'
    frameworks,lib=dev/'Library/Frameworks',dev/'usr/lib'
    fixture=(repo/FIXTURE).read_text().split('extension MCPToolResponse')[0]
    (scratch/'fixture.swift').write_text(fixture+'\n'+(repo/GATE).read_text())
    main=Path(__file__).resolve().with_suffix('.swift')
    cmd=['/usr/bin/xcrun','swiftc','-parse-as-library','-target','arm64-apple-macosx15.0',
         '-enable-testing','-I',str(build/'Modules'),'-module-cache-path',str(scratch/'modules'),
         '-F',str(build),'-F',str(frameworks),'-L',str(lib),'-framework','XCTest','-framework','Sparkle',
         '-Xlinker','-dead_strip']
    for path in (frameworks,lib,build):
        cmd.extend(['-Xlinker','-rpath','-Xlinker',str(path)])
    sp.run([*cmd,'fixture.swift',str(main),*map(str,objects),'-o','probe'],cwd=scratch,check=True,timeout=120)
    framework=(build/'Sparkle.framework').resolve()
    require(framework.is_relative_to(repo) and framework.is_dir(), 'unexpected framework')
    return framework


@contextlib.contextmanager
def process(scratch, framework):
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        home=Path(temp)
        probe=scratch/'probe'
        require(not any(char in str(framework) for char in ('"','\\','\n')), 'unsupported sandbox path')
        policy=home/'test.sb'
        policy.write_text(f'''(version 1)
(allow default)
(deny network*)
(deny appleevent-send)
(deny file-write*)
(allow file-write* (subpath "{home}") (literal "/dev/null"))
(deny file-read-data (subpath "/Users") (subpath "/private/tmp") (subpath "/private/var/folders"))
(deny file-read-data (subpath "/Volumes") (subpath "/Library/Keychains"))
(allow file-read-data (literal "{probe}") (subpath "{framework}") (subpath "{home}"))
(deny mach-lookup (global-name "com.apple.securityd") (global-name "com.apple.securityd.xpc") (global-name "com.apple.coreservices.launchservicesd"))
''')
        env=dict(HOME=temp,CFFIXED_USER_HOME=temp,TMPDIR=temp,PATH='/usr/bin:/bin',LANG='en_US.UTF-8')
        child=sp.Popen(['/usr/bin/sandbox-exec','-f',str(policy),str(probe)],cwd=home,env=env,
                       stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True)
        try:
            yield child
        finally:
            child.stdin.close()
            try:
                child.wait(timeout=4)
            except sp.TimeoutExpired:
                child.kill()
                child.wait()
            child.stdout.close()
            require(child.returncode==0,'metadata process failed')


def rpc(child, request):
    child.stdin.write(json.dumps(request)+'\n')
    child.stdin.flush()
    require(select.select([child.stdout],[],[],10)[0], 'native timeout')
    line=child.stdout.readline(1_048_577)
    require(line.endswith('\n') and len(line)<=1_048_576, 'invalid native response')
    data=json.loads(line)
    require(data['id']==request['id'], 'native response ID mismatch')
    if request['method']=='tools/list':
        tools=data['result']['tools']
        require(len(tools)==4 and {t['name'] for t in tools}==ALLOWED and
                all(t['annotations']['readOnlyHint'] for t in tools),'metadata tool surface changed')
    if request['method']=='tools/call' and not data.get('result',{}).get('isError',True):
        result=data['result']
        require(result['structuredContent']==json.loads(result['content'][0]['text']), 'inconsistent JSON')
    return data


def preflight(child):
    def request(i,method,**params):
        result=rpc(child,dict(id=i,jsonrpc='2.0',method=method,params=params))['result']
        require(not result.get('isError'), 'native preflight error')
        return result['structuredContent'] if method=='tools/call' else result
    request(1,'initialize',protocolVersion='2025-06-18')
    tools=request(2,'tools/list')['tools']
    accounts=request(3,'tools/call',name='list_accounts',arguments={})['accounts']
    require(len(accounts)==1 and accounts[0]['email_address']=='owner@example.invalid', 'wrong fixture')
    aid=accounts[0]['id']
    folders=request(4,'tools/call',name='list_mailboxes',arguments=dict(account_id=aid))['mailboxes']
    bid=next(m['id'] for m in folders if m['name']=='Inbox')
    page=request(5,'tools/call',name='list_messages',arguments=dict(account_id=aid,mailbox_id=bid))['page']
    require(sorted(m['subject'] for m in page['messages'])==['Marker one','Marker three','Marker two'],
            'unexpected fixture messages')
    mid=next(m['id'] for m in page['messages'] if m['subject']=='Marker one')
    meta=request(6,'tools/call',name='get_message_metadata',arguments=dict(account_id=aid,message_id=mid))['message']
    require(meta['sender']['email_address']=='first@example.invalid', 'unexpected fixture metadata')
    return tools, tasks(aid,bid,mid)


def tasks(aid,bid,mid):
    def task(label,query,answer,*steps):
        return dict(id=label,prompt=query,answer=answer,steps=[dict(name=n,arguments=a,error=False) for n,a in steps])
    return [
        task('account','List the configured accounts. Return only the ID of the account with email owner@example.invalid.',aid,('list_accounts',{})),
        task('inbox','List folders in that account using defaults. Return only the Inbox ID.',bid,('list_mailboxes',dict(account_id=aid))),
        task('marker','List messages in that Inbox with the default page size. Return only the message ID for subject Marker one.',mid,
             ('list_messages',dict(account_id=aid,mailbox_id=bid))),
        task('metadata','Use that message ID to fetch its metadata again now. Return only the sender email address.',
             'first@example.invalid',('get_message_metadata',dict(account_id=aid,message_id=mid)))]

def projected_value(name, structured):
    if name=='list_accounts':
        matches=[a['id'] for a in structured['accounts'] if a['email_address']=='owner@example.invalid']
    elif name=='list_mailboxes':
        matches=[m['id'] for m in structured['mailboxes'] if m['name']=='Inbox']
    elif name=='list_messages':
        matches=[m['id'] for m in structured['page']['messages'] if m['subject']=='Marker one']
    elif name=='get_message_metadata':
        return structured['message']['sender']['email_address']
    else:
        raise ValueError('tool outside read-only scope')
    require(len(matches)==1,'expected exactly one synthetic match')
    return matches[0]


# A temporary CLI child can read only its sandbox and the named socket.
TRANSPORT = r"""import json,socket,sys
from pathlib import Path
with socket.socket(socket.AF_UNIX) as client:
    client.connect(str(Path(__file__).resolve().parent / 'fixture.sock'))
    reader=client.makefile('rb')
    for row in sys.stdin:
        if len(row)>65536: raise ValueError('oversized request')
        if 'id' not in json.loads(row):continue
        client.sendall(row.encode())
        data=reader.readline()
        if not data:break
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
"""


@contextlib.contextmanager
def fixture(home,scratch,framework):
    errors=[]
    clients=[]
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            clients.append(self.request)
            try:
                with process(scratch,framework) as proc:
                    self.respond(proc)
            except Exception as exc:
                errors.append(type(exc).__name__)

        def respond(self,proc):
            for line in self.rfile:
                require(len(line)<=65536,'oversized metadata request')
                req=json.loads(line)
                params=req.get('params',{})
                method=req['method']
                if method=='tools/call':
                    case=json.loads((home/'case.json').read_text())
                    name=params['name']
                    args=params.get('arguments',{})
                    require(name in ALLOWED,'outside metadata grant')
                    step,=case['steps']
                    event=dict(turn=case['turn'],wall=time.time(),name=name,args=args,
                               valid=step['name']==name and same_arguments(name,args,step['arguments']))
                if method in ('initialize','tools/list','tools/call'):
                    response=rpc(proc,req)
                else:
                    response=dict(id=req['id'],jsonrpc='2.0')
                    if method=='ping':
                        response['result']={}
                    else:
                        response['error']=dict(code=-32601,message='Not supported by metadata fixture')
                if method=='initialize':
                    response['result']['capabilities']={'tools':{}}
                if method=='tools/call':
                    body=response.get('result',{})
                    event['error']='error' in response or body.get('isError',False)
                    if not event['error']:
                        event['valid'] &= case['answer']==projected_value(name,body['structuredContent'])
                    with (home/'events.jsonl').open('a') as output:
                        output.write(json.dumps(event)+'\n')
                self.wfile.write((json.dumps(response)+'\n').encode())

    class Server(socketserver.ThreadingMixIn,socketserver.UnixStreamServer):
        daemon_threads=False
    with Server(str(home/'fixture.sock'),Handler) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            yield
        finally:
            server.shutdown()
            worker.join(timeout=3)
            for client in clients:
                with contextlib.suppress(OSError):
                    client.shutdown(socket.SHUT_RDWR)
    require(not worker.is_alive() and not errors,'native fixture failed')


@contextlib.contextmanager
def prepare(repo):
    with tempfile.TemporaryDirectory(dir='/private/tmp',prefix='metadata-only-') as folder:
        scratch=Path(folder)
        framework=compile_probe(repo.resolve(),scratch)
        with process(scratch,framework) as child:
            catalog,cases=preflight(child)
        yield catalog,cases,lambda home:fixture(home,scratch,framework)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    with prepare(parser.parse_args().repo) as (catalog,cases,_):
        print('Verified',len(catalog),'read-only tools and',len(cases),'synthetic metadata responses.')
