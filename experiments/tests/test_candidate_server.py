"""Offline checks for native effort markers and candidate transport."""
from email.message import Message
import io
import json
import unittest
from unittest.mock import patch
from experiments.runtime import candidate_server
from experiments.runtime import study_proxy


class Native(unittest.TestCase):
    def test_controls_and_native_marker(self):
        settings = study_proxy.settings
        for name, value, marker in [('muse','low','Reasoning strength: 8.'),
                                    ('oss-low','low','Reasoning: low'),
                                    ('oss-medium','medium','Reasoning: medium')]:
            with candidate_server.native(name):
                body = study_proxy.settings(dict(model='x', stream=True), True, 'x')
                self.assertEqual(body['reasoning_effort'], value)
                self.assertEqual(body['chat_template_kwargs'], dict(reasoning_effort=value))
                row = study_proxy.row_start()
                study_proxy.observe(row, {'__verbose': {'prompt': marker}})
                self.assertTrue(row['effort_confirmed'])
                self.assertNotIn('think_marker', row)
                with self.assertRaises(RuntimeError):
                    study_proxy.observe(row, {'__verbose': {'prompt': 'Reasoning: high'}})
            self.assertIs(settings, study_proxy.settings)

    def test_override_on_medium_only_before_catalog_and_runtime_checks(self):
        relay = study_proxy.Relay
        sample = dict(model='x', messages=[], tools=[{'name':'test'}], reasoning_effort='low')
        with candidate_server.native('oss-medium'):
            handler = object.__new__(study_proxy.Relay)
            raw = json.dumps(sample).encode()
            handler.path = '/v1/chat/completions'
            handler.rfile = io.BytesIO(raw)
            handler.headers = Message()
            handler.headers['Content-Length'] = str(len(raw))
            seen = []
            with patch.object(relay, 'do_POST', lambda h: seen.append(json.load(h.rfile))):
                handler.do_POST()
            self.assertEqual(seen, [dict(sample, reasoning_effort='medium')])
        self.assertIs(relay, study_proxy.Relay)

    def test_nonstream_retry_requires_same_model_and_omits_private_fields(self):
        with candidate_server.native('qwen38'):
            for model in ('other', None):
                with self.assertRaises(RuntimeError):
                    study_proxy.settings(dict(model=model), False, 'expected')
            wire = study_proxy.settings(dict(model='expected', stream=False), False, 'expected')
            self.assertTrue(wire['stream'])
            self.assertTrue(wire['_single_reply'])
        row = dict(done=True, answer='', call_id='id', finish='tool_calls', reasoning='omitted',
                   requests={0: ['lookup', '{}']}, prompt=27, generated=11)
        raw = candidate_server.single_reply('expected', row)
        self.assertNotIn(b'omitted', raw)
        message = json.loads(raw)['choices'][0]['message']
        self.assertEqual(message['tool_calls'][0]['function']['arguments'], '{}')
        with self.assertRaises(ValueError):
            candidate_server.single_reply('expected', dict(row, done=False))
