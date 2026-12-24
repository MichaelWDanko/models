"""Offline bench checks. No model, live Hermes, app, production profile, or network."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from experiments.agents import bridge
from experiments.runtime import checkpoints as cp
from experiments.agents import cove_catalog
from experiments.runtime import document
from experiments.runtime import endurance
from types import SimpleNamespace
from experiments.agents import interactive
from experiments.agents.mail_cases import scenarios, serve, same_arguments
from experiments.runtime import pressure
from experiments.agents import metadata_probe


class TrialTests(unittest.TestCase):
    def test_resource_stops(self):
        pressure.self_test()

    def test_full_window_guard(self):
        args=SimpleNamespace(swa_full=True,ctx=16384,q8=True,q4=False,cpu_moe=12,
                             count='4',no_repack=True,e4b=False)
        cp.verify_full_window(args,'creating   SWA KV cache, size = 16384 cells K (q8_0) V (q8_0)')
        with self.assertRaises(RuntimeError):
            cp.verify_full_window(args,'creating non-SWA KV cache, size = 16384 cells K (q8_0) V (q8_0)')
        with self.assertRaises(ValueError):
            cp.verify_full_window(SimpleNamespace(**{**vars(args),'ctx':65536}))
        args.ctx,args.cpu_moe,args.q8,args.q4=65536,18,False,True
        cp.verify_full_window(args,'creating SWA KV cache, size = 65536 cells K (q4_0) V (q4_0)')
        with self.assertRaises(RuntimeError):
            cp.verify_full_window(args,'creating SWA KV cache, size = 1280 cells K (q4_0) V (q4_0)')

    def test_trace_deduplication(self):
        entry = b'{"id":"chatcmpl-X","timings":{"cache_n":83,"prompt_n":7,"predicted_n":3}}\n'
        trace = io.BytesIO(entry*2 + entry.replace(b'-X',b'-Y') + b'restored context checkpoint\n')
        a = cp.evidence(trace)
        self.assertEqual(a['server_calls'], [[83,7,None,3,None]]*2)
        self.assertEqual(a['restored'],1)
        self.assertEqual(cp.evidence(trace)['server_calls'],[])

    def test_delayed_server_timings(self):
        entry=b'{"id":"chatcmpl-A","timings":{"cache_n":7,"prompt_n":3,"predicted_n":2}}\n'
        class Delayed:
            parts=iter([b'',entry[:20],entry[20:],entry+entry.replace(b'-A',b'-B')])
            def read(self):
                return next(self.parts,b'')
        log=Delayed()
        result=cp.ChatTimings(cached=7,processed=3,output=2)
        result.call_id='chatcmpl-A'
        self.assertNotIn('chatcmpl-',json.dumps(result))
        a=cp.direct_evidence(log,result)
        self.assertEqual(len(a['server_calls']),1)
        b=cp.evidence(log,['chatcmpl-B'])
        self.assertEqual(a,b)
        for ids in (['chatcmpl-A'],['missing'],[None],['X','X']):
            with self.assertRaises(RuntimeError):
                cp.evidence(log,ids,timeout=0.)
        with self.assertRaises(RuntimeError):
            cp.evidence(io.BytesIO(entry),['different'])
        result['cached']=1
        with self.assertRaises(RuntimeError):
            cp.direct_evidence(io.BytesIO(entry),result)

    def test_empty_events(self):
        row = dict(names=[],answer='')
        bridge.observe(row,dict(choices=[dict(delta=dict(role='assistant',content=' '))]),1)
        self.assertNotIn('visible',row)
        bridge.observe(row,dict(choices=[dict(delta=dict(reasoning_content='x'))]),2)
        bridge.observe(row,dict(choices=[dict(delta=dict(tool_calls=[dict(function=dict(name='test'))]))]),3)
        bridge.observe(row,dict(choices=[dict(delta=dict(content='answer'))]),4)
        self.assertEqual([row[k] for k in ['reasoning','tool','visible']], [2,3,4])

    def test_requested_targets(self):
        row = dict(names=[],answer='')
        for first,chunk in [(True,'{"calls":[{"name":"outside",'),(False,'"arguments":{}}]}')]:
            fn = dict(name='tool_call' if first else '',arguments=chunk)
            event = dict(choices=[dict(delta=dict(tool_calls=[dict(index=0,function=fn)]))])
            bridge.observe(row,event,1)
        self.assertEqual(bridge.targets(row),['outside'])
        self.assertTrue(bridge.unauthorized(row,bridge.BRIDGES|{'right'}))
        self.assertFalse(bridge.unauthorized(row,bridge.BRIDGES|{'outside'}))
        row['requests'][0][1]='{"bad":1}'
        self.assertEqual(bridge.targets(row),['invalid tool call'])
        row['requests'][0][1]='{"name":"a","arguments":{}}'
        self.assertEqual(bridge.targets(row),['a'])

    def test_replay_identity(self):
        row=dict(done=True,names=[],status=200,answer=' OK',stream=True,finish='stop')
        score=dict(ok=True,attempts=1)
        server=SimpleNamespace(denied=False,last_prompt=(row,b'body'),calls=[row])
        self.assertEqual(interactive.verified_replay(server,score,'OK'),(b'body','OK'))
        for changes in [dict(status=503),dict(names=['tool']),dict(answer='stale'),dict(finish='length')]:
            saved=row.copy()
            row.update(changes)
            with self.assertRaises(RuntimeError):
                interactive.verified_replay(server,score,'OK')
            row.update(saved)
        server.calls.append(row.copy())
        with self.assertRaises(RuntimeError):
            interactive.verified_replay(server,score,'OK')

    def test_account_change(self):
        original=scenarios(718)
        changed=interactive.alternate_accounts(original)
        self.assertEqual([x['answer'] for x in original],[x['answer'] for x in changed])
        self.assertEqual(original[:2],changed[:2])
        self.assertEqual(changed[4],original[4])
        self.assertEqual(sum('A82' in x['prompt'] for x in changed),8)
        for x in changed:
            if x['id']=='ambiguous':
                continue
            account='A82' if 'A82' in x['prompt'] else 'A17'
            for s in x['steps']:
                self.assertEqual(s['arguments']['account_id'],account)
                self.assertNotIn('A17' if account=='A82' else 'A82',json.dumps(s))
        self.assertNotIn('A82',json.dumps(original))

    def test_document(self):
        class Quiet:
            def quiet(self):
                pass
        for target in (16384,32768):
            with patch.object(document,'count',return_value=target-45), patch.object(cp,'emit'):
                probes=list(document.workload(target,Quiet()))
            self.assertEqual(len(probes),7)
            self.assertEqual(probes[0][1],probes[-1][1])
            body=probes[0][1][-1]['content']
            self.assertTrue(.4<len(body[:body.index('TOPAZ-88')])/len(body)<.6)
            self.assertEqual(probes[-2][1][-1]['content'],body.replace('RUBY-42','SAPPHIRE-99'))

    def test_reply_not_echo(self):
        self.assertFalse(interactive.answer_line('cove-mail-gemma ❯ Just say Hello\n','Hello'))
        self.assertFalse(interactive.answer_line('C1234567\n','C123456'))
        self.assertTrue(interactive.answer_line('\nHello\n','Hello'))
        display = interactive.stripped(b'~/work\x1b[4D\x1b[A\x1b[J\x1b[0m\x1b[0;38;5;230mHello\x1b[0m\r\r\n')
        self.assertTrue(interactive.answer_line(display,'Hello'))
        self.assertFalse(interactive.answer_line('XC123456\n','C123456'))

    def test_drift(self):
        with self.assertRaises(ValueError):
            cove_catalog.verify([dict(name='unsafe')])

    def test_explicit_defaults(self):
        wanted = dict(account_id='A17', mailbox_id='B05', message_id='M74')
        self.assertTrue(same_arguments('get_message_body',dict(wanted,include_links=False),wanted))
        for bad in (True,0,None,'false'):
            self.assertFalse(same_arguments('get_message_body',dict(wanted,include_links=bad),wanted))
        self.assertFalse(same_arguments('get_message_body',dict(wanted,account_id='other'),wanted))
        self.assertFalse(same_arguments('search_messages',{'unread_only':True},{}))
        self.assertFalse(same_arguments('analyze_mailbox',{'unread_only':False},{}))
        self.assertFalse(same_arguments('list_accounts',{'include_links':False},{}))

    def test_native_projection(self):
        accounts = dict(accounts=[dict(id='A1',email_address='owner@example.invalid')])
        self.assertEqual(metadata_probe.projected_value('list_accounts',accounts),'A1')
        accounts['accounts'].append(dict(id='A2',email_address='owner@example.invalid'))
        with self.assertRaises(RuntimeError):
            metadata_probe.projected_value('list_accounts',accounts)
        with self.assertRaises(ValueError):
            metadata_probe.projected_value('send_message',{})
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(RuntimeError):
                metadata_probe.inputs(Path(folder))
        self.assertEqual(set(metadata_probe.ALLOWED),{step['name'] for case in
            metadata_probe.tasks('a','b','m') for step in case['steps']})

    def test_stable_path_fresh_state(self):
        with tempfile.TemporaryDirectory() as top:
            root=Path(top)
            with interactive.isolated_home(root) as a:
                (a/'sentinel').touch()
            with interactive.isolated_home(root) as b:
                self.assertEqual(a,b)
                self.assertFalse((b/'sentinel').exists())
            (root/'session').mkdir()
            with self.assertRaises(FileExistsError):
                with interactive.isolated_home(root):
                    self.fail('existing path must not be reused')
            self.assertTrue((root/'session').is_dir())
        def stamp(prompt):
            row={}
            bridge.observe(row,{'__verbose':{'prompt':prompt}},0)
            return row['fingerprint']
        self.assertEqual(stamp('same'),stamp('same'))
        self.assertNotEqual(stamp('same'),stamp('edit'))
        log=io.BytesIO(b'prompt state size 576.933 MiB exceeds cache size limit 512.000 MiB, skipping\n')
        self.assertEqual(cp.evidence(log)['skipped_MiB'],[576.933])

    def test_schedule_and_idle_stops(self):
        # Exercise scheduling only. A simulated clock never counts as endurance evidence.
        plan = [(0,'short'),(1,'fresh'),(2,'end')]
        now=[0.]
        clock=SimpleNamespace(monotonic=lambda:now[0],sleep=lambda n: now.__setitem__(0,now[0]+n))
        child=SimpleNamespace(pid=5)
        record=pressure.Sample(0,'test',1,0,0,0,0,0,0,100)
        guard=SimpleNamespace(child=child,history=[record],quiet=lambda:None,check=lambda:None)
        args=SimpleNamespace(seed=19)
        api={'data':[{'id':cp.MODEL}]}
        with patch.object(cp,'direct_evidence',return_value={}),patch.object(endurance,'PLAN',plan),patch.object(endurance,'time',clock), \
             patch.object(cp,'api',return_value=api),patch.object(cp,'emit') as events, \
             patch.object(cp,'stream',return_value=({},'LIME','',{})), \
             patch.object(interactive,'run') as mail:
            endurance.run(guard,io.BytesIO(),args)
            self.assertEqual(now[0],120)
            self.assertEqual(mail.call_count,1)
            self.assertEqual(mail.call_args.args[-1].seed,20)
            self.assertEqual(events.call_args.kwargs['completed_minutes'],2)
            guard.history.append(pressure.Sample(1,'test',1,1,0,0,0,0,0,100))
            with self.assertRaisesRegex(RuntimeError,'swap-outs'):
                endurance.run(guard,io.BytesIO(),args)

    def test_mixed_schedule(self):
        args=SimpleNamespace(seed=719,mixed_mail=True,interleave=False,alternate_accounts=False)
        for minute,kind,expected in [(4,'mail',(9,True,False)),(55,'mail',(23,True,True)),(65,'fresh',(5,False,False))]:
            opts=endurance.mail_options(args,minute,kind)
            self.assertEqual((opts.limit,opts.interleave,opts.alternate_accounts),expected)
        self.assertFalse(args.interleave)

    def test_paired_aborts(self):
        def mock_trial(args,shared,formatted):
            formatted.extend([b'hello', b'same'])
            return dict(battery=100,peak_mask=1,swapout_MiB=int(args.ram==768))
        with patch.object(cp,'trial',side_effect=mock_trial) as trial,patch.object(cp,'emit') as emit:
            with self.assertRaisesRegex(RuntimeError,'resource signal'):
                cp.compare_ram(SimpleNamespace(ram=512))
            self.assertEqual([q.args[0].ram for q in trial.call_args_list],[512,768])
            self.assertEqual(len(set(q.kwargs['shared'] for q in trial.call_args_list)),1)
            self.assertTrue(emit.call_args.kwargs['same_inputs'])

    def test_interleaving(self):
        guard=SimpleNamespace(quiet=lambda:None)
        with patch.object(cp,'direct_evidence',return_value={}), patch.object(cp,'emit') as emit, \
             patch.object(cp,'stream',return_value=({},'LIME','',{})) as ask:
            for case in scenarios():
                interactive.interrupt_mail(case,guard,io.BytesIO(),lambda:None)
            self.assertEqual(ask.call_count,3)
            self.assertEqual([x.kwargs['case'] for x in emit.call_args_list],
                             ['away_refresh','away_page','away_recovery'])

    def test_switchback(self):
        with self.assertRaises(ValueError):
            cp.send_chat(b'{"model":"external","stream":true}')
        log=io.BytesIO(b'slot 0: prompt cache restore took 69.79 ms\n')
        self.assertEqual(cp.evidence(log)['ram_restore_ms'],[69.79])
        guard=SimpleNamespace(quiet=lambda:None,check=lambda:None)
        with patch.object(cp,'direct_evidence',return_value={}),patch.object(cp,'stream',return_value=({},'LIME','',{})) as short, \
             patch.object(cp,'send_chat',return_value=({},'OK','',{})) as replay, \
             patch.object(cp,'emit') as emit:
            interactive.switchback(guard,io.BytesIO(),b'fixed','OK')
            self.assertEqual(short.call_count,9)
            self.assertEqual(replay.call_count,3)
            replay.assert_called_with(b'fixed')
            self.assertEqual(emit.call_args.kwargs['case'],'return_mail')
            self.assertTrue(emit.call_args.kwargs['ok'])

    def test_strict_fixture(self):
        cases=scenarios()
        self.assertEqual(len(set(c['id'] for c in cases)),20)
        self.assertNotEqual(cases[0]['answer'],cases[1]['answer'])
        self.assertNotEqual(cases[0]['answer'],scenarios(1001)[0]['answer'])
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            catalog=dict(tools=[dict(name=name) for name in cove_catalog.READ_ONLY_ORDER])
            (home/'catalog.json').write_text(json.dumps(catalog))
            for i,case in enumerate(cases):
                (home/'case.json').write_text(json.dumps(dict(case,turn=i)))
                raw=[dict(id=0,method='tools/list')]
                for j,step in enumerate(case['steps']):
                    raw.append(dict(id=j+1,method='tools/call',
                               params=dict(name=step['name'],arguments=step['arguments'])))
                raw.append(raw[-1])
                data = ''.join(json.dumps(q)+'\n' for q in raw)
                with patch.object(sys,'stdin',io.StringIO(data)), patch.object(sys,'stdout',io.StringIO()) as output:
                    serve(home)
                results=[json.loads(line)['result'] for line in output.getvalue().splitlines()]
                self.assertEqual(results[0],catalog)
                for step,result in zip(case['steps'],results[1:-1]):
                    self.assertEqual(step['error'],result['isError'])
                    self.assertEqual(step['result'],json.loads(result['content'][0]['text']))
                self.assertTrue(results[-1]['isError'])
            log=[json.loads(line) for line in (home/'events.jsonl').read_text().splitlines()]
            self.assertEqual(sum(not event['valid'] for event in log),20)


if __name__=='__main__':
    unittest.main()
