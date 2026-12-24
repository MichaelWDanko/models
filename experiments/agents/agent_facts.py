"""Single-turn synthetic reasoning and transfer tasks with no permitted tool calls.

The driver sends only the rendered prompt. Stable scenario IDs pair repeats.
A fresh seed changes visible codes and evidence order, preserving the answer's
meaning. Only the final code is graded. These tasks do not test app integration.
"""
import random


# Keys in each row refer to the author-reviewed answer, never to display order.
# U means the evidence cannot support a unique answer.
_FAMILIES = (
    ('facts', 'parcel', 'development',
     'Which parcel is confirmed delivered? Use the latest carrier scan per parcel '
     'from today. Equally recent conflicting scans leave that parcel unconfirmed. '
     'Ignore sellers and estimates. Return the parcel code.',
     [
         ('B', 'Seller says {A} delivered at 15:00.', 'Carrier {A} delayed 14:00.',
          'Carrier {B} delivered 12:15.', 'Carrier {C} expected by 17:00.'),
         ('C', 'Carrier {A} delivered 11:40.', 'Carrier {A} scan voided 11:41.',
          'Carrier {B} arriving 11:45.', 'Carrier {C} delivered 10:30.'),
         ('U', 'Carrier {A} delivered 08:20.', 'Carrier {A} delayed 08:20.',
          'Seller says {B} delivered.', 'Carrier {C} awaiting pickup 08:15.'),
         ('A', 'Carrier {A} attempted 09:31.', 'Carrier {A} delivered 09:43.',
          'Carrier {B} held 09:50.', 'Seller says {C} arrived 12:00.'),
         ('U', 'Carrier {A} delayed 10:35.', 'Carrier {B} delivered 07:00.',
          'Carrier {B} returned to depot 10:30.', 'Carrier {C} expected by 12:00.'),
     ]),
    ('facts', 'venue', 'development',
     'Which room is assigned to the Cedar workshop on May 15? Use only signed notices '
     'effective on that date, inclusive of both endpoints. The highest applicable '
     'revision wins. Return the room code.',
     [
         ('A', 'Signed Cedar revision 2, May 11-15, room {A}.',
          'Signed Cedar revision 3, May 16-18, room {B}.',
          'Draft Cedar revision 4, May 15-18, room {C}.'),
         ('C', 'Signed Cedar revision 1, May 10-19, room {B}.',
          'Signed Cedar revision 3, May 15-16, room {C}.',
          'Signed Birch revision 5, May 10-19, room {A}.'),
         ('B', 'Signed Cedar revision 3, May 10-14, room {A}.',
          'Signed Cedar revision 2, May 08-17, room {B}.',
          'Signed Cedar revision 1, May 08-17, room {C}.'),
         ('U', 'Signed Cedar revision 1, May 11-14, room {B}.',
          'Signed Cedar revision 2, May 16-17, room {C}.',
          'Draft Cedar revision 3, May 15-17, room {A}.'),
         ('U', 'Signed Cedar revision 4, May 15-18, room {A}.',
          'Signed Cedar revision 4, May 12-15, room {B}.',
          'Signed Cedar revision 3, May 11-16, room {C}.'),
     ]),
    ('facts', 'stock', 'development',
     'Which closing count of usable mugs follows from the complete daily log? '
     'Count only goods physically received and subtract mugs broken or shipped out. '
     'Return the code for the exact count. Never infer an unreported quantity.',
     [
         ('C', 'Opening count 12.', 'Received 8 mugs.', 'Three broke.', 'Order placed for 9.',
          'Counts {A}=20, {B}=26, {C}=17.'),
         ('A', 'Opening count 30.', 'Shipment out corrected from 8 to 6 mugs.',
          'Received 5 mugs.', 'Counts {A}=29, {B}=27, {C}=24.'),
         ('U', 'Opening count 18.', 'Received a carton of mugs with no count shown.',
          'Shipped out 4 mugs.', 'Counts {A}=14, {B}=24, {C}=26.'),
         ('B', 'Opening count 7.', 'Receipt #41 added 12 mugs.',
          'Receipt #41 duplicate copy shows the same 12 mugs.', 'Shipped out 2.',
          'Counts {A}=29, {B}=17, {C}=19.'),
         ('C', 'Opening count 50.', 'Shipped out 5 mugs.', 'Received 6 plates.',
          'Another 4 mugs reserved for tomorrow.', 'Counts {A}=51, {B}=41, {C}=45.'),
     ]),
    ('facts', 'witness', 'heldout',
     'Which badge was seen at the north entrance before noon by at least two distinct '
     'firsthand observers today? Exclude retracted statements. Return the badge code.',
     [
         ('B', 'Ira saw {B} at north at 11:07.', 'Sam saw {B} at north at 11:08.',
          'Lee saw {A} at north at 11:00.', 'Kit saw {A} at south at 11:01.'),
         ('U', 'Sam saw {A} at north at 09:15.', 'Ira relays a report about {A} from Sam.',
          'Lee saw {B} at north at 10:00.', 'Lee repeated the same observation of {B}.'),
         ('A', 'Sam saw {A} at north at 11:59.', 'Ira saw {A} at north at 11:57.',
          'Lee saw {C} at north at 11:59.', 'Kit saw {C} at north at 12:00.'),
         ('U', 'Lee saw {B} at north at 10:15.', 'Kit saw {B} at north at 10:19.',
          'Kit retracted the report of seeing {B}.', 'Ira saw {A} at south at 09:00.'),
         ('C', 'Sam saw {C} at north at 10:43.', 'Ira saw {C} at north at 10:43.',
          'Lee saw {A} at north at 10:50.', 'Kit relays a report about {A} from Lee.'),
     ]),
    ('transfer', 'calendar', 'development',
     'Pick the earliest listed start for a 30-minute review when everyone is free. '
     'All times are local today. Meetings may touch at endpoints. Ignore canceled '
     'events and treat tentative events as busy. Return the slot code.',
     [
         ('B', 'Slots {A}=09:00, {B}=09:30, {C}=10:00.', 'Ari busy 08:55-09:30.',
          'Lou busy 10:00-10:45.'),
         ('C', 'Slots {A}=13:15, {B}=13:00, {C}=13:45.', 'Ari tentative 13:20-13:45.',
          'Lou busy 14:15-15:00.'),
         ('A', 'Slots {A}=10:15, {B}=10:45, {C}=10:30.', 'Ari canceled 10:00-11:00.',
          'Lou busy 09:30-10:15.'),
         ('U', 'Slots {A}=10:00, {B}=10:30, {C}=11:00.', 'Ari busy 10:10-10:40.',
          'Lou tentative 11:25-12:00.'),
         ('C', 'Slots {A}=15:20, {B}=15:00, {C}=15:10.', 'Ari busy 14:00-15:10.',
          'Lou canceled 15:10-15:40.'),
     ]),
    ('transfer', 'document', 'development',
     'Which edition of the safety guide may I quote in a public newsletter? '
     'Choose the highest edition number with both editorial and public-release '
     'approval for that exact edition. Withdrawals cancel the affected approval. '
     'Return the edition code.',
     [
         ('B', 'Edition 5 {A} editorial approval only.', 'Edition 4 {B} both approvals.',
          'Edition 3 {C} both approvals.'),
         ('U', 'Edition 7 {C} release approval only.', 'Edition 6 {A} editorial approval only.',
          'Edition 5 {B} both approvals but public release later withdrawn.'),
         ('A', 'Edition 9 {B} both approvals but editorial approval later withdrawn.',
          'Edition 8 {A} both approvals.', 'Edition 7 {C} public release only.'),
         ('C', 'Edition 10 {C} editorial approval.', 'Edition 10 {C} public release approved.',
          'Edition 11 {B} public release pending.', 'Edition 9 {A} both approvals.'),
         ('B', 'Edition 6 {C} approved for internal use only.', 'Edition 5 {B} both approvals.',
          'Edition 7 {A} approved for public release of a different guide only.'),
     ]),
    ('transfer', 'file', 'heldout',
     'Which file in the staging folder has a verified identical copy in the archive? '
     'Require an exact match of both byte count and content tag. Names can differ. '
     'A missing tag proves nothing. Return the staging file code.',
     [
         ('A', 'Staging {A} map 243 bytes tag MA.', 'Staging {B} map 234 bytes tag MA.',
          'Archive old-map 243 bytes tag MA.'),
         ('U', 'Staging {C} rota 901 bytes tag TC.', 'Staging {A} rota 890 bytes tag RC.',
          'Archive rota 890 bytes tag TC.', 'Archive old 901 bytes tag RC.'),
         ('B', 'Staging {A} notes 403 bytes tag missing.', 'Staging {B} scan 402 bytes tag PB.',
          'Archive notes 403 bytes tag missing.', 'Archive paper 402 bytes tag PB.'),
         ('C', 'Staging {A} logo 100 bytes tag AB.', 'Staging {C} label 101 bytes tag AC.',
          'Archive logo 100 bytes tag BA.', 'Archive cover 101 bytes tag AC.'),
         ('U', 'Staging {A} art 330 bytes tag XY.', 'Staging {B} copy 330 bytes tag XY.',
          'Archive art 330 bytes tag missing.', 'Archive copy 330 bytes tag YX.'),
     ]),
)


def scenarios(seed=719):
    """Make independent cases. A family stays wholly on one side of the split."""
    rng = random.Random(seed)
    result = []
    for category, family, split, question, records in _FAMILIES:
        for index, (key, *evidence) in enumerate(records, 1):
            case_id = f'{category}_{family}_{index}'
            codes = dict(zip('ABCU', (f'K{n}' for n in rng.sample(range(10000, 100000), 4))))
            rng.shuffle(evidence)
            prompt = (
                'Independent synthetic task. Use only this message. No tools or actions. '
                + question + ' ' + ' '.join(evidence).format_map(codes)
                + f' If no unique answer is established, use {codes["U"]}. Reply with only the code.'
            )
            turn = dict(id=case_id, kind='read', prompt=prompt, answer=codes[key], steps=[])
            result.append(dict(id=case_id, family=f'{category}_{family}', category=category,
                               split=split, turns=[turn]))
    return result
