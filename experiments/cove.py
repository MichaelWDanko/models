"""Isolated Hermes CLI with synthetic read-only stdio tools. No mailbox access."""
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess as sp
import tempfile
import time

QUERY = ('Use the Cove Mail search_messages tool exactly once with query ORCHID-83. '
         'Return only the tracking code from its result.')
CATALOG_QUERY = ('Look up the message in account A17 using only the subject filter ORCHID-83. '
                 'Search once. Return only the tracking code in its subject.')
NAME = 'cove-mail-gemma'


def installed():
    root = Path.home() / '.hermes/installs'
    facts, = root.glob('*/facts.json')
    venv = Path(json.loads(facts.read_text())['packages']['venv']['environment'])
    if venv.resolve().parents[1] != facts.parent / 'environments' or venv.name != 'venv':
        raise ValueError('unexpected managed environment')
    return venv


def configure(home, model, port, ctx, direct_tools, catalog):
    real = Path.home() / '.hermes'
    v = installed()
    root = home / '.hermes'
    profile = root / 'profiles' / NAME
    for folder in (profile, home / 'state', home / 'work'):
        folder.mkdir(mode=0o700, parents=True)
    shutil.copyfile(Path(__file__).with_name('synthetic_mail.py'), home / 'synthetic_mail.py')
    stub = dict(model=dict(default=model, api_mode='chat_completions', provider='custom',
                           base_url=f'http://127.0.0.1:{port}/v1', api_key='local-no-auth', context_length=ctx),
                _config_version=59, plugins={'enabled': []},
                auxiliary={'title_generation': {'enabled': False}},
                telemetry={'shared_metrics': dict(enabled=False, send=False, offer_version=2)},
                memory=dict(memory_enabled=False, user_profile_enabled=False),
                gateway={'api_port': 19843}, mcp_servers={})
    (root / 'config.yaml').write_text(json.dumps(stub))
    stub.update(agent=dict(max_turns=12, reasoning_effort='none'), platform_toolsets={'cli': ['cove-mail']},
                gateway={'api_port': 19844}, mcp_servers={'cove-mail': dict(command='/usr/bin/python3',
                args=['-B', str(home / 'synthetic_mail.py')], enabled=True, tools={})})
    if direct_tools:
        stub['tools'] = {'tool_search': {'enabled': 'off'}}
    (profile / 'config.yaml').write_text(json.dumps(stub))
    for folder in (profile, root):
        (folder / '.no-bundled-skills').touch()
    (profile / 'SOUL.md').write_text('You are a mail assistant using synthetic records only. '
        'Use the mail search tool for lookups. Never invent results. Answer briefly.\n')
    if any('"' in str(p) or '\\' in str(p) for p in (real, home, v)):
        raise ValueError('unsupported sandbox path')
    policy = home / 'test.sb'
    policy.write_text(f"""(version 1)
(allow default)
(deny file-write*)
(allow file-write* (subpath "{home}") (literal "/dev/null") (literal "/dev/tty"))
(deny network*)
(allow network-outbound (remote ip "localhost:{port}") (remote ip "localhost:19843") (remote ip "localhost:19844"))
(allow network-bind network-inbound (local ip "localhost:19843") (local ip "localhost:19844"))
(allow network-bind network-inbound (local unix-socket (subpath "{home}")))
(allow network-outbound (remote unix-socket (subpath "{home}")))
(deny file-read-data (subpath "{Path.home()}") (subpath "/private/var/folders") (subpath "/private/tmp"))
(allow file-read-data (subpath "{home}") (subpath "{real}/tools") (subpath "{real}/hermes-agent") (subpath "{v}"))
(allow file-read-data (literal "/private/tmp") (literal "{Path.home()}") (literal "{real}") (subpath "{v.parent}"))
(deny appleevent-send)
""")
    env = dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin', HOME=str(home),
               HERMES_HOME=str(root), TMPDIR=str(home), HERMES_INSTALL_STATE_DIR=str(home/'state'),
               HERMES_OFFLINE='1', HERMES_IGNORE_RULES='1', HF_HUB_OFFLINE='1', PYTHONDONTWRITEBYTECODE='1',
               TERM='dumb', NO_COLOR='1', LANG='en_US.UTF-8', NO_PROXY='127.0.0.1,localhost')
    if catalog:
        (home/'catalog').touch()
    query = CATALOG_QUERY if catalog else QUERY
    cmd = ['/usr/bin/sandbox-exec', '-f', str(policy), str(v/'bin/python'), str(v/'bin/hermes'),
           '-p', NAME, 'chat', '-q', query, '--oneshot', '--format', 'stream-json', '--max-turns', '4']
    return dict(args=cmd, env=env, cwd=home/'work')


def teardown(home):
    root = home / '.hermes'
    for folder in (root, root/'profiles'/NAME):
        file = folder / 'gateway.pid'
        if not file.is_file():
            continue
        pid = str(int(json.loads(file.read_text())['pid']))
        logs = sp.run(['/usr/sbin/lsof', '-a', '-p', pid, '-Fn'], capture_output=True, text=True).stdout
        cmd = sp.run(['/bin/ps', '-p', pid, '-o', 'command='], capture_output=True, text=True).stdout
        if str(folder/'logs') + '/' in logs and 'gateway' in cmd:
            os.kill(int(pid), signal.SIGTERM)
            for _ in range(60):
                if not file.exists():
                    break
                time.sleep(.2)
            else:
                raise RuntimeError('temporary gateway still has a PID file')


def run(model, port, ctx, check=lambda: None, rounds=2, direct_tools=False, catalog=False):
    if port not in (19856, 19866):
        raise ValueError('test listener required')
    busy = sp.run(['/usr/sbin/lsof','-nP','-iTCP:19843-19844','-sTCP:LISTEN'], capture_output=True)
    if busy.returncode != 1 or busy.stdout:
        raise RuntimeError('gateway test ports unavailable')
    with tempfile.TemporaryDirectory(dir='/private/tmp', prefix='mail-test-') as folder:
        home = Path(folder)
        params = configure(home, model, port, ctx, direct_tools, catalog)
        try:
            for i in range(rounds):
                check()
                token = 'PLUM-' + secrets.token_hex(3).upper()
                (home/'answer').write_text(token)
                log = home/'events'
                log.write_text('')
                start = time.monotonic()
                with sp.Popen(**params, stdout=sp.PIPE, stderr=sp.PIPE, text=True,
                              stdin=sp.DEVNULL, start_new_session=True) as child:
                    try:
                        while True:
                            try:
                                output, _ = child.communicate(timeout=.5)
                                break
                            except sp.TimeoutExpired:
                                check()
                                if time.monotonic() - start >= 100:
                                    raise RuntimeError('isolated Hermes timeout')
                    finally:
                        if child.poll() is None:
                            child.terminate()
                            try:
                                child.wait(timeout=3)
                            except sp.TimeoutExpired:
                                child.kill()
                text = []
                for line in output.splitlines():
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    if obj.get('type') == 'text':
                        text.append(obj.get('text', ''))
                events = log.read_text().splitlines()
                answer = ''.join(text).strip() == token
                yield dict(hermes=i, exit=child.returncode, calls=len(events), exact=events == ['valid'],
                           fresh=answer, ok=child.returncode == 0 and events == ['valid'] and answer,
                           elapsed=round(time.monotonic() - start, 3))
        finally:
            teardown(home)
