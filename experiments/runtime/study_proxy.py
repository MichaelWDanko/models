"""Streaming, loopback-only generation controls for synthetic Hermes evaluations.

Validate the complete advertised tool surface and the raw model proposals.
The relay never dispatches a tool. It retains no reasoning text.
"""
from contextlib import contextmanager
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from time import perf_counter as now

from experiments.agents import bridge
from experiments.runtime.study_runtime import HOST, PORT, settings


def observe(row, event):
    if 'error' in event:
        raise RuntimeError('runtime stream error')
    bridge.observe(row, event, now())
    u = event.get('usage') or {}
    if 'prompt_tokens' in u:
        row['prompt'] = u['prompt_tokens']
        cached = (u.get('prompt_tokens_details') or {}).get('cached_tokens')
        if cached is not None:
            row.setdefault('cached', cached)
        row.setdefault('generated', u.get('completion_tokens'))
        row['thought_tokens'] = (u.get('completion_tokens_details') or {}).get('reasoning_tokens')
        if u.get('prompt_eval_duration') is not None:
            row.setdefault('prefill_ms', u['prompt_eval_duration'] * 1000)
        if u.get('generation_duration') is not None:
            row.setdefault('decode_ms', u['generation_duration'] * 1000)
    prompt = (event.get('__verbose') or {}).get('prompt')
    if isinstance(prompt,str):
        row['think_marker'] = '<|think|>' in prompt
    for choice in event.get('choices',[]):
        delta = choice.get('delta') or {}
        row['reason_chars'] = row.get('reason_chars',0) + len(delta.get('reasoning_content') or delta.get('reasoning') or '')


def exchange(request, row, check, sink=None):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=450)
    try:
        check()
        conn.request('POST','/v1/chat/completions',json.dumps(request).encode(),{'Content-Type':'application/json'})
        reply=conn.getresponse()
        row['status']=reply.status
        if reply.status!=200:
            raise RuntimeError('inference HTTP '+str(reply.status))
        if sink:
            sink.send_response(200)
            sink.send_header('Content-Type','text/event-stream')
            sink.send_header('Connection','close')
            sink.end_headers()
        ended=False
        for line in reply:
            if line.startswith(b'data:'):
                value=line[5:].strip()
                if value==b'[DONE]':
                    ended=True
                elif value:
                    observe(row, json.loads(value))
            if sink:
                sink.wfile.write(line)
        if not ended or 'finish' not in row or 'prompt' not in row:
            raise RuntimeError('incomplete stream or missing usage')
        row['new']=row.get('new',row['prompt']-row.get('cached',0))
        if any(type(row.get(k))!=int or row[k]<0 for k in ('prompt','cached','new','generated')):
            raise RuntimeError('missing runtime counters')
        if row['prompt'] != row['new']+row['cached']:
            raise RuntimeError('inconsistent prompt counts')
        row.update(end=now(),done=True)
    finally:
        conn.close()


def row_start():
    return dict(start=now(), names=[], answer='', done=False)


def proposals(rows):
    out=[]
    for row in rows:
        for name,raw in row.get('requests',{}).values():
            try:
                obj=json.loads(raw)
            except (ValueError,TypeError):
                obj=None
            out.append(dict(name=name.removeprefix('mcp__cove_mail__'),arguments=obj))
    return out


def direct(model, thinking, messages, tools, check):
    row=row_start()
    request=settings(dict(model=model, messages=messages, tools=tools, stream=True),thinking,model)
    exchange(request,row,check)
    return row


class Relay(bridge.Relay):
    """Only forward fixed model requests from the private test CLI."""
    def do_POST(self):
        s=self.server
        try:
            length=int(self.headers.get('Content-Length','0'))
            if self.path!='/v1/chat/completions' or not 0<length<2**22:
                raise ValueError('request path or size')
            body=json.loads(self.rfile.read(length))
            offered=[t['function']['name'] for t in body.get('tools') or []]
            if len(offered)!=len(s.allowed) or set(offered)!=s.allowed:
                raise ValueError(f'unexpected catalog ({len(offered)} offered, {len(set(offered)-s.allowed)} extra)')
            effort=body.get('reasoning_effort')
            if effort is not None and effort!=('medium' if s.thinking else 'none'):
                raise ValueError('incorrect effort')
            request=settings(body,s.thinking,s.model)
            row=row_start()
            row.update(tool_hash=hashlib.sha256(json.dumps(body['tools'],separators=(',',':')).encode()).hexdigest(),
                       effort=effort, count=len(offered), provided_cap=body.get('max_tokens'))
            s.calls.append(row)
            exchange(request,row,s.check,self)
            if any(name not in s.allowed for name,_ in row.get('requests',{}).values()):
                s.denied='unexpected model tool'
        except Exception as exc:
            s.denied = str(exc) if isinstance(exc,(RuntimeError,ValueError)) else type(exc).__name__
            try:
                self.send_error(403)
            except OSError:
                pass


@contextmanager
def relay(model, thinking, allowed, check):
    with ThreadingHTTPServer((HOST,bridge.PROXY),Relay) as srv:
        srv.model=model
        srv.thinking=thinking
        srv.allowed=set(allowed)
        srv.check=check
        srv.calls=[]
        srv.denied=None
        t=threading.Thread(target=srv.serve_forever,daemon=True)
        t.start()
        try:
            yield srv
        finally:
            srv.shutdown()
            t.join(timeout=3)
