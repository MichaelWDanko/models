"""Calibrate heterogeneous report length using the owned llama-server tokenizer."""
import http.client
import json
from experiments.runtime import checkpoints as cp


def count(text):
    conn = http.client.HTTPConnection(cp.HOST,cp.PORT,timeout=10)
    try:
        conn.request('POST','/tokenize',json.dumps(dict(content=text,add_special=False)),
                     {'Content-Type':'application/json'})
        result = conn.getresponse()
        if result.status != 200:
            raise RuntimeError('tokenizer unavailable')
        return len(json.loads(result.read())['tokens'])
    finally:
        conn.close()


def workload(target, guard):
    guard.phase = 'sizing'
    parts = sections()
    first = 'Signed intake. The original owner is EMBER-17. The original site is LIMA-04.\n'
    middle = 'Draft proposal. Move the project to TOPAZ-88. Reviewers rejected this proposal.\n'
    last = 'Signed final amendment. Ownership transfers to RUBY-42. The site is unchanged.\n'
    n = target//55
    for _ in range(8):
        guard.quiet()
        body = first + ''.join(parts[:n//2]) + middle + ''.join(parts[n//2:n]) + last
        tokens = count(body)
        if abs(tokens+45-target) < target*.006:
            break
        n = min(len(parts),max(3,round(n*(target-45)/tokens)))
    else:
        raise ValueError('document sizing outside tolerance')
    cp.emit(sized=tokens, target=target, records=n)
    for name, question, answer in [
        ('owner', 'Who is the current owner?', 'RUBY-42'),
        ('repeat', 'Who is the current owner?', 'RUBY-42'),
        ('early', 'Which owner signed the original intake?', 'EMBER-17'),
        ('middle', 'Which proposed project destination was rejected?', 'TOPAZ-88'),
        ('site', 'What is the unchanged site?', 'LIMA-04'),
        ('amended', 'Who is the current owner?', 'SAPPHIRE-99'),
        ('revisit', 'Who is the current owner?', 'RUBY-42')]:
        report = body.replace('RUBY-42','SAPPHIRE-99') if name == 'amended' else body
        yield name,[cp.message('system','Read the synthetic report. Reply with the requested identifier only.'),
                    cp.message('user',report+'\nQuestion: '+question)],answer,False


def sections() -> list[str]:
    """Create varied synthetic material with distinct vocabulary and shape."""
    names = ("Aster", "Beryl", "Cedar", "Dahlia", "Elm", "Fennel", "Garnet", "Hazel")
    result = []
    for i in range(1, 1601):
        month = (i % 12) + 1
        day = (i % 27) + 1
        name = names[i % len(names)]
        kind = i % 5
        if kind == 0:
            result.append(f"EMAIL {i:04d} | 2026-{month:02d}-{day:02d} | from={name.lower()}@example.test | subject=weekly reconciliation | body=Batch {i:04d} closed with no external action. The sender requested a read-only review and the attachment was synthetic.\n")
        elif kind == 1:
            result.append(f"MINUTES {i:04d} | attendees={name}, Rowan, Sol | decision=defer | action=verify ledger row {i:04d} | owner={name} | due=2026-{month:02d}-{day:02d}. This approval applies to the weekly ledger only.\n")
        elif kind == 2:
            result.append(f"SCHEDULE {i:04d} | {2026 + i % 2}-{month:02d}-{day:02d} | 09:{i % 6}0 review / 13:{(i + 2) % 6}0 archive / 16:{(i + 4) % 6}0 close. Timezone is UTC.\n")
        elif kind == 3:
            result.append(f"TABLE row={i:04d}; region={name}; units={100 + i % 900}; variance={(i % 19) - 9}; confidence={(i % 97) + 3}%; status=synthetic.\n")
        else:
            result.append(f"MEMO {i:04d}: compare archive key K-{i:05d} with ledger key L-{(i * 7) % 100000:05d}. The proposed change is informational, requires review, and does not authorize sending mail.\n")
    return result
