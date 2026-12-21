"""Single read-only stdio MCP fixture. Run only in a disposable test home."""
import json
from pathlib import Path
import sys

HOME = Path(__file__).parent
TOOL = {
    'name': 'search_messages',
    'description': 'Search synthetic message subjects by exact query and return the matching record. Read only.',
    'inputSchema': {
        'type': 'object',
        'properties': {'query': {'type': 'string', 'description': 'Exact subject query.'}},
        'required': ['query'],
        'additionalProperties': False,
    },
    'annotations': {'readOnlyHint': True, 'destructiveHint': False},
}


def schema(name, description, required, optional=()):
    fields = {k: {'type': 'string'} for k in (*required, *optional)}
    return dict(TOOL, name=name, description=description,
                inputSchema=dict(type='object', properties=fields, required=required,
                                 additionalProperties=False))


# A small read-only subset of Cove Mail's input contract. Only search can succeed.
CATALOG = [
    schema('list_accounts', 'List configured synthetic accounts.', []),
    schema('list_mailboxes', 'List folders for an account.', ['account_id']),
    schema('search_messages', 'Search message metadata. Filter subject with subject, free text with text.',
           ['account_id'], ['mailbox_id', 'text', 'subject', 'sender_email', 'cursor']),
    schema('analyze_mailbox', 'Group senders in a mailbox.', ['account_id', 'mailbox_id']),
]
MULTIPLE = (HOME / 'catalog').exists()


def respond(request):
    method = request['method']
    params = request.get('params', {})
    if method == 'initialize':
        return dict(protocolVersion=params['protocolVersion'], capabilities={'tools': {}},
                    serverInfo={'name': 'synthetic-cove', 'version': '1.0'})
    if method == 'tools/list':
        return {'tools': CATALOG if MULTIPLE else [TOOL]}
    if method == 'tools/call':
        expected = {'account_id': 'A17', 'subject': 'ORCHID-83'} if MULTIPLE else {'query': 'ORCHID-83'}
        valid = params.get('name') == TOOL['name'] and params.get('arguments') == expected
        with (HOME / 'events').open('a') as log:
            log.write('valid\n' if valid else 'invalid\n')
        text = 'Invalid query.'
        if valid:
            code = (HOME / 'answer').read_text()
            text = f'Synthetic result. Invoice ORCHID-83 has tracking code {code}.'
            if MULTIPLE:
                text = json.dumps(dict(messages=[dict(id='M12', subject=f'ORCHID-83 tracking {code}')],
                                       total_count=1, next_cursor=None))
        return {'content': [{'type': 'text', 'text': text}], 'isError': not valid}
    return {}


if __name__ == '__main__':
    for line in sys.stdin:
        request = json.loads(line)
        if 'id' in request:
            print(json.dumps(dict(jsonrpc='2.0', id=request['id'], result=respond(request))), flush=True)
