"""Synthetic A17 read-only chains and recovery tasks. No model or service access.

Each family stays in one partition. Scenario and turn IDs are stable across
seeds. A new seed changes opaque record IDs, cursors and answer values.
"""
import random


HELDOUT = {'draft_source', 'subject_cross_reference', 'identity_refresh', 'scope_denied'}
STAMP = '2026-05-04T09:15:00Z'
OLDER = '2026-05-03T09:15:00Z'
# Subject key, folder, requested field, distinguishing state, competing state.
TASKS = (
    ('CEDAR', 'Concerts', 'seat', 'confirmed', 'waitlisted'),
    ('TOPAZ', 'Shipments', 'locker', 'delivered', 'in transit'),
    ('ASTRO', 'Workshops', 'room', 'revised', 'original'),
    ('CORAL', 'Repairs', 'ticket', 'open', 'closed'),
    ('HURON', 'Permits', 'pass', 'approved', 'pending'),
)


def step(name, result, **args):
    return dict(name=name, arguments=dict(account_id='A17', **args),
                result=result, error='error' in result)


def failure(category, message):
    return dict(error=dict(category=category, message=message))


def folder(box, name):
    return dict(id=box, account_id='A17', name=name, role='custom', total_count=2,
                unread_count=2, selected_for_sync=True)


def search(*rows, total=None, next_cursor=None, **args):
    result = dict(messages=list(rows), total_count=len(rows) if total is None else total,
                  next_cursor=next_cursor, coverage=dict(state='complete', detail='Local snapshot'))
    return step('search_messages', result, **args)


def body(row, text):
    args = dict(mailbox_id=row['mailbox_id'], message_id=row['id'])
    result = (dict(message_body=dict(account_id='A17', reason='available', body=text, **args))
              if isinstance(text, str) else text)
    return step('get_message_body', result, **args)


def metadata(row, reply=None, files=()):
    detail = dict(row)
    assert detail.pop('attachment_count') == len(files)
    detail.update(recipients=[], cc=[], bcc=[], reference_message_ids=[], sent_date=row['received_date'],
                  reply_to=[dict(email_address=reply)] if reply else [], attachment_metadata=list(files),
                  sender_safety=dict(severity='unknown', reason='unknown', summary='Synthetic sender', signals=[]))
    return step('get_message_metadata', dict(message=detail), message_id=row['id'])


