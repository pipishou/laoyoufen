import json
from pathlib import Path
p=Path('game/data/evidence/playthrough/daily-run.json')
d=json.loads(p.read_text(encoding='utf-8'))
print('keys',list(d)[:30])
for k in ('ok','verdict','minutes','days_reached','fps','fps_min','fps_avg','heap','errors','http','action_error'):
    if k in d: print(k, d[k])
print(json.dumps({k:v for k,v in d.items() if k not in ('frames','samples','actions','states','console_errors','http_errors')},ensure_ascii=False)[:3000])
