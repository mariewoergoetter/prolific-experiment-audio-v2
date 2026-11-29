import csv
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
EXP = ROOT / 'experiments/01_f'
DATA = ROOT / 'data'
GROUPS = ['Subject', 'VP', 'Object', 'Adjective', 'Adjunct']
VOICES = ['male', 'female']
SELECTION = {
    'Subject': [1,2,3,4,10,12,15,18,19,23,30,38,39,40,44],
    'VP': [1,3,5,9,10,11,13,17,18,19,21,22,25,33,43],
    'Object': [2,6,7,11,13,17,18,19,20,21,22,26,31,32,35],
    'Adjective': [2,3,4,6,10,15,17,18,19,20,22,38,39,40,50],
    'Adjunct': [1,3,4,5,6,7,19,23,25,26,38,39,40,42,43],
}
def read(name, delimiter=';'):
    with (DATA / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=delimiter))

def require(ok, message):
    if not ok:
        raise ValueError(message)

rows = read('selected_audio_items.csv')
lookup = {(r['ID'], r['voice']): r for r in rows}
require(len(rows)==len(lookup)==150, 'Expected 150 unique item/voice rows')
metadata = {r['candidate_id']: r for r in read('selected_75_items.csv', ',')}
critical = []
for base in range(15):
    for complement in range(2):
        list_no = base + 1 + 15*complement
        for gi, group in enumerate(GROUPS):
            for vi, variant in enumerate(['neutral','focus']):
                number = SELECTION[group][(base+vi)%15]
                rid = f'OPENAI_{group.upper()}_{number:02d}'
                voice = VOICES[(gi+vi+base+complement)%2]
                r = lookup[rid,voice]
                m = metadata[rid]
                require(r['group']==group, f'Group mismatch {rid}')
                require(all(r[a]==m[b] for a,b in [('neutral_s','neutral_sentence'),('focus_s','cleft_sentence'),('C1 (focus-supported)','C1'),('C2 (focus-contradicting)','C2')]), f'Text mismatch {rid}')
                critical.append(dict(ItemID=rid, Group=group, Type='critical', List=list_no,
                    Variant=variant, Voice=voice, AudioPath=r[variant+'_audio_path'],
                    NeutralSentence=r['neutral_s'], CleftSentence=r['focus_s'],
                    FocusedSentence=m['focus_sentence'], SpokenSentence=r['neutral_s'],
                    C1=r['C1 (focus-supported)'], C2=r['C2 (focus-contradicting)']))
for n in range(1,31):
    subset=[r for r in critical if r['List']==n]
    require(len(subset)==len({r['ItemID'] for r in subset})==10, f'List {n} item count')
    require(Counter(r['Voice'] for r in subset)=={'male':5,'female':5}, f'List {n} voice balance')
    require(Counter(r['Variant'] for r in subset)=={'neutral':5,'focus':5}, f'List {n} condition balance')
    require(Counter((r['Group'],r['Variant']) for r in subset)=={(g,v):1 for g in GROUPS for v in ['neutral','focus']}, f'List {n} group balance')
counts=Counter((r['ItemID'],r['Voice'],r['Variant']) for r in critical)
require(len(counts)==300 and set(counts.values())=={1}, 'Item-condition balance failed')
fillers=[]
original=read('exp1_fillers_with_audio_paths.csv')
require(len(original)==20 and {r['ItemID'].strip() for r in original}=={f'F{i:02d}' for i in range(1,21)}, 'Unexpected original filler IDs')
for r in original:
    rid=r['ItemID'].strip()
    for voice in VOICES:
        fillers.append(dict(ItemID=rid, Group='Filler', Type='filler', FillerType=r['FillerType'].strip(),
            List=None, Variant='filler', Voice=voice, AudioPath=f'audio/{voice}/{rid}_neutral.wav',
            SpokenSentence=r['Sentence'].strip(), C1=r['C1'].strip(), C2=r['C2'].strip()))
require(all(r['FillerType']==('clear' if int(r['ItemID'][1:])<=10 else 'nuanced') for r in fillers), 'Unexpected filler types')
stims=critical+fillers
paths={r['AudioPath'] for r in stims}|{f'audio/{v}/EX{i:02d}_neutral.wav' for v in VOICES for i in [1,2]}
require(len(paths)==344, 'Expected 344 distinct paths')
missing=[p for p in paths if not (EXP/p).is_file()]
require(not missing, 'Missing audio files: '+str(missing))
(EXP/'js/stimuli.js').write_text('var all_stims = '+json.dumps(stims, ensure_ascii=False, indent=2)+';\n',encoding='utf-8')
print('All counterbalancing and audio path checks passed.')
print('Critical entries: 300; filler entries: 40; lists: 30; audio files: 344')
