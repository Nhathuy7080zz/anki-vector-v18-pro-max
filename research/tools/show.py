import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
flt = [w.lower() for w in sys.argv[2:]]
seen = set()
for q, shops in d.items():
    print(f"\n### {q}")
    for shop, items in shops.items():
        for it in items:
            if 'error' in it: print('  ERR', shop, it['error'][:80]); continue
            if it['url'] in seen: continue
            if flt and not any(w in it['name'].lower() for w in flt): continue
            seen.add(it['url'])
            print(f"  [{shop[:4]}] {it['price_vnd'] or '-':>8} st={it['stock'] if it['stock'] is not None else '?':>4} | {it['name'][:90]} | {it['url']}")