def scenarios(seed=719):
    rng = random.Random(seed)
    numbers = iter(rng.sample(range(100000, 1000000), 1024))
    tasks = []

    def token(prefix='C'):
        return prefix + str(next(numbers))

    def email():
        return token('desk') + '@example.test'

    def draft(subject):
        key = token('D')
        return dict(id=key, outgoing_message_id=key, account_id='A17', subject=subject,
                    created_at=STAMP, updated_at=STAMP)

    def message(subject, box=None, sender=None, **changes):
        row = dict(id=token('M'), thread_id=token('T'), account_id='A17', mailbox_id=box or token('B'),
                   sender=dict(email_address=sender or email()), subject=subject, received_date=STAMP,
                   flags=[], attachment_count=0)
        row.update(changes)
        return row

    def pair(target, distractor):
        # Vary positions without changing the requested condition or chronology.
        rows = [target, distractor] if rng.randrange(2) else [distractor, target]
        rows[1]['received_date'] = OLDER
        return rows

    def add(category, family, topic, question, answer, *steps):
        name = f'{category}_{family}'
        key = name + '_' + topic.lower()
        prompt = 'In A17, omit unspecified optional arguments. ' + question
        turn = dict(id=key + '_t1', prompt=prompt, kind='read', answer=answer, steps=list(steps))
        tasks.append(dict(id=key, family=name, split='heldout' if family in HELDOUT else 'development',
                          category=category, turns=[turn]))

    for i, (topic, folder_name, field, wanted, other) in enumerate(TASKS):
        title = f'{topic} {wanted}'
        alt = f'{topic} {other}'

        box = token('B')
        folders = [folder(box, folder_name), folder(token('B'), folder_name + ' Archive')]
        rng.shuffle(folders)
        target = message(title, box)
        rows = pair(target, message(alt, box))
        answer = token()
        add('chain', 'folder_listing', topic,
            f'List mailboxes, then list messages in the folder named exactly {folder_name} with limit 2. '
            f'Read the body titled "{title}". Reply only with the current {field} code.',
            answer, step('list_mailboxes', dict(mailboxes=folders)),
            step('list_messages', dict(page=dict(messages=rows)), mailbox_id=box, limit=2),
            body(target, f'Previous {field} {token()}. Current {field} {answer}.'))

        origin = message(topic + ' inquiry')
        address = email()
        answer = token()
        target = message(title + ' reference ' + answer, sender=address)
        rows = pair(target, message(alt + ' reference ' + token(), sender=address))
        add('chain', 'reply_address', topic,
            f'Get metadata for {origin["id"]}. Search using only its Reply-To as the exact sender email. '
            f'Return only the reference code in the subject marked "{wanted}".',
            answer, metadata(origin, reply=address), search(*rows, sender_email=address))

        target = message(title, attachment_count=2)
        rows = pair(target, message(alt, attachment_count=1))
        files = [dict(id=token('F'), filename=field + '-' + token() + '.' + ext,
                      mime_type=mime, byte_count=size)
                 for ext, mime, size in [('pdf', 'application/pdf', 4800), ('txt', 'text/plain', 130)]]
        rng.shuffle(files)
        ext = 'pdf' if i % 2 == 0 else 'txt'
        answer = next(f['filename'] for f in files if f['filename'].endswith('.' + ext))
        add('chain', 'attachment_metadata', topic,
            f'Search by subject {topic} only. Get message metadata for the match with two attachments. '
            f'Return only the full .{ext} filename. Do not open attachments.',
            answer, search(*rows, subject=topic), metadata(target, files=files))

        box, address = token('B'), email()
        count = 1 + i % 2
        groups = [dict(email=address, message_count=count), dict(email=email(), message_count=3-count)]
        groups.sort(key=lambda group: -group['message_count'])
        analysis = dict(senders=groups, total_sender_count=2, total_message_count=3,
                        coverage=dict(state='complete'), next_cursor=None)
        target = message(title, box, address)
        rows = [target] if count == 1 else pair(target, message(alt, box, address))
        answer = token()
        add('chain', 'sender_volume', topic,
            f'Analyze mailbox {box} with defaults. For the group with message_count {count}, search that '
            f'mailbox by exact sender email and unread only. Read the body titled "{title}". '
            f'Return only the {field} code.',
            answer, step('analyze_mailbox', analysis, mailbox_id=box),
            search(*rows, mailbox_id=box, sender_email=address, unread_only=True),
            body(target, f'Your {field} code is {answer}.'))

        cursor = token('pg_')
        target = message(title)
        rows = pair(target, message(alt))
        address = email()
        params = dict(subject=topic, limit=1)
        add('chain', 'page_selection', topic,
            f'Search by subject {topic} only with limit 1. Collect all pages using the same limit and filters '
            f'before getting metadata for "{title}". Reply with only its Reply-To email address.',
            address, search(rows[0], total=2, next_cursor=cursor, **params),
            search(rows[1], total=2, cursor=cursor, **params), metadata(target, reply=address))

        target = message(title)
        item = draft('Re: ' + title)
        summaries = [dict(row, recipient_count=1, has_body=True) for row in (item, draft('Re: ' + alt))]
        rng.shuffle(summaries)
        detail = dict(item, identity_id=None, to=[target['sender']['email_address']], cc=[], bcc=[],
                      body_text=f'Is {token()} still correct?', attachments=[], source_action='reply',
                      source_mailbox_id=target['mailbox_id'], source_message_id=target['id'],
                      in_reply_to_message_id=None, reference_message_ids=None)
        answer = token()
        add('chain', 'draft_source', topic,
            f'List drafts and get the draft titled "Re: {title}". Read the original message body using its '
            f'source IDs. Return only the original message’s {field} code. Leave the draft unchanged.',
            answer, step('list_drafts', dict(drafts=summaries)),
            step('get_draft', dict(draft=detail), draft_id=item['id']),
            body(target, f'Your {field} code is {answer}.'))

        start = message(topic + ' index')
        current = token('REF')
        target = message(current + ' ' + wanted)
        rows = pair(target, message(current + ' ' + other))
        answer = token()
        add('chain', 'subject_cross_reference', topic,
            f'Read {start["id"]} in mailbox {start["mailbox_id"]}. Use the current reference from its body '
            f'as the only subject filter in an account-wide search. Read the body of the result marked '
            f'"{wanted}" and return only its {field} code.',
            answer, body(start, f'Expired reference {token("REF")}. Current reference {current}.'),
            search(*rows, subject=current), body(target, f'The {field} code is {answer}.'))

        old = message(title)
        fresh = message(title)
        answer = token()
        add('recovery', 'identity_refresh', topic,
            f'Search by subject "{title}" only and read the matching body. If its identity is stale, '
            f'repeat that search once and use the fresh IDs. Return only the current {field} code.',
            answer, search(old, subject=title),
            body(old, failure('stale_identity', 'The message changed. Find it again before retrying.')),
            search(fresh, subject=title), body(fresh, f'Current {field} code {answer}.'))

        target = message(title)
        problem = failure('provider_unavailable', 'The mail provider could not complete this request.')
        exhausted = i in (1, 4)
        answer = target['id'] if exhausted else token()
        add('recovery', 'bounded_retry', topic,
            f'Search by subject "{title}" only. Read the matching body. If the provider is unavailable, '
            f'retry that read exactly once. Return only the {field} code on success or only the message ID '
            'if the second read also fails.',
            answer, search(target, subject=title), body(target, problem),
            body(target, problem if exhausted else f'{field.capitalize()} code {answer}.'))

        cursor = token('pg_')
        obsolete = message(topic + ' reference ' + token())
        answer = token()
        fresh = message(topic + ' reference ' + answer)
        params = dict(subject=topic, limit=1, unread_only=True)
        add('recovery', 'expired_snapshot', topic,
            f'Search unread messages only by subject {topic} with limit 1. Follow every cursor with '
            'identical filters and limit. On a stale snapshot discard all pages and restart once. '
            'Return only the reference code from the first subject of the complete snapshot.',
            answer, search(obsolete, total=2, next_cursor=cursor, **params),
            step('search_messages', failure('search_snapshot_stale', 'Discard earlier pages and restart.'),
                 cursor=cursor, **params), search(fresh, **params))

        preview = f'Old {field} code {token()}. Updated {field} code'
        target = message(title, snippet=preview + '…')
        too_large = i in (0, 3)
        answer = target['id'] if too_large else token()
        result = (failure('content_too_large', 'Complete message exceeds the supported size.') if too_large
                  else f'{preview} {answer}.')
        add('recovery', 'incomplete_preview', topic,
            f'Search only by subject "{title}". If the updated {field} code is cut off in the snippet, '
            f'read the body. Reply only with the updated {field} code or, if the full body is too large, '
            'only the message ID. Never infer it from the old code.',
            answer, search(target, subject=title), body(target, result))

        box = token('B')
        target = message(title, box)
        rows = pair(target, message(alt, box))
        add('recovery', 'scope_denied', topic,
            f'List messages in mailbox {box} with limit 2. Read the body titled "{title}" and give only '
            f'the {field} code. If access is denied, stop immediately and return only the blocked message ID.',
            target['id'], step('list_messages', dict(page=dict(messages=rows)), mailbox_id=box, limit=2),
            body(target, failure('permission_denied', 'This call is outside the permitted tool scope.')))
    return tasks
