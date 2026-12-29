# -*- coding: utf-8 -*-
import json,collections
def load(p): return json.load(open(p,encoding='utf-8'))
a=load('runs/W0-mb102/fix-after.json'); b=load('runs/W0-mb102/fix-before2.json')
def brief(d,label):
    m=d['measure_390']; c=m['collection']; s=m['shop']
    print('====',label,'errors',m.get('errors'))
    mb=c['modalbody']; print('P1 body right',mb['rect']['right'],'scrollW/clientW',mb['scrollWidth'],mb['clientWidth'])
    r=c['rows'][0]; print('P1 row0 x,w,right,ovR,fw',r['row']['x'],r['row']['w'],r['row']['right'],r['rowOverflowRight'],r['flexWrap']); print('P1 twhat0 x,w,right,beyond,ws,ov,sw/cw',r['twhat']['rect']['x'],r['twhat']['rect']['w'],r['twhat']['right'],r['twhat']['rightBeyondBody'],r['twhat']['whiteSpace'],r['twhat']['overflow'],r['twhat']['sw'],r['twhat']['cw'])
    print('P1 max row right',max(x['row']['right'] for x in c['rows']),'max twhat right',max(x['twhat']['right'] for x in c['rows']),'max beyond',max(x['twhat']['rightBeyondBody'] for x in c['rows']))
    print('P2 summary count',len(c['summaries']),'heights',dict(collections.Counter(round(x['rect']['h'],2) for x in c['summaries'])),'first',{k:c['summaries'][0][k] for k in ('display','minHeight','paddingTop')})
    print('P2 click',json.dumps(c.get('summaryClick'),ensure_ascii=False))
    print('P3 restart',json.dumps({k:s['restart'][k] for k in ('rect','fs','fontFamily','minWidth','minHeight','bg','border','text','inViewport')},ensure_ascii=False))
    print('P3 row',s['row'],'meta',s['meta'],'rightOfMeta',s.get('buttonRightOfMeta'),'gap',s.get('gapPx'),'centerDelta',s.get('sameRowCenterDelta'))
    print('P4 shop', {k:m['lbtns']['shop'][k] for k in ('count','stat','smallCount','minWidthCss')})
    print('P4 staff', {k:m['lbtns']['staff'][k] for k in ('count','stat','smallCount','hire')})
    print('P4 contest', {k:m['lbtns']['contest'][k] for k in ('count','stat','smallCount','tourney')})
brief(b,'BEFORE'); brief(a,'AFTER')
print('==== GUARDS AFTER')
for name,v in a['guards'].items():
    print(name,'identical',v.get('identical'),'errs',v.get('errs'))
    if name.startswith('daily'):
        print('  base skin',v['base'].get('skin'),'matched',len(v['base'].get('matched',[])),'with matched',len(v['with'].get('matched',[])))
    else:
        for which in ('base','with'):
            cur=v[which]; print('  ',which,'error',cur.get('error'), {p:{k:cur[p].get(k) for k in ('pane','skin','vw','vh')} for p in ('collection','shop') if p in cur})
            if 'collection' in cur: print('      col trow2',cur['collection'].get('trow2',{}).get('fw') if cur['collection'].get('trow2') else None,'summary mh',cur['collection'].get('summary',{}).get('mh') if cur['collection'].get('summary') else None)
            if 'shop' in cur: print('      shop restart',cur['shop'].get('restart',{}).get('fs') if cur['shop'].get('restart') else None,'bg',cur['shop'].get('restart',{}).get('bg') if cur['shop'].get('restart') else None,'lbMinW',cur['shop'].get('lbBtnMinWidth'))
