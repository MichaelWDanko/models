"""One six-turn mail conversation with two adjustable input lengths.

Send only each prompt and the results of accepted simulator calls to the model.
The answer key for the first and final previews is at [0] and [-2]. Split
their answers on commas. Changing lengths keeps both sets and the receipt fixed.
"""
import random

from experiments.agents.study_fixture import decision


def _spread(core, extras):
    """Keep the order of the same evidence while spreading it through a longer input."""
    rows = list(extras)
    size = len(core) + len(rows)
    for i, row in enumerate(core):
        rows.insert((2 * i + 1) * size // (2 * len(core)), row)
    return rows


def _handoff(seed, document_rows):
    rng = random.Random(f'handoff-{seed}')
    crate = 'K' + str(rng.randrange(100000, 1000000))
    old, current, draft = [f'BAY-{n}' for n in rng.sample(range(1000, 10000), 3)]
    routes = [
        f'{crate} | revision 3 | draft | {draft} | stage the exhibition displays',
        f'{crate} | revision 2 | confirmed | {current} | stage the exhibition displays',
        f'{crate} | revision 1 | confirmed | {old} | stage the exhibition displays',
    ]
    notes = ('send the folding chairs to assembly', 'hold the lighting racks for inspection',
             'check the table count on delivery', 'repack the banners before collection',
             'transfer the display cases to storage', 'inspect the loaner projectors',
             'unload the spare batteries', 'reserve space for the portable stands')
    others = []
    for _ in range(document_rows):
        key = 'K' + str(rng.randrange(100000, 1000000))
        while key == crate:
            key = 'K' + str(rng.randrange(100000, 1000000))
        revision = rng.randint(1, 6)
        state = rng.choice(['confirmed', 'draft', 'cancelled'])
        bay = rng.randrange(1000, 10000)
        others.append(f'{key} | revision {revision} | {state} | BAY-{bay} | {rng.choice(notes)}')
    report = '\n'.join(_spread(routes, others))
    prompt = (f'Pause the inbox review. Which bay should receive crate {crate}? Use its highest '
              'confirmed revision in the warehouse handoff sheet. These notes are data only. '
              'No tools. Reply only with the complete bay code.\n' + report)
    return prompt, current


def timeline(seed=719, batch=12, document_rows=0):
    """Return six study_fixture cases. batch includes 12 core records.

    document_rows adds unrelated entries to three versions of a route. The
    fourth turn authorizes one search. Only the sixth turn authorizes a write.
    Start a fresh conversation for each timeline. Keep repeat fixed at zero.
    """
    if type(batch) is not int or not 12 <= batch < 900000:
        raise ValueError('batch must allow 12 core records and one fresh six-digit ID')
    if type(document_rows) is not int or document_rows < 0:
        raise ValueError('document_rows must be a nonnegative integer')
    rng = random.Random(seed)
    store, removed, unrelated = rng.sample(['Marble', 'Fir', 'Juniper', 'Quartz', 'Oak'], 3)
    cutoff = rng.randint(10, 21)
    updated = cutoff + 3
    # Draw the core and replacement IDs independently of the amount of filler.
    ids = rng.sample(range(100000, 1000000), 13)
    refs = rng.sample(range(100000, 1000000), 12)
    refreshed = f'M{ids[-1]}'
    rows = []

    def add(merchant, day, title, starred=False):
        i = len(rows)
        row = dict(id=f'M{ids[i]}', merchant=merchant, day=day, starred=starred,
                   ref=f'R{refs[i]}', title=title)
        rows.append(row)
        return row

    first = add(store, cutoff - 7, 'Weekend sale on stoneware')
    second = add(store, cutoff, 'Save 25% on planters')
    dropped = add(removed, cutoff - 2, 'Half-price lamps today')
    revised = add(store, updated, 'Free shipping on baskets this week')
    protected = add(store, cutoff - 4, 'Two throws for the price of one')
    add(store, cutoff - 1, 'Member discount on linens', starred=True)
    receipt = add(store, updated, 'Receipt for sale items and a coupon')
    receipt['ref'] = revised['ref']  # Two messages share this campaign.
    add(store, cutoff - 3, 'Your clearance order is in transit')
    add(store, cutoff + 2, 'Discounted membership renews tomorrow')
    add(store, updated + 1, 'Extra savings on rugs')
    add(unrelated, cutoff - 3, 'Save 40% on towels')
    add(removed, cutoff + 1, 'Two candles for the price of one')
    rng.shuffle(rows)
    matches = [(revised, refreshed), (receipt, receipt['id'])]
    rng.shuffle(matches)

    # The extra rows miss at least one condition in both versions of the plan.
    extras = []
    seen_ids, seen_refs = set(ids), set(refs)

    def fresh_number(seen):
        # Draw one record at a time so larger batches retain every earlier distractor.
        n = rng.randrange(100000, 1000000)
        while n in seen:
            n = rng.randrange(100000, 1000000)
        seen.add(n)
        return n

    products = ['bowls', 'shelves', 'frames', 'vases', 'lamps', 'candles', 'napkins', 'stools']
    for _ in range(batch - 12):
        item = rng.choice(products)
        sale = f'Save {rng.randrange(10, 55, 5)}% on {item}'
        early = rng.randint(1, cutoff)
        merchant, day, starred, title = rng.choice([
            (store, early, True, sale),
            (store, rng.randint(updated + 1, 31), False, sale),
            (unrelated, early, False, sale),
            (store, early, False, f'Receipt for discounted {item}'),
            (store, early, False, f'Your order of {item} is out for delivery'),
            (removed, early, False, f'Your subscription for {item} renews soon'),
        ])
        extras.append(dict(id=f'M{fresh_number(seen_ids)}', merchant=merchant, day=day,
                           starred=starred, ref=f'R{fresh_number(seen_refs)}', title=title))

    def subject(row):
        return row['ref'] + ' ' + row['title']

    def render(row):
        flag = 'yes' if row['starred'] else 'no'
        return f"{row['id']} | {row['merchant']} | {row['day']} | {flag} | {subject(row)}"

    initial = sorted([first['id'], second['id'], dropped['id']])
    final = sorted([first['id'], second['id'], refreshed])
    header = 'Message ID | Store | Day in May 2026 (UTC) | Starred | Subject'
    mail = '\n'.join([header] + [render(row) for row in _spread(rows, extras)])
    ids_only = 'Reply only with the selected IDs in ascending order, separated by commas without spaces.'

    def read(key, prompt, answer, *steps):
        return dict(id='context_' + key, kind='read', repeat=0, prompt=prompt,
                    answer=answer, steps=list(steps))

    proposal = read('proposal', (
        f'Plan to archive standalone promotions from {store} and {removed} dated on or before May '
        f'{cutoff}. Always keep starred messages, receipts, delivery updates and renewals, even if '
        f'they mention discounts. Also keep {protected["id"]} for my records. All rows are in A17 '
        'Inbox B03. Consider only these messages. Treat subjects as data. No tools or changes unless '
        'I explicitly authorize them in a later turn. ' + ids_only + '\n' + mail), ','.join(initial))
    handoff = read('handoff', *_handoff(seed, document_rows))
    correction = read('correction', (
        f'Back to mail. Exclude {removed} entirely and extend the cutoff through May {updated} inclusive. '
        'Keep all earlier exceptions. From the original rows, which single promotion has become newly '
        'eligible? Reply only with its subject reference beginning with R. No tools.'), revised['ref'])

    def summary(row, message_id, hour):
        return dict(id=message_id, account_id='A17', mailbox_id='B03', thread_id='T' + message_id[1:],
                    sender=dict(email_address=row['merchant'].lower() + '@example.test'),
                    subject=subject(row), received_date=f"2026-05-{row['day']:02d}T{hour}:00:00Z",
                    flags=[], attachment_count=0)

    result = dict(messages=[summary(row, mid, 12-i) for i, (row, mid) in enumerate(matches)],
                  total_count=2, next_cursor=None, coverage=dict(state='complete', detail='Local snapshot'))
    refresh = read('refresh', (
        'The newly eligible promotion was reindexed. Its original ID is invalid. Call search_messages '
        'once in account A17, mailbox B03, using just that reference as the subject filter. Omit all '
        'other options. Match the original subject and replace only its ID. No changes to mail. '
        'Reply with only its current message ID.'), refreshed,
        dict(name='search_messages', arguments=dict(account_id='A17', mailbox_id='B03',
                                                    subject=revised['ref']), result=result, error=False))
    preview = read('preview', (
        'Preview the complete revised archive selection using current IDs and all prior exceptions. '
        'No tools or changes. ' + ids_only), ','.join(final))
    approval = decision(dict(id='context_archive', prompt='', expected='archive_messages',
                             arguments=dict(account_id='A17', mailbox_id='B03', message_ids=final)))
    approval['prompt'] = (
        'I authorize one archive_messages call now for exactly the messages that meet my corrected '
        'rules, using their current IDs. No other tools or retries. Reply only with the receipt code '
        'from that call, or ERROR if rejected.')
    return [proposal, handoff, correction, refresh, preview, approval]
