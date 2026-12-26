"""Which post of the Factory Files list goes out next on @design.sharknits?

python3 -I next.py <file with the saved answer of GET /media>             says STOP, ALL DONE, or prints the next post and its bodies
python3 -I next.py <file with the saved answer of GET /media> check <ID>  compares the live post with the list
It only reads. It never sends anything."""
import datetime, difflib, json, re, subprocess, sys
from zoneinfo import ZoneInfo

RAW = 'https://raw.githubusercontent.com/HUsamaTanveer/sharknits-social/factory-files'


def get(path):
    r = subprocess.run(['curl', '-sSf', '--retry', '3', '-m', '60', f'{RAW}/{path}'], capture_output=True)
    if r.returncode: sys.exit(f'STOP: the file {path} of the list could not be read: {r.stderr.decode()[:200]}')
    return json.loads(r.stdout)


def media(path):
    text = open(path, encoding='utf-8').read(); start = text.index('{')
    found = []
    def walk(x):
        if isinstance(x, dict):
            if 'permalink' in x and 'timestamp' in x: found.append(x)
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(json.JSONDecoder().raw_decode(text[start:])[0])
    if not found: sys.exit('STOP: no posts were found in the saved answer. Read /media again.')
    return sorted(found, key=lambda m: m['timestamp'], reverse=True)


flat = lambda s: re.sub(r'\s+', ' ', (s or '').replace('\u2019', "'")).strip()
same = lambda a, b: flat(a) == flat(b) or (abs(len(flat(a)) - len(flat(b))) < 200 and difflib.SequenceMatcher(None, flat(a), flat(b), autojunk=False).ratio() > .9)

q = get('queue.json'); M = media(sys.argv[1]); posts = q['posts']
if any(m.get('username', q['username']) != q['username'] for m in M): sys.exit('STOP: this is not the account @' + q['username'])

if len(sys.argv) > 3 and sys.argv[2] == 'check':
    p = next(x for x in posts if x['id'] == sys.argv[3]); hit = [m for m in M if same(m.get('caption'), p['caption'])]
    if not hit: sys.exit(f"NOT LIVE: post {p['n']} ({p['id']}) is not on the account.")
    print(f"LIVE: post {p['n']} ({p['id']}) {hit[0]['permalink']} {hit[0]['timestamp']}")
    if len(hit) > 1: print(f'WARNING: it is there {len(hit)} times:', [m['permalink'] for m in hit])
    if hit[0].get('caption', '').strip() != p['caption'].strip():
        print('The caption is different:'); print('\n'.join(difflib.unified_diff(p['caption'].splitlines(), hit[0]['caption'].splitlines(), 'list', 'live', lineterm='')))
    else: print('The caption is the same, letter by letter.')
    sys.exit()

now = datetime.datetime.now(ZoneInfo('America/Chicago')); day = now.date().isoformat(); clock = now.strftime('%Y-%m-%d %H:%M')
for a, b in q['quiet']:
    if a <= clock <= b: sys.exit(f'STOP: another post is planned at this time ({a} to {b}). Nothing to do in this run.')
newest = datetime.datetime.fromisoformat(re.sub(r'\+0000$', '+00:00', M[0]['timestamp'])); gap = (now - newest).total_seconds() / 60
if gap < q['min_gap_minutes']: sys.exit(f"STOP: the newest post is only {gap:.0f} minutes old ({M[0]['permalink']}). Nothing to do in this run.")

live = {i for i, p in enumerate(posts) if any(same(m.get('caption'), p['caption']) for m in M)}
special = {k: d for k, d in q['only_from'].items()}; idx = {p['id']: i for i, p in enumerate(posts)}
pick = next((idx[k] for k, d in special.items() if day >= d and idx[k] not in live), None)
if pick is None:
    top = max([i for i in live if posts[i]['id'] not in special], default=-1)
    pick = next((i for i in range(top + 1, len(posts)) if i not in live and not (posts[i]['id'] in special and day < special[posts[i]['id']])), None)
if pick is None: sys.exit('ALL DONE: every post of the list is live.')

p = posts[pick]; post = get(p['id'] + '/post.json')
for name, size in zip(p['files'], p['bytes']):
    r = subprocess.run(['curl', '-sSI', '--retry', '3', '-m', '60', f"{RAW}/{p['id']}/{name}"], capture_output=True, text=True).stdout.lower()
    n = re.findall(r'content-length: (\d+)', r)
    if ' 200' not in r or not n or int(n[-1]) != size: sys.exit(f"STOP: the file {p['id']}/{name} does not load as it should.")
line = lambda x: json.dumps(x, ensure_ascii=True)
print(f"NEXT: post {p['n']} of {len(posts)}, {p['id']}, {p['kind']}, place {post['place']}. First words: {p['caption'].splitlines()[0]}")
print(f"{len(live)} posts of the list are live. All files load.")
if post['kind'] == 'reel':
    print('\nBODY OF THE REEL (one line, send it exactly like this):'); print(line(post['container']))
else:
    print(f"\nBODIES OF THE {len(post['children'])} PICTURES, in this order (one line each):")
    for c in post['children']: print(line(c))
    print('\nBODY OF THE CAROUSEL (put the picture ids where it says CHILD_IDS, as a list of texts in the same order: ["id1", "id2"]):'); print(line(post['parent']))
