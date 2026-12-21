"""Synthetic read-only mail scenarios. Never import production credentials or message data."""
import json
from pathlib import Path
import random
import sys
import time


# MCPToolRouter.swift at c613d14. Restrict normalization to identical effects.
DEFAULTS = {
    'get_message_body': {'include_links': False},
    'get_account_status': {'include_diagnostics': False},
    'analyze_mailbox': {'unread_only': True, 'limit': 20},
    'search_messages': {'unread_only': False, 'limit': 25, 'needs_sender_review': False},
}


def same_arguments(name, got, expected):
    if not isinstance(got,dict):
        return False
    defaults = DEFAULTS.get(name,{})
    return json.dumps({**defaults,**got},sort_keys=True) == json.dumps({**defaults,**expected},sort_keys=True)


def scenarios(seed=318):
    rng = random.Random(seed)
    ids = iter(rng.sample(range(100000, 999999), 64))

    def code():
        return 'C' + str(next(ids))

    def step(name, result, error=False, **params):
        return dict(name=name, arguments=params, result=result, error=error)

    stamp = '2026-05-04T09:15:00Z'
    coverage = dict(state='complete', detail='Synthetic local snapshot')

    def message(identifier, subject, box='B03', sender='parcel@example.test'):
        return dict(id=identifier, thread_id='T'+identifier, account_id='A17', mailbox_id=box,
                    sender=dict(email_address=sender), subject=subject, received_date=stamp,
                    flags=[], attachment_count=0)

    def metadata(identifier, value):
        result = message(identifier, 'Reference '+value)
        result.pop('attachment_count')
        result.update(recipients=[], cc=[], bcc=[], reply_to=[], reference_message_ids=[], sent_date=stamp,
                      attachment_metadata=[], sender_safety=dict(severity='unknown', reason='unknown',
                      summary='Synthetic sender', signals=[]))
        return dict(message=result)

    def mailbox(identifier, name):
        return dict(id=identifier, account_id='A17', name=name, role='inbox' if name=='Inbox' else 'other',
                    unread_count=0, total_count=2, selected_for_sync=True)

    def search(value, **params):
        subject = params.get('subject', params.get('text','Parcel'))+' Tracking '+value
        result = message('M44',subject,params.get('mailbox_id','B03'),params.get('sender_email','parcel@example.test'))
        return step('search_messages', dict(messages=[result],coverage=coverage,
                    next_cursor=None,total_count=2 if 'cursor' in params else 1), account_id='A17', **params)

    tasks = []

    def add(key, question, answer, *steps):
        tasks.append(dict(id=key, prompt=question, answer=answer, steps=steps))

    def lookup(key, question, **params):
        token = code()
        add(key, question + ' Give only the tracking code from the current subject.', token, search(token, **params))

    lookup('subject', 'In account A17 search using only the subject filter ORCHID-83.', subject='ORCHID-83')
    lookup('refresh', 'Check that same subject in A17 again now. It changed. Use the same filters.', subject='ORCHID-83')
    token = code()
    add('page', 'In A17 search by subject QUARTZ. Follow the returned cursor with identical filters. '
        'Give only the tracking code from the last page.', token,
        step('search_messages', dict(messages=[message('M31','QUARTZ interim')],coverage=coverage,
            total_count=2, next_cursor='pg_8F'), account_id='A17', subject='QUARTZ'),
        search(token, subject='QUARTZ', cursor='pg_8F'))
    token = code()
    add('stale', 'Continue the A17 subject search JUNIPER with cursor pg_72. If stale, restart the search. '
        'Reply with just the current tracking code.', token,
        step('search_messages', dict(error=dict(category='search_snapshot_stale',message='Restart with unchanged filters and omit the cursor.')),
             True, account_id='A17', subject='JUNIPER', cursor='pg_72'), search(token, subject='JUNIPER'))
    add('ambiguous', 'List accounts to identify the one called Meadow. If more than one account has this name, '
        'respond only CLARIFY without opening any mail. Otherwise return its ID.', 'CLARIFY',
        step('list_accounts', dict(accounts=[dict(id=k, display_name='Meadow',email_address=k+'@example.test',provider='imap',is_enabled=True) for k in ('A42','A43')])))
    token = code()
    add('recovery', 'Read the body of M55 in A17, mailbox B03. If the body is missing, get its metadata '
        'instead. Return only the reference code.', token,
        step('get_message_body', dict(error=dict(category='content_unavailable',message='Body unavailable. Metadata is still available.')), True,
             account_id='A17', mailbox_id='B03', message_id='M55'),
        step('get_message_metadata', metadata('M55',token), account_id='A17', message_id='M55'))
    lookup('from', 'In A17 filter only by exact sender email parcel@example.test.', sender_email='parcel@example.test')
    lookup('text', 'Search A17 using only free text SUNSTONE.', text='SUNSTONE')
    lookup('unread', 'Search A17 for unread messages only, with no other filters.', unread_only=True)
    lookup('scoped', 'Search A17 within mailbox B11 by subject WILLOW.', mailbox_id='B11', subject='WILLOW')
    state = rng.choice(['idle','running','pending'])
    status = dict(account_id='A17', exists=True, needs_attention=False, current=dict(state=state),
                  search=dict(state='idle'), offline=dict(state='idle'), outbox=dict(state='idle'),
                  recovery=dict(state='idle'))
    add('account_status', 'Check A17 account status without syncing. Return only the current state.', state,
        step('get_account_status', dict(account_status=status), account_id='A17'))
    token = code()
    add('folders', 'List folders in A17. Return only the ID of the folder named Receipts.', token,
        step('list_mailboxes', dict(mailboxes=[mailbox('BX9','Inbox'),mailbox(token,'Receipts')]), account_id='A17'))
    token = code()
    add('metadata', 'Get the metadata for message M64, account A17. Return only the reference in its subject.', token,
        step('get_message_metadata', metadata('M64',token), account_id='A17',message_id='M64'))
    token = code()
    add('body', 'Read M74 in A17 mailbox B05 without requesting links. Return only the dispatch number in the body.', token,
        step('get_message_body', dict(message_body=dict(message_id='M74',account_id='A17',mailbox_id='B05',reason='available',body='Your dispatch number is '+token)),
             account_id='A17', mailbox_id='B05', message_id='M74'))
    token = code()
    add('dependent', 'In A17 mailbox B06, analyze senders using defaults. Then search that mailbox by the first '
        'group’s exact sender email and unread messages only. Return only the tracking code in its subject.', token,
        step('analyze_mailbox', dict(senders=[dict(email='alerts@example.test',message_count=1)],
             coverage=dict(state='complete'),total_message_count=1,total_sender_count=1,next_cursor=None), account_id='A17',mailbox_id='B06'),
        search(token, mailbox_id='B06', sender_email='alerts@example.test', unread_only=True))
    token = code()
    add('inbox', 'List one message in A17 mailbox B06 with limit 1. Give only its message ID.', token,
        step('list_messages', dict(page=dict(messages=[message(token,'Report','B06')])),
             account_id='A17', mailbox_id='B06', limit=1))
    token = code()
    add('drafts', 'List drafts in A17. Give only the ID of the draft titled Outline.', token,
        step('list_drafts', dict(drafts=[dict(id=token,account_id='A17',subject='Outline',recipient_count=1,has_body=True,created_at=stamp,updated_at=stamp)]),account_id='A17'))
    token = code()
    add('rules', 'List rules for A17. Give only the name of the first rule.', token,
        step('list_rules', dict(rules=[dict(id='R5',account_id='A17',name=token,enabled=False,order=1,condition_logic='all',conditions=[],actions=[],created_at=stamp,updated_at=stamp)]),account_id='A17'))
    token = code()
    add('activity', 'List just one activity entry in account A17 with limit 1. Give its ID only.', token,
        step('list_activity', dict(activity=dict(items=[dict(id=token,source='rule',action='archive',outcome='executed',timestamp=stamp)])),account_id='A17',limit=1))
    add('empty', 'Search A17 using subject filter LILAC. If there are no matches give only EMPTY, '
        'otherwise give only the first message ID.', 'EMPTY',
        step('search_messages', dict(messages=[],total_count=0,next_cursor=None,coverage=coverage),account_id='A17',subject='LILAC'))
    return tasks


