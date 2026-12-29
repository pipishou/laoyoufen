# -*- coding: utf-8 -*-
import json
a=json.load(open('runs/W0-mb102/fix-after.json',encoding='utf-8'))
print('restart inViewport:', a['measure_390']['shop']['restart']['inViewport'], 'inBody:', a['measure_390']['shop']['restartInBody'])
g=a['guards']['landscape-844x390']
for w in ('base','with'):
    x=g[w]; print('landscape',w,{k:x.get(k) for k in ('skin','stage','vw','vh','mediaPortrait640')}, 'left',x.get('left'))
d=a['guards']['desktop-1440x900']; print('desktop identical:', d['identical'], 'base==with:', d['base']==d['with'])
dl=a['guards']['daily-390x844']; print('daily:', dl['base'].get('skin'), len(dl['base'].get('matched',[])), dl['with'].get('skin'), len(dl['with'].get('matched',[])), 'identical', dl['identical'])