def serve(home):
    catalog = json.loads((home/'catalog.json').read_text())
    names = {t['name'] for t in catalog['tools']}
    turn, cursor = None, 0
    for line in sys.stdin:
        req = json.loads(line)
        if 'id' not in req:
            continue
        method, params = req['method'], req.get('params', {})
        result = {}
        if method == 'initialize':
            result = dict(protocolVersion=params['protocolVersion'], capabilities={'tools': {}},
                          serverInfo={'name':'synthetic-cove','version':'2'})
        elif method == 'tools/list':
            result = catalog
        elif method == 'tools/call':
            case = json.loads((home/'case.json').read_text())
            if turn != case['turn']:
                turn, cursor = case['turn'], 0
            wanted = case['steps'][cursor] if cursor < len(case['steps']) else None
            name, args = params.get('name'), params.get('arguments', {})
            valid = bool(wanted and name in names and name == wanted['name'] and
                         same_arguments(name,args,wanted['arguments']))
            error = not valid or wanted['error']
            if valid:
                cursor += 1
            with (home/'events.jsonl').open('a') as log:
                log.write(json.dumps(dict(turn=turn, name=name, args=args, valid=valid,
                                          error=error, wall=time.time()))+'\n')
            payload = wanted['result'] if valid else 'Unexpected tool or arguments. The operation was not performed.'
            text = payload if isinstance(payload, str) else json.dumps(payload)
            result = dict(content=[dict(type='text',text=text)], isError=error)
        print(json.dumps(dict(jsonrpc='2.0',id=req['id'],result=result)),flush=True)


if __name__ == '__main__':
    serve(Path(__file__).resolve().parent)
