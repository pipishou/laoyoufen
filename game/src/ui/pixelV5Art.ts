// @ts-nocheck
/*
  批 MB95′ · 广西像素风 V5 画艺底座。
  来源：docs/设计/统一视觉-2026-12-27/05-广西像素风-V5.html 的已拍板样板。
  这里只保留 720×450 画布、有限色板与纯像素绘制函数；不含 DOM、网络、计时器、存档。
  舞台调用方负责：真实数据、语言，以及把可点击区做成真正的按钮。
  下方绘制代码为一次性机械移植，避免视觉实现与样板走样；具体产品绑定在 pixelV5.ts。
*/
  // 720×450 画布再整数 2× 放大：人物、场景、文字同处一张像素栅格。
  // 旧版是 1440×900 画布上叠 24px 矢量抗锯齿字，所以只有“画”是像素，“字”不是。
  const W=720,H=450,U=1.5;
  const FONT_STACK='"Laoyou Pixel", FusionPixel, "Microsoft YaHei", sans-serif';
  // 广西限定色：壮锦红/金、邕江蓝绿、骑楼青瓦、木与米纸保持温度。
  // 深墨从暖黑改为靛墨；红、金、青、米纸仍是有限 5 组主色，避免杂色。
  const P={
    ink:'#171820', ink2:'#26303c', deep:'#2a343c', brown:'#4a3731',
    wood:'#7a4a36', woodL:'#b17650', woodH:'#dfb078', woodShadow:'#352224',
    red:'#bf3a39', redDark:'#7e2430', redBright:'#e25a49',
    orange:'#e8903c', yellow:'#f5c84d', cream:'#fff0cf', paper:'#f4e4bc', paperShade:'#d4b47c',
    green:'#3f8a68', greenDark:'#245446', greenL:'#76bb96', mint:'#a9d9c7', mintL:'#d7ecd8',
    blue:'#2f7299', blueL:'#73aec3', sky:'#a4d6d8',
    steel:'#aebfbd', steelD:'#6f8888', steelL:'#dfebe0',
    concrete:'#c1b69d', concreteD:'#8c8a7c', white:'#fffaf1', light:'#f8efd7',
    skin:'#e8b37e', skinD:'#b9784d', skinLight:'#f1c896', blush:'#d56d5c', hair:'#271c20', hairL:'#665c5a',
    night:'#12213d', lamp:'#ffc867', aqua:'#a8d1cb', aquaD:'#7aada6',
  };
  const SAMPLE_CARDS=[
    {
      key:'normal', fill:'#fbf0cd', tint:'#cfe3b2', tintD:'#9ebd8e', head:'#3d7d50', accent:'#315f3c',
      category:'日常牌 · 照常营业', title:'照常开门',
      body:'不改配方，按今天的价牌，安安稳稳开一天。',
      boxes:[['今天做','趁手的老一套'],['心里有底','不除、不赌']],
      quote:'“第一天，照常开门最稳。不多赚也不亏，先把今天走顺。”',
      foot:'日常牌 · 照常营业', no:'01 / 03'
    },
    {
      key:'ferment', fill:'#fbf0cd', tint:'#f5dc98', tintD:'#d0ad62', head:'#b07a1e', accent:'#9b6513',
      category:'发酵牌 · 改一锅', title:'酸笋发酵',
      body:'把酸笋发酵从 40 拔到 60，多一分够劲的酸香。',
      boxes:[['这一锅','酸香更厚'],['本钱','还是那几样']],
      quote:'“发酵多一分，味道往上走。料钱也涨一点，看你今天想不想试。”',
      foot:'发酵牌 · 改一锅', no:'02 / 03'
    },
    {
      key:'stock', fill:'#fbf0cd', tint:'#f3c9b6', tintD:'#d19c86', head:'#b54836', accent:'#9a3527',
      category:'备货牌 · 押一手', title:'跟料商多留一筐',
      body:'花五十多元多留一筐料，备着晚上多卖几碗。',
      boxes:[['多备一筐','五十多元'],['卖不完','料钱就白花']],
      quote:'“多留一筐料，灶台忙得过来就多卖几碗；卖不掉，钱就白花。”',
      foot:'备货牌 · 押一手', no:'03 / 03'
    }
  ];
  /** 运行时舞台可换成真实今日牌；缺省仍是样板三张。 */
  let CARD_DATA=SAMPLE_CARDS;
  let SELECT_META={day:1,time:'06:30',served:0,revenue:0};
  let EVENING_VIEW={
    day:1,title:'今日晚报',topDish:'老友粉',topDishCount:43,
    revenue:465,served:43,quote:'“火候到了，客人就闻着香来了。”',
    statusText:'营业结束 · 晚报已出',canPoster:true
  };
  // 牌库幕：V6 样板的三列四行纸页。产品调用 setPixelV5Deck 注入真实十二张牌与可用状态；
  // 这些样例行只在没有注入时兜底，不会被产品路径使用。
  const DECK_SAMPLE_ROWS=[
    {id:'open_regular',name:'照常开门',kind:'steady',available:true,note:'不赌什么，只图稳当'},
    {id:'supplier_basket',name:'跟料商多留一筐',kind:'gamble',available:false,note:'赌灶台用得上'},
    {id:'master_day',name:'请老师傅来看一天',kind:'gamble',available:false,note:'赌出碗快不快'},
    {id:'night_market',name:'夜市摆到十点',kind:'gamble',available:false,note:'赌夜里有人逛'},
    {id:'live_stream',name:'开一场直播',kind:'gamble',available:false,note:'赌线上有人看'},
    {id:'sour_up',name:'酸笋发酵拨到 60',kind:'gamble',available:false,note:'赌多这一口发酵'},
    {id:'two_toppings',name:'加两样浇头',kind:'gamble',available:false,note:'赌多两样好吃'},
    {id:'one_more_yuan',name:'每碗加一元',kind:'gamble',available:false,note:'赌多这一元不赶客'},
    {id:'one_less_yuan',name:'让利街坊一元',kind:'gamble',available:false,note:'赌少一元来多客'},
    {id:'regular_pull',name:'早上先招呼一轮熟客',kind:'gamble',available:false,note:'赌清晨熟客回头'},
    {id:'signature_yajiao',name:'挂上招牌「酸笋鸭脚粉」',kind:'gamble',available:false,note:'赌招牌带客流'},
    {id:'lunch_frenzy',name:'开灶火·押午市',kind:'gamble',available:false,note:'赌这半小时撞高峰'}
  ];
  let DECK_ROWS=DECK_SAMPLE_ROWS;
  let DECK_META={day:1,time:'06:30',served:0,revenue:0};
  const BAD_START='，。；、！？：”’）…';
  let designIssues=[];
  let allP={};

  class Px{
    constructor(canvas){ this.canvas=canvas; this.c=canvas.getContext('2d'); this.c.imageSmoothingEnabled=false; this.reset(); }
    reset(){ const c=this.c; c.setTransform(1,0,0,1,0,0); c.clearRect(0,0,W,H); c.imageSmoothingEnabled=false; }
    R(x,y,w,h,c){
      if(w<=0||h<=0)return;
      const x0=Math.round(x*U), y0=Math.round(y*U), x1=Math.round((x+w)*U), y1=Math.round((y+h)*U);
      this.c.fillStyle=c; this.c.fillRect(x0,y0,Math.max(1,x1-x0),Math.max(1,y1-y0));
    }
    box(x,y,w,h,fill,stroke=null,t=1,corner=0){
      if(stroke){
        if(corner>0){ this.R(x+corner,y,w-2*corner,h,stroke); this.R(x,y+corner,w,h-2*corner,stroke); }
        else this.R(x,y,w,h,stroke);
      }
      if(fill){
        if(stroke){
          if(corner>0){
            this.R(x+corner+t,y+t,w-2*(corner+t),h-2*t,fill);
            this.R(x+t,y+corner+t,w-2*t,h-2*(corner+t),fill);
          } else this.R(x+t,y+t,w-2*t,h-2*t,fill);
        } else this.R(x,y,w,h,fill);
      }
    }
    el(cx,cy,rx,ry,c){
      rx=Math.max(1,Math.round(rx)); ry=Math.max(1,Math.round(ry)); cx=Math.round(cx); cy=Math.round(cy);
      for(let y=-ry;y<=ry;y++){
        const k=Math.sqrt(Math.max(0,1-(y*y)/(ry*ry)));
        const hw=Math.floor(rx*k);
        this.R(cx-hw,cy+y,hw*2+1,1,c);
      }
    }
    pl(x0,y0,x1,y1,c,t=1){
      x0=Math.round(x0); y0=Math.round(y0); x1=Math.round(x1); y1=Math.round(y1);
      const dx=Math.abs(x1-x0), dy=Math.abs(y1-y0), steps=Math.max(dx,dy);
      if(steps===0){ this.R(x0,y0,t,t,c); return; }
      for(let i=0;i<=steps;i++){
        const x=Math.round(x0+(x1-x0)*i/steps), y=Math.round(y0+(y1-y0)*i/steps);
        this.R(x-Math.floor(t/2),y-Math.floor(t/2),t,t,c);
      }
    }
    trap(x0t,x1t,x0b,x1b,y0,y1,c){
      const n=Math.max(1,y1-y0);
      for(let y=y0;y<y1;y++){
        const k=(y-y0)/n;
        const l=x0t+(x0b-x0t)*k, r=x1t+(x1b-x1t)*k;
        this.R(l,y,r-l,1,c);
      }
    }
    dotted(x0,x1,y,c,step=3,on=1){
      for(let x=x0;x<x1;x+=step) this.R(x,y,Math.min(on,x1-x),1,c);
    }
    T(str,x,y,size,color,opt={}){
      const c=this.c; c.save(); c.setTransform(1,0,0,1,0,0);
      const fs=size*0.5;
      c.font=fs+'px '+FONT_STACK;
      c.textAlign=opt.align||'left'; c.textBaseline='top';
      const X=Math.round(x*U), Y=Math.round(y*U);
      if(opt.shadow){ c.fillStyle=opt.shadow.color; c.fillText(str,X+Math.round((opt.shadow.dx||0)*0.5),Y+Math.round((opt.shadow.dy||0)*0.5)); }
      if(opt.outline){ c.lineJoin='miter'; c.lineWidth=opt.outline*0.5; c.strokeStyle=opt.outlineColor||P.ink; c.strokeText(str,X,Y); }
      c.fillStyle=color; c.fillText(str,X,Y);
      c.restore();
    }
    TB(str,bx,by,bw,bh,size,color,opt={}){
      const c=this.c; c.save(); c.setTransform(1,0,0,1,0,0);
      const fs=size*0.5;
      c.font=fs+'px '+FONT_STACK;
      c.textAlign='left'; c.textBaseline='alphabetic';
      const m=c.measureText(str);
      const pad=opt.padX||0, availW=(bw-2*pad)*U;
      if(m.width>availW+0.01) designIssues.push('overflow x: '+str+' '+m.width.toFixed(1)+'>'+availW.toFixed(1));
      const asc=m.actualBoundingBoxAscent||size*0.84, desc=m.actualBoundingBoxDescent||0;
      if(asc+desc>bh*U+0.01) designIssues.push('overflow y: '+str+' '+(asc+desc).toFixed(1)+'>'+(bh*U).toFixed(1));
      const align=opt.align||'center';
      let X;
      if(align==='center') X=Math.round((bx+bw/2)*U-m.width/2);
      else if(align==='right') X=Math.round((bx+bw-pad)*U-m.width);
      else X=Math.round((bx+pad)*U);
      const Y=Math.round((by+bh/2)*U+(asc-desc)/2);
      if(opt.outline){ c.lineJoin='miter'; c.lineWidth=opt.outline*0.5; c.strokeStyle=opt.outlineColor||P.ink; }
      if(opt.shadow){ c.fillStyle=opt.shadow.color; c.fillText(str,X+Math.round((opt.shadow.dx||0)*0.5),Y+Math.round((opt.shadow.dy||0)*0.5)); }
      if(opt.outline) c.strokeText(str,X,Y);
      c.fillStyle=color; c.fillText(str,X,Y);
      c.restore();
    }
    M(str,size){
      const c=this.c; c.save(); c.setTransform(1,0,0,1,0,0);
      c.font=(size*0.5)+'px '+FONT_STACK;
      const w=c.measureText(str).width; c.restore(); return w/U;
    }
    wrap(str,size,maxW){
      const lines=[]; let line='';
      for(const ch of str){
        if(ch==='\n'){ lines.push(line); line=''; continue; }
        const test=line+ch;
        if(line && this.M(test,size)>maxW){ lines.push(line); line=ch; }
        else line=test;
      }
      if(line||lines.length===0) lines.push(line);
      for(let i=1;i<lines.length;i++){
        if(lines[i] && BAD_START.includes(lines[i][0]) && lines[i-1].length>1){
          lines[i]=lines[i-1].slice(-1)+lines[i]; lines[i-1]=lines[i-1].slice(0,-1);
        }
      }
      return lines;
    }
    para(str,x,y,maxW,size,lineH,color,opt={}){
      const lines=this.wrap(str,size,maxW);
      lines.forEach((ln,i)=>this.T(ln,x,y+i*lineH,size,color,opt));
      return lines;
    }
    PB(str,x,y,maxW,size,lineH,color,opt={}){
      const lines=this.wrap(str,size,maxW);
      if(opt.maxLines && lines.length>opt.maxLines) designIssues.push('too many lines: '+str+' '+lines.length+'>'+opt.maxLines);
      lines.forEach((ln,i)=>this.TB(ln,x,y+i*lineH,maxW,lineH,size,color,Object.assign({},opt,{align:'left'})));
      return lines;
    }
  }

  // ---------- shared pixel widgets ----------
  function steam(p,x,y,s=1){
    const c='#fff9e9', sh='#d9ccb3';
    p.R(x-3*s,y+2*s,7*s,2*s,sh);
    p.R(x-5*s,y,6*s,2*s,c);
    p.R(x-7*s,y-3*s,8*s,3*s,c);
    p.R(x+1*s,y-5*s,6*s,3*s,c);
    p.R(x-1*s,y-9*s,5*s,2*s,'#fffdf4');
    p.R(x+2*s,y-11*s,3*s,2*s,'#f3e8d3');
  }
  function steamSmall(p,x,y){
    p.R(x-2,y,4,1,'#fff9e9'); p.R(x-1,y-2,3,1,'#fff9e9'); p.R(x,y-4,2,1,'#f3e8d3');
  }
  function flame(p,x,y,s=1,c1=P.orange,c2=P.yellow){
    p.R(x-2*s,y+2*s,5*s,2*s,c1);
    p.R(x-1*s,y,3*s,2*s,c2);
    p.R(x,y-2*s,1*s,2*s,c2);
  }
  // 广西像素风：壮锦菱形/水波纹只做窄带，铜鼓太阳只做小印章。
  // 几何纹不铺满画面；每处都让位给菜、锅气和人物，不与主体抢对比度。
  function pDiamond(p,cx,cy,r,c){
    for(let dy=-r;dy<=r;dy++){
      const hw=r-Math.abs(dy);
      p.R(cx-hw,cy+dy,hw*2+1,1,c);
    }
  }
  function brocadeBand(p,x,y,w,h,c1,c2,c3){
    p.R(x,y,w,h,c1);
    p.R(x,y,w,1,c3); p.R(x,y+h-1,w,1,c3);
    const cy=y+Math.floor(h/2);
    const r=Math.max(1,Math.floor((h-3)/2));
    for(let cx=x+7;cx<x+w-3;cx+=12){
      pDiamond(p,cx,cy,r,c2);
      p.R(cx,cy,1,1,c3);
      if(h>=5){
        const top=(cx-x-7)%24===0;
        p.R(top?cx-4:cx+3,y+1,2,1,c3);
        p.R(top?cx+3:cx-4,y+h-2,2,1,c3);
      }
    }
  }
  function drawBronzeSun(p,cx,cy,r){
    // 铜鼓鼓面的同心晕圈 + 放射太阳纹，小尺寸退成“钱币/落款”可读轮廓
    p.el(cx,cy+1,r+2,r+2,P.ink);
    p.el(cx,cy,r+1,r+1,'#6d431f');
    p.el(cx,cy,r,r,'#d7a343');
    p.el(cx,cy,Math.max(1,r-2),Math.max(1,r-2),'#8d5a2d');
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6;
      const dx=Math.round(Math.cos(a)*(r-1)), dy=Math.round(Math.sin(a)*(r-1));
      p.R(cx+dx,cy+dy,1,1,i%3===0?'#fff0a6':'#5c351e');
    }
    p.el(cx,cy,Math.max(1,r-4),Math.max(1,r-4),'#f6cd62');
    p.R(cx,cy,1,1,'#fff7c4');
  }
  function drawChiliString(p,x,y){
    p.R(x,y,1,19,'#6f4527'); p.R(x+5,y+1,1,18,'#6f4527');
    for(let i=0;i<4;i++){
      const yy=y+2+i*4;
      p.el(x-2,yy+1,2,3,'#7f2320'); p.el(x-2,yy+1,1,2,'#d84a31'); p.R(x-3,yy-1,1,1,'#5f8b47');
      p.el(x+7,yy+2,2,3,'#7f2320'); p.el(x+7,yy+2,1,2,'#e45d3c'); p.R(x+8,yy,1,1,'#5f8b47');
    }
  }
  function drawGear(p,cx,cy){
    for(let i=0;i<8;i++){
      const a=i*Math.PI/4;
      const x=Math.round(cx+Math.cos(a)*6), y=Math.round(cy+Math.sin(a)*6);
      p.R(x-1,y-1,2,2,'#f6dfae');
    }
    p.el(cx,cy,6,6,'#f6dfae'); p.el(cx,cy,4,4,'#3e261a'); p.el(cx,cy,2,2,'#f6dfae');
  }
  function drawSpeaker(p,cx,cy){
    p.R(cx-7,cy-2,4,5,'#f6dfae'); p.R(cx-4,cy-4,3,9,'#f6dfae'); p.R(cx,cy-2,2,5,'#f6dfae');
    p.R(cx+3,cy-4,1,2,'#f6dfae'); p.R(cx+4,cy-1,1,3,'#f6dfae'); p.R(cx+3,cy+3,1,2,'#f6dfae');
    p.R(cx+6,cy-5,1,2,'#f6dfae'); p.R(cx+7,cy-2,1,5,'#f6dfae'); p.R(cx+6,cy+4,1,2,'#f6dfae');
  }
  function drawTopHud(p,o={}){
    const time=o.time||'第 1 天 · 07:35', status=o.status||'营业中';
    const served=o.served||'43 碗', income=o.income||'¥465';
    p.R(0,0,480,34,'#1b2933'); p.R(0,0,480,2,'#34575b'); p.R(0,32,480,2,P.ink);
    p.R(0,11,480,1,'#29434b'); p.R(0,22,480,1,'#29434b');
    for(let x=18;x<460;x+=77){ p.R(x,8,22,1,'#335158'); p.R(x+9,25,16,1,'#111a22'); }
    brocadeBand(p,0,31,480,3,'#6e2630','#f5c84d','#d79a3e');
    // 字体只用 24/48 两档：两档都落在 12px 像素字模的整数格上，不出现半格糊边。
    // brand plaque
    p.box(8,4,102,26,P.red,P.ink,1,2);
    p.R(12,6,94,2,P.redBright); p.R(12,26,94,2,P.redDark);
    p.R(10,7,2,2,P.yellow); p.R(106,7,2,2,P.yellow); p.R(10,25,2,2,'#d79b3b'); p.R(106,25,2,2,'#d79b3b');
    p.TB('老友粉店',8,4,102,26,48,P.cream,{shadow:{dx:2,dy:2,color:'#6e1e16'}});
    // location & time
    p.TB('共和路',116,4,104,12,24,'#f8e2af',{align:'left'});
    p.TB(time,116,16,104,14,24,P.yellow,{align:'left'});
    // status pill
    p.box(222,7,54,20,o.statusBg||'#315f3c',P.ink,1,2);
    p.R(227,16,3,3,o.statusDot||P.greenL);
    p.TB(status,232,7,42,20,24,P.cream,{align:'left'});
    // two metrics
    p.box(280,3,58,28,'#26333a',P.ink,1,0);
    p.R(281,4,56,1,'#3b5055');
    p.TB('已卖',283,4,50,8,24,'#f3d6a0',{align:'left'});
    p.TB(served,283,12,50,16,48,P.yellow,{align:'left'});
    p.box(342,3,70,28,'#26333a',P.ink,1,0);
    p.R(343,4,68,1,'#3b5055');
    p.TB('今日进账',346,4,62,8,24,'#f3d6a0',{align:'left'});
    p.TB(income,346,12,62,16,48,P.yellow,{align:'left'});
    drawBronzeSun(p,423,16,6.5); drawGear(p,445,17); drawSpeaker(p,467,17);
  }
  function drawBottomHud(p,o={}){
    p.R(0,264,480,36,P.paper); p.R(0,264,480,3,P.ink); p.R(0,267,480,1,'#fff5d2'); p.R(0,296,480,4,'#caa870');
    brocadeBand(p,0,294,480,3,'#6e2630','#f5c84d','#d79a3e');
    const a1=o.a1||'午市正热', a2=o.a2||'还有 3 桌在吃', c1=o.c1||P.green;
    p.R(16,271,4,4,P.ink); p.R(17,272,2,2,c1);
    p.TB(a1,25,267,135,11,24,o.c1Text||P.greenDark,{align:'left',bold:true});
    p.TB(a2,25,279,135,11,24,'#5d4630',{align:'left'});
    if(o.center!==false){
      p.box(190,267,124,30,P.red,P.ink,1,2);
      p.R(194,270,116,2,P.redBright); p.R(194,292,116,2,P.redDark);
      p.R(198,272,2,20,P.cream); p.R(301,272,2,20,'#8f2a20');
      p.TB(o.centerLabel||'收 市',190,267,124,30,48,P.cream,{shadow:{dx:2,dy:2,color:'#6f1d16'}});
    }
    p.box(368,270,96,24,'#f5e4ba',P.ink,1,1);
    p.TB(o.rightLabel||'节奏 标准 ›',368,270,96,24,24,P.ink);
  }
  function drawSignBit(p,x,y,txt,col='#f7e7bd'){
    p.box(x,y,66,18,'#23434b',P.ink,1,1); p.R(x+3,y+2,60,1,'#477b7d'); p.TB(txt,x,y,66,18,24,col);
  }

  // ---------- street + shop shell ----------
  function drawStreetLegacy(p){
    // 天光：从米粉白过渡到邕江青；广西的山水只露在店外两侧，不抢店内焦点。
    p.R(0,34,480,230,'#acd1ca');
    p.R(0,34,480,13,'#d4e8dc');
    p.R(0,47,480,16,'#c5e0d5');
    p.R(0,63,480,22,'#b7d9cf');
    p.R(0,85,480,34,'#a8cfc5');
    // 远处喀斯特峰林：用阶梯圆峰 + 层叠雾带，少用渐变，保证像素边缘干净。
    p.el(430,160,34,58,'#86b5a7');
    p.el(462,155,28,65,'#719f95');
    p.el(480,164,25,48,'#7fae9f');
    p.el(416,170,22,40,'#97c1b1');
    p.el(447,167,16,38,'#90bdad');
    p.R(402,180,78,26,'#9bc4b4');
    p.el(464,151,10,28,'#a9d0be');
    p.el(430,169,12,26,'#a9d0be');
    // 峰脚河面/雾线
    p.R(0,190,480,5,'#88b5ad');
    for(let x=0;x<480;x+=24) p.R(x+5,192,10,1,'#b4d5c8');
    // 石板路（骑楼廊下是窄街，近店处微暖）
    p.R(0,205,480,55,'#bfa57d');
    p.R(0,205,480,2,'#8e775b');
    for(let y=216;y<260;y+=12) p.R(0,y,480,1,'#a98f6d');
    for(let x=14;x<480;x+=36){ p.R(x,214,1,46,'#aa906e'); p.R(x+18,228,1,34,'#b49a74'); }
    for(let x=24;x<470;x+=72) p.R(x,239,10,1,'#d0bb92');
    // 左侧：南宁骑楼铺面。拱廊、青瓦、木百叶、檐下壮锦带，一眼是“廊下烟火”。
    p.R(0,76,80,130,'#d3a269'); p.R(0,76,80,2,P.ink);
    p.R(0,90,80,1,'#b47f50'); p.R(0,139,80,1,'#b47f50'); p.R(73,92,1,47,'#b47f50');
    p.box(2,64,74,13,'#bd8b58',P.ink,1,0);
    p.el(39,72,21,8,'#bd8b58'); p.el(39,73,18,5,'#d3a269');
    p.R(0,76,80,9,'#1f4c54'); p.R(0,78,80,2,'#3f7775'); p.R(0,83,80,1,'#163740'); p.R(0,84,80,1,P.ink);
    for(let x=5;x<80;x+=8) p.R(x,79,1,5,'#163740');
    brocadeBand(p,2,87,76,5,'#6e2630','#f5c84d','#d79a3e');
    // 二层木百叶窗
    p.box(20,99,36,39,'#19353f',P.ink,1,0);
    p.box(23,102,30,33,'#78a6a2',P.ink,1,0);
    p.R(25,104,26,2,'#b7d7ce'); p.R(25,110,9,1,'#5c8f8d'); p.R(37,117,1,16,'#345a60'); p.R(24,125,28,1,'#345a60');
    p.box(17,98,7,42,'#2a6465',P.ink,1,0); p.box(52,98,7,42,'#2a6465',P.ink,1,0);
    for(let y=102;y<137;y+=5){ p.R(19,y,4,1,'#5c9c97'); p.R(54,y,4,1,'#5c9c97'); }
    // 廊下拱门：先画墨线拱，再退一阶填廊内暗部，保留拱券边线
    p.el(39,164,29,16,P.ink); p.R(8,164,58,46,P.ink);
    p.el(39,164,26,13,'#26353b'); p.R(11,164,54,44,'#26353b');
    p.el(39,163,23,10,'#3b3531'); p.R(15,163,47,42,'#3b3531');
    p.el(39,160,17,8,'#5a4939');
    // 廊内凉茶摊的暖光、柜台、铜壶
    p.box(22,181,35,4,'#94623e',P.ink,1,0); p.R(24,182,31,1,'#d49b63');
    p.box(24,186,30,19,'#513a2c',P.ink,1,0);
    p.el(31,180,5,5,P.ink); p.el(31,180,4,4,'#c68e45'); p.R(29,174,4,2,P.ink); p.R(33,176,2,1,P.ink);
    p.el(49,178,4,5,P.ink); p.el(49,178,3,4,'#c66a3e'); p.R(47,173,4,2,P.ink);
    p.box(22,153,34,17,'#f1d9a4',P.ink,1,0); p.R(24,155,30,1,'#fff2cc');
    p.TB('凉茶',22,153,34,17,24,P.ink,{bold:true});
    p.R(9,156,2,2,'#f5c84d'); p.el(62,159,4,5,P.ink); p.el(62,159,3,4,P.red); p.R(61,164,5,1,'#f5c84d');
    // 廊柱：露出一条壮锦绑带，不刷满
    p.box(0,148,10,61,'#c5915d',P.ink,1,0); p.R(2,150,2,56,'#e2b67c'); p.R(5,150,1,55,'#986745');
    p.box(68,148,12,61,'#c5915d',P.ink,1,0); p.R(70,150,2,56,'#e2b67c'); p.R(74,150,1,55,'#986745');
    brocadeBand(p,1,196,8,5,'#6e2630','#f5c84d','#d79a3e');
    brocadeBand(p,69,196,10,5,'#6e2630','#f5c84d','#d79a3e');
    p.R(0,204,80,4,'#8d765c'); p.R(0,207,80,1,'#d9c398');
    // 店外门牌
    p.R(29,140,2,6,P.ink); p.box(19,144,40,11,'#f1d9a4',P.ink,1,0);
    p.TB('共和路',19,144,40,11,24,P.ink,{bold:true});
    // 右侧：榕树 + 峰林 + 布幌，留出远景呼吸口
    p.el(460,213,27,5,'#796954');
    p.box(455,185,8,29,'#694a32',P.ink,1,0); p.R(457,187,2,26,'#a9714e');
    // 榕树气根（只画少量，避免变成藤蔓球）
    p.R(451,100,1,23,'#6e603e'); p.R(449,104,1,11,'#8b7951'); p.R(471,110,1,18,'#5d5337'); p.R(482,126,1,12,'#6e603e');
    p.el(459,75,29,27,P.ink); p.el(459,74,27,25,'#2f6b58');
    p.el(449,62,17,14,'#3f8066'); p.el(465,64,16,15,'#4e9374'); p.el(475,81,12,12,'#2a5c50');
    p.el(443,73,9,8,'#64a584'); p.el(458,58,9,7,'#79b693'); p.el(482,69,7,7,'#3d7b63');
    p.R(438,79,3,2,'#8cc79f'); p.R(452,54,3,2,'#9bd5a8'); p.R(469,67,2,2,'#72b291'); p.R(478,90,1,6,'#28574c');
    p.R(446,109,2,2,'#5e9c7a'); p.R(470,116,2,2,'#6aa47f'); p.R(431,90,2,1,'#7fbe97');
    // 老友布幌：只两个字，中文清楚；不新增菜单含义
    p.R(380,61,2,16,P.ink); p.R(375,76,12,2,P.ink);
    p.box(368,78,25,51,'#862936',P.ink,1,0); p.R(370,80,21,2,'#c34c48'); p.R(370,125,21,2,'#541723');
    p.TB('老',368,84,25,19,24,P.cream,{bold:true});
    p.TB('友',368,103,25,19,24,P.cream,{bold:true});
    brocadeBand(p,370,123,21,5,'#6e2630','#f5c84d','#d79a3e');
    // 石板缝的小草与落花
    p.R(64,214,2,3,'#5f8a5f'); p.R(66,212,1,3,'#7eb076'); p.R(384,221,2,2,'#6a9c70');
    p.R(406,242,2,1,'#d4654d'); p.R(452,230,2,1,'#e7b452'); p.R(33,224,2,1,'#f0d78e');
  }
  function plasterDither(p,x,y,w,h,c1,c2,step=4,seed=1){
    const cols=[c1,c2];
    for(let yy=0;yy<h;yy+=step){
      for(let xx=((yy/step)%2)*Math.floor(step/2);xx<w;xx+=step){
        const n=(xx*7+yy*13+seed*5)%9;
        if(n===0||n===4) p.R(x+xx,y+yy,2,1,cols[n===0?0:1]);
        else if(n===7){ p.R(x+xx,y+yy,1,2,cols[1]); }
      }
    }
  }
  function tileRoof(p,x,y,w,h,base,light,dark){
    p.box(x,y,w,h,base,P.ink,1,0);
    for(let xx=x+2;xx<x+w-2;xx+=6){
      p.R(xx,y+1,1,h-3,dark); p.R(xx+1,y+1,4,2,light); p.R(xx+2,y+3,3,1,base);
      p.el(xx+3,y+h-2,2.5,2,base);
    }
    p.R(x,y+h-2,w,2,P.ink);
  }
  function drawStreet(p){
    // 白天也能读懂的街：上方只留一条薄天光，整排骑楼从左边铺到右边。
    p.R(0,34,480,220,'#bfe1d6');
    p.R(0,34,480,7,'#d8eee4'); p.R(0,41,480,10,'#c5e3d8'); p.R(0,51,480,12,'#b6dacf');
    // 远山只在屋脊间露一点，不拿整块峰林当背景贴纸。
    p.el(26,55,17,16,'#8ab5a8'); p.el(44,58,12,13,'#96beb1');
    p.el(102,56,18,14,'#91b9ac'); p.el(386,55,15,16,'#8ab1a5'); p.el(407,57,18,13,'#93b9ac');
    p.R(38,36,34,2,'#f2f9ef'); p.R(51,38,25,1,'#d9eee3'); p.R(392,37,29,2,'#f2f9ef'); p.R(405,39,18,1,'#d9eee3');
    // 石板人行道：近处大块，靠街沿小碎边，砖缝里长一点苔。
    p.R(0,214,480,50,'#c7ad82'); p.R(0,214,480,2,'#8b7359'); p.R(0,216,480,1,'#e3ce9f');
    for(let yy=228;yy<264;yy+=12) p.R(0,yy,480,1,'#a88d6a');
    for(let xx=12;xx<480;xx+=36){ p.R(xx,218,1,10,'#a88d6a'); p.R(xx+18,228,1,12,'#b19773'); p.R(xx+7,240,1,12,'#a88d6a'); p.R(xx+27,240,1,12,'#a88d6a'); }
    for(let xx=22;xx<470;xx+=76) p.R(xx,241,10,1,'#d8c298');
    const moss=[[5,233],[33,251],[70,244],[54,223],[419,239],[458,247],[470,227],[444,256],[92,255],[188,255]];
    moss.forEach(([xx,yy])=>{ p.R(xx,yy,3,1,'#7c9b6d'); p.R(xx+2,yy+1,2,1,'#a5b078'); });
    // ============================ 左邻：共和路的凉茶铺 ============================
    // 两层青砖抹灰外墙，屋檐压到与中间老友粉店齐平；它是一条街上的左邻，不是一块窗景。
    p.R(0,47,82,194,'#a67650'); p.R(2,55,78,180,'#d3a26b'); p.R(4,57,74,74,'#d9ad78'); p.R(4,131,74,44,'#c69560');
    tileRoof(p,0,42,82,7,'#234e57','#4a817d','#163944');
    p.R(0,49,82,2,P.ink); brocadeBand(p,0,51,82,4,'#6e2630','#f5c84d','#d79a3e'); p.R(0,55,82,1,P.ink);
    p.R(0,56,5,128,'#b17d54'); p.R(78,56,4,128,'#9e6e4b'); p.R(4,56,1,128,'#efd09d');
    for(let i=0;i<7;i++){ p.R(78,63+i*18,4,4,'#e6c28e'); p.R(0,63+i*18,5,4,'#e6c28e'); }
    // 二楼百叶窗：青绿木窗 + 米色窗套 + 花盆阳台
    p.box(20,64,46,60,'#b88354',P.ink,1,1); p.box(23,67,40,54,'#f1d7a3',P.ink,1,0);
    p.box(26,70,34,48,'#173a43',P.ink,1,0); p.box(28,72,30,44,'#64968f',P.ink,1,0);
    p.R(29,74,28,2,'#b4d4c6'); p.R(43,73,1,42,'#173a43');
    for(let yy=79;yy<114;yy+=4){ p.R(29,yy,13,1,'#3f6f72'); p.R(44,yy,13,1,'#3f6f72'); p.R(30,yy+1,11,1,'#86b4a8'); p.R(46,yy+1,10,1,'#5d8e88'); }
    p.R(31,74,3,32,'#a5cdc0'); p.R(47,74,2,24,'#90bcb0');
    p.box(16,70,7,44,'#2f666b',P.ink,1,0); p.R(18,72,2,40,'#71a49d'); p.R(21,75,1,34,'#173a43'); p.R(18,80,3,1,'#224b53'); p.R(18,88,3,1,'#224b53'); p.R(18,96,3,1,'#224b53'); p.R(18,104,3,1,'#224b53');
    p.box(64,70,7,44,'#2f666b',P.ink,1,0); p.R(66,72,2,40,'#71a49d'); p.R(64,80,3,1,'#224b53'); p.R(64,88,3,1,'#224b53'); p.R(64,96,3,1,'#224b53'); p.R(64,104,3,1,'#224b53');
    p.R(16,122,56,3,'#f0d29c'); p.R(15,125,58,2,P.ink);
    // 阳台铁栏 + 三角梅
    for(let xx=14;xx<=69;xx+=5){ p.R(xx,111,1,12,P.ink); p.R(xx+1,112,1,10,'#6c5d44'); }
    p.R(13,113,58,1,P.ink); p.R(13,118,58,1,'#5c4c39'); p.R(12,122,60,2,'#6f5139');
    p.box(19,115,21,7,'#8d5938',P.ink,1,0); p.R(21,116,17,1,'#c48856');
    const bL=[[19,112],[23,110],[27,111],[31,109],[35,111],[38,113],[22,109],[29,108],[33,107],[40,110],[25,113],[37,115],[17,115]];
    bL.forEach(([xx,yy],i)=>{ p.R(xx,yy,3,3,i%3===0?'#c43c3b':i%3===1?'#e76458':'#9d323c'); p.R(xx+1,yy,p.R?1:1,1,'#f39b78'); });
    p.R(19,117,2,7,'#3f7e5d'); p.R(25,118,1,5,'#548f6f'); p.R(34,119,2,6,'#3f7e5d'); p.R(38,117,1,6,'#4a8866');
    // 楼层腰线：一条壮锦带把上楼下楼分开
    p.R(0,135,82,3,'#f0d29c'); p.R(0,138,82,1,P.ink); p.R(0,139,82,9,'#b07e57'); brocadeBand(p,0,142,82,4,'#6e2630','#f5c84d','#d79a3e');
    // 一楼骑楼拱廊：深色廊内、暖灯、凉茶摊
    p.box(3,152,57,88,'#b07e57',P.ink,1,0);
    p.el(31,157,27,15,P.ink); p.R(4,157,54,82,P.ink);
    p.el(31,159,24,12,'#223136'); p.R(7,159,47,78,'#223136');
    p.R(9,160,43,5,'#1b292e'); p.R(11,169,39,2,'#314348'); p.R(10,176,42,42,'#2d3a39');
    // 廊内灯
    p.el(33,164,6,3,'#a97742'); p.R(31,163,5,3,'#ffd784'); p.R(32,162,3,2,'#fff4c2'); p.R(31,160,5,1,P.ink); p.R(33,161,1,2,P.ink);
    // 货架上的凉茶壶与瓷碗
    for(let i=0;i<4;i++){ const xx=12+i*9; p.box(xx,173,6,8,i%2?'#d3a85e':'#8aa89b',P.ink,1,0); p.R(xx+1,172,4,2,P.red); p.R(xx+2,175,1,4,'#fff0c0'); }
    // 招牌凉茶：白底红字，不用别的作品名
    p.R(15,165,2,5,P.ink); p.R(44,165,2,5,P.ink); p.box(15,168,32,12,'#f2deb0',P.ink,1,0); p.R(17,170,28,1,'#fff8df');
    p.TB('凉茶',15,168,32,12,24,'#7a2b27');
    // 柜台、铜壶、两只凉茶碗
    p.box(10,189,41,4,'#9b623c',P.ink,1,0); p.R(12,190,37,1,'#d69b62');
    p.box(12,193,37,25,'#4b3428',P.ink,1,0); p.R(14,196,2,19,'#2e201b'); p.R(44,196,2,19,'#2e201b');
    p.el(20,187,5,4,P.ink); p.R(16,185,8,4,'#bd8643'); p.R(18,184,4,1,'#e5b85e'); p.R(14,189,5,1,P.ink); p.R(24,189,5,2,P.ink);
    p.el(38,187,4,3,P.ink); p.R(35,186,6,3,'#d29846'); p.R(37,185,3,1,'#f0c36d'); p.R(40,188,4,1,'#a36e33');
    p.el(51,188,5,3,'#d9cfb0'); p.el(51,186,4,2,'#5b8d63'); p.R(50,185,2,1,'#f0e5bd');
    p.el(58,187,5,3,'#dbd5bd'); p.el(58,186,4,2,'#b97542'); p.R(57,185,2,1,'#f4e9c7');
    // 廊柱 + 柱脚 + 壮锦绑带
    p.box(0,149,6,93,'#d3a16b',P.ink,1,0); p.R(2,151,2,87,'#ecc58a'); p.R(5,151,1,87,'#986845'); brocadeBand(p,0,198,6,6,'#6e2630','#f5c84d','#d79a3e');
    p.box(57,149,12,93,'#bf8c5b',P.ink,1,0); p.R(59,151,2,87,'#e4b980'); p.R(66,151,1,87,'#986845'); brocadeBand(p,57,198,12,6,'#6e2630','#f5c84d','#d79a3e');
    p.R(0,236,69,6,'#8c755c'); p.R(0,238,69,2,'#c8b18c');
    // 店外路牌还是那块“共和路”，挂在骑楼拱门上沿
    p.R(34,138,2,5,P.ink); p.box(17,143,36,11,'#f2deb0',P.ink,1,0);
    p.TB('共和路',17,143,36,11,24,P.ink);
    // 外墙风化：掉灰、砖缝、雨痕、墙根苔点
    plasterDither(p,5,57,72,48,'#c69460','#ebc58f',4,1);
    plasterDither(p,5,104,15,31,'#b17c52','#e6bc82',3,2);
    for(let yy=60;yy<128;yy+=9) p.R(71,yy,2,5,'#a87752');
    for(let xx=65;xx<77;xx+=5){ p.R(xx,105,4,1,'#a7774f'); p.R(xx+2,106,4,1,'#b48356'); }
    p.R(72,112,3,12,'#8fa27e'); p.R(74,122,2,8,'#6f8b66'); p.R(7,132,8,1,'#a8784f'); p.R(35,134,14,1,'#b98a5e');
    // ============================ 右邻：酸嘢糖水铺 ============================
    // 抹灰用淡淡的青瓷绿，与左邻柴米黄、中间木色一起压在同一排骑楼下。
    p.R(352,47,128,194,'#7f9279'); p.R(354,55,124,180,'#b4c2a0'); p.R(358,58,116,66,'#bcc9a7'); p.R(358,124,116,46,'#aab991');
    tileRoof(p,352,42,128,7,'#244851','#4b7c79','#183a43');
    p.R(352,49,128,2,P.ink); brocadeBand(p,352,51,128,4,'#6e2630','#f5c84d','#d79a3e'); p.R(352,55,128,1,P.ink);
    p.R(354,56,5,128,'#91a686'); p.R(477,56,3,128,'#738c76');
    for(let i=0;i<7;i++){ p.R(354,63+i*18,5,4,'#dfd3a2'); p.R(475,63+i*18,4,4,'#dfd3a2'); }
    // 二楼窗一：宽百叶窗，米色窗套，绛红木窗板
    p.box(366,66,43,62,'#8da383',P.ink,1,1); p.box(369,69,37,56,'#f0d9a7',P.ink,1,0); p.box(372,72,31,50,'#1e3940',P.ink,1,0);
    p.box(374,74,27,46,'#6fa19b',P.ink,1,0); p.R(387,74,1,46,'#1e3940'); p.R(375,76,26,2,'#b9d7ca');
    for(let yy=81;yy<117;yy+=4){ p.R(375,yy,11,1,'#3d6b70'); p.R(389,yy,11,1,'#3d6b70'); p.R(376,yy+1,9,1,'#8ab8ad'); p.R(391,yy+1,9,1,'#679a93'); }
    p.box(362,72,7,48,'#7c3535',P.ink,1,0); p.R(364,74,2,44,'#b3544c'); p.R(366,78,1,37,'#4f2726');
    p.box(406,72,6,48,'#7c3535',P.ink,1,0); p.R(407,74,2,44,'#b3544c'); p.R(408,78,1,37,'#4f2726');
    // 二楼窗二：窄双扇窗，窗下半墙嵌一枚壮锦菱纹花格
    p.box(429,68,38,60,'#8da383',P.ink,1,1); p.box(432,71,32,54,'#f0d9a7',P.ink,1,0); p.box(435,74,26,48,'#1e3940',P.ink,1,0);
    p.box(437,76,22,44,'#5e918e',P.ink,1,0); p.R(448,76,1,44,'#1e3940'); p.R(438,78,20,2,'#a9cec2');
    for(let yy=83;yy<118;yy+=5){ p.R(438,yy,10,1,'#345f66'); p.R(449,yy,9,1,'#345f66'); p.R(439,yy+1,8,1,'#7eada3'); p.R(451,yy+1,7,1,'#669891'); }
    pDiamond(p,419,91,9,'#6f8c79'); pDiamond(p,419,91,6,'#d8cf9f'); pDiamond(p,419,91,3,'#9d4638'); pDiamond(p,419,91,1,'#f5c84d');
    // 二楼阳台：连续黑铁花格 + 两盆垂下来的三角梅
    p.R(364,111,107,1,P.ink); p.R(361,124,112,3,'#6e6048'); p.R(360,127,114,1,P.ink);
    for(let xx=365;xx<=469;xx+=6){ p.R(xx,112,1,12,P.ink); p.R(xx+1,113,1,10,'#5e523f'); if((xx-365)%18===0){ pDiamond(p,xx+3,118,3,'#cba653'); } }
    p.R(363,116,109,1,'#5b4d39');
    const pots=[[371,122,19],[448,122,17]];
    pots.forEach(([px,py,pw],k)=>{
      p.box(px,py,pw,7,'#8d5938',P.ink,1,0); p.R(px+2,py+1,pw-4,1,'#c58d58');
      for(let i=0;i<6;i++){ const bx=px+2+i*3, by=py-3+(i%2)*2; p.R(bx,by,3,3,['#cc463f','#e86b5d','#9f3340'][i%3]); p.R(bx+1,by,1,1,'#f4a27c'); }
      p.R(px+3,py+2,1,8,'#3e7a59'); p.R(px+pw-5,py+3,1,10,'#437f5e'); p.R(px+pw-3,py+8,2,1,'#5b9771');
    });
    // 楼层腰线 + 竖向招牌“酸嘢”
    p.R(352,135,128,3,'#f0d9a7'); p.R(352,138,128,1,P.ink); p.R(352,139,128,9,'#82977f'); brocadeBand(p,352,142,128,4,'#6e2630','#f5c84d','#d79a3e');
    p.R(360,67,2,13,P.ink); p.R(357,77,8,2,P.ink); p.box(355,78,15,44,'#8b2d39',P.ink,1,0); p.R(357,80,11,2,'#c6504b'); p.R(357,119,11,1,'#591d27');
    p.TB('酸',355,76,15,20,24,P.cream); p.TB('嘢',355,96,15,20,24,P.cream);
    // 一楼拱廊：右边可见的糖水摊，酸嘢玻璃罐用黄、橙、梅红三种小点。
    p.box(419,152,61,88,'#86a087',P.ink,1,0);
    p.el(451,157,29,15,P.ink); p.R(422,157,58,82,P.ink);
    p.el(451,159,26,12,'#203137'); p.R(425,159,52,78,'#203137');
    p.R(427,161,48,5,'#17262c'); p.R(430,170,42,41,'#24373b');
    // 吊灯
    p.R(445,160,1,3,P.ink); p.el(446,164,4,2,'#ffd77f'); p.R(444,163,4,3,'#ffe5a4');
    // 后架玻璃罐
    for(let i=0;i<5;i++){ const xx=431+i*8; p.box(xx,170,6,10,'#d8c58e',P.ink,1,0); p.R(xx+1,172,4,6,i%3===0?'#d69a37':i%3===1?'#c95240':'#83a955'); p.R(xx+1,169,4,2,'#9c4437'); p.R(xx+2,173,1,4,'#ffe7a4'); }
    // 酸嘢白牌
    p.R(433,169,2,4,P.ink); p.box(431,172,37,12,'#f2deb0',P.ink,1,0); p.R(433,174,33,1,'#fff8df'); p.TB('酸嘢',431,172,37,12,24,'#7a2b27');
    // 摊位台面与一排玻璃罐
    p.box(427,189,48,4,'#9a613b',P.ink,1,0); p.R(429,190,44,1,'#d89c63'); p.box(429,193,44,24,'#4a3127',P.ink,1,0);
    const jars=[[430,179,8],[440,181,7],[450,179,7],[459,181,8]];
    jars.forEach(([jx,jy,jw],i)=>{ p.box(jx,jy,jw,11,'#ead79d',P.ink,1,0); p.box(jx+1,jy+2,jw-2,7,['#e1a838','#cf6846','#93a84e','#d9943a'][i],null,0,0); p.R(jx+1,jy+2,jw-2,1,'#fff1bd'); p.box(jx+1,jy-1,jw-2,3,'#9d4337',P.ink,1,0); p.R(jx+2,jy+4,1,4,'#fff3c5'); });
    p.el(471,185,4,3,'#d5cfb8'); p.el(471,184,3,2,'#79a35f');
    // 廊柱、柱脚
    p.box(414,149,8,93,'#b2c09b',P.ink,1,0); p.R(416,151,2,87,'#d4d5ab'); p.R(421,151,1,87,'#82977f'); brocadeBand(p,414,198,8,6,'#6e2630','#f5c84d','#d79a3e');
    p.box(474,149,6,93,'#a2b48f',P.ink,1,0); p.R(476,151,2,87,'#c9d1a4'); brocadeBand(p,474,198,6,6,'#6e2630','#f5c84d','#d79a3e');
    p.R(408,236,72,6,'#7c836c'); p.R(408,238,72,2,'#b3b99a');
    // 墙面雨痕、苔、补灰痕迹
    plasterDither(p,358,57,116,45,'#a3b28f','#d2d0a3',4,3);
    plasterDither(p,359,104,10,31,'#91a685','#c6ca9f',3,4);
    for(let yy=60;yy<130;yy+=13) p.R(471,yy,2,7,'#8fa98f');
    for(let xx=456;xx<471;xx+=6){ p.R(xx,130,4,1,'#8fa78c'); p.R(xx+2,131,4,1,'#9caf94'); }
    p.R(463,114,3,10,'#6f8e6f'); p.R(464,123,2,7,'#5f7b62'); p.R(360,132,10,1,'#d7d0a4');
    // 街树只从最右边缘探进来一半：树干在格栅里，枝叶压住骑楼一角，不遮酸嘢摊。
    p.R(470,213,12,3,'#6e5a43'); p.box(474,210,9,29,'#60462f',P.ink,1,0); p.R(476,212,2,24,'#a5774d'); p.R(480,211,1,24,'#3b2a20');
    p.el(482,181,20,21,P.ink); p.el(482,180,18,19,'#2f6b58'); p.el(470,168,11,12,'#3f8066'); p.el(491,173,9,14,'#376f5b'); p.el(475,196,11,9,'#2d5f51');
    p.el(470,164,6,5,'#64a584'); p.el(484,157,6,4,'#79b693'); p.el(493,167,4,5,'#4f9073'); p.el(467,181,4,4,'#43816a');
    p.R(469,160,3,2,'#9bd5a8'); p.R(487,160,3,2,'#86c499'); p.R(474,191,3,2,'#5b997f');
    // 气根只垂几缕，沿树干往下，不横跨摊位
    p.R(466,185,1,20,'#7c6c48'); p.R(471,193,1,14,'#897a55'); p.R(490,186,1,24,'#746641');
    p.R(464,203,2,6,'#8b7e58'); p.R(492,207,1,9,'#7a6d4b');
    // 树下电动车一角：只看后视镜、车把、车轮与黄灯，像街坊真停在门口。
  }
  function drawShopStructure(p){
    // back wall
    p.box(82,44,270,38,'#f2dfb4',P.ink,1,0);
    for(let y=54;y<68;y+=6) p.R(84,y,266,1,'#e0c696');
    for(let x=94;x<352;x+=14) p.R(x,45,1,22,'#e4cc9f');
    p.R(83,68,268,13,'#a96148');
    for(let x=92;x<352;x+=16) p.R(x,68,1,13,'#844635');
    p.R(83,74,268,1,'#844635'); p.R(83,81,268,2,'#4d2a1c');
    plasterDither(p,84,46,266,30,'#e7d09b','#f7e8bd',4,11);
    // 青瓦檐口 + 壮锦檐带：形状仍压低，只做一条从街面认得出来的“广西线”
    p.R(74,35,288,6,P.ink); p.R(76,36,284,4,'#1d4b55'); p.R(78,37,280,2,'#3b7679');
    for(let x=84;x<354;x+=12) p.R(x,38,2,2,'#13343e');
    brocadeBand(p,80,42,280,4,'#6e2630','#f5c84d','#d79a3e');
    p.R(82,46,276,1,P.ink);
    p.box(78,42,8,45,P.wood,P.ink,1,0); p.R(80,44,2,41,P.woodH);
    p.box(348,42,8,45,P.wood,P.ink,1,0); p.R(350,44,2,41,P.woodH);
    // kitchen floor
    p.trap(86,350,68,370,82,142,'#bad5cb');
    for(let y=90;y<142;y+=8){
      const t=(y-82)/60, l=86+(68-86)*t, r=350+(370-350)*t;
      p.R(l,y,r-l,1,'#8eaea5');
    }
    for(let i=1;i<16;i++){
      for(let y=82;y<142;y++){
        const t=(y-82)/60, l=86+(68-86)*t, r=350+(370-350)*t;
        const x=l+(r-l)*(i/16); p.R(x,y,1,1,'#8eaea5');
      }
    }
    // dining plank floor
    for(let y=142;y<258;y+=11){
      const k=Math.floor((y-142)/11);
      const t0=(y-142)/116, l0=68+(44-68)*t0, r0=370+(436-370)*t0;
      p.R(l0,y,r0-l0,11,(k%2===0?'#e6c18b':'#ddb67c'));
      p.R(l0,y+10,r0-l0,1,'#b98b55');
      for(let j=0;j<8;j++){
        const fx=(j+0.45+((k%2)?0.45:0))/8;
        for(let yy=y; yy<Math.min(y+10,258); yy++){
          const t=(yy-142)/116, l=68+(44-68)*t, r=370+(436-370)*t;
          p.R(Math.round(l+(r-l)*fx),yy,1,1,'#b98b55');
        }
      }
    }
    // 木地板纹理：每块板有几道短木纹与钉眼，避免大片纯色“像网页色块”。
    for(let yy=146;yy<253;yy+=6){
      const tt=(yy-142)/116, ll=68+(44-68)*tt+6, rr=370+(436-370)*tt-6;
      for(let gi=0;gi<8;gi++){
        const hsh=(yy*17+gi*31)%97;
        const gx=ll+((hsh%89)/100)*(rr-ll), gw=2+(hsh%4);
        p.R(gx,yy+((gi%2)?2:0),gw,1,(hsh%3===0)?'#efce99':'#cb9e64');
        if(hsh%5===0) p.R(gx+gw+2,yy,1,1,'#9c754b');
      }
    }
    // floor edges
    p.pl(86,82,68,142,3,P.ink); p.pl(68,142,44,258,3,P.ink);
    p.pl(350,82,370,142,3,P.ink); p.pl(370,142,436,258,3,P.ink);
    p.pl(87,83,69,142,1,P.woodL); p.pl(69,143,45,257,1,P.woodL);
    p.pl(349,83,369,142,1,P.woodL); p.pl(369,143,434,257,1,P.woodL);
    p.R(44,258,392,4,P.ink); p.R(47,258,386,2,P.wood);
  }
  function drawWallDecor(p){
    // shelf and jars
    p.R(94,61,90,3,'#6a3e28'); p.R(94,61,90,1,'#c18752'); p.R(100,64,2,5,P.ink); p.R(174,64,2,5,P.ink);
    const jar=(x,y,w,h,c,lid)=>{ p.box(x,y,w,h,c,P.ink,1,1); p.R(x+1,y-2,w-2,2,lid); p.R(x+1,y+1,1,h-3,'#fff3ce'); };
    jar(99,51,8,10,'#e6c68d',P.red); jar(111,52,8,9,'#88b693',P.green); jar(123,51,8,10,'#e5b863',P.orange);
    // bowl stack on shelf
    for(let i=0;i<3;i++){ p.el(144,59-i*2,9,2,'#fff8e8'); p.el(144,59-i*2,6,1,'#8bc5d8'); p.R(135,59-i*2+1,18,1,'#d1b28d'); }
    jar(158,51,8,10,'#d9a6a0',P.redDark); jar(170,52,7,9,'#9eb7d3',P.blue);
    // red diamond 友
    p.R(207,48,20,3,P.ink); p.R(203,51,28,3,P.ink); p.R(199,54,36,3,P.ink); p.R(203,57,28,3,P.ink); p.R(207,60,20,3,P.ink); p.R(207,63,20,2,P.ink);
    p.R(208,49,18,2,P.red); p.R(204,52,26,2,P.red); p.R(200,55,34,2,P.red); p.R(204,58,26,2,P.red); p.R(208,61,18,2,P.red); p.R(208,63,18,1,'#9e2f23');
    p.TB('友',202,50,30,13.5,24,P.cream,{bold:true});
    // menu board
    p.R(245,45,106,39,'#3d2418');
    p.box(242,42,106,39,'#5a3422',P.ink,1,0);
    p.box(246,45,98,33,P.paper,P.ink,1,0);
    p.TB('今日菜牌',246,45,98,10.5,24,P.redDark,{bold:true});
    p.TB('老友粉 10元',251,56,88,10.5,24,P.ink,{align:'left'});
    p.TB('加料 2元起',251,67,88,10.5,24,P.ink,{align:'left'});
    // pins
    p.R(247,46,2,2,'#c18a4e'); p.R(342,46,2,2,'#c18a4e');
    // 挂一串本地辣椒，生活气来自日常，不靠大字标语
    drawChiliString(p,188,63);
  }
  function drawStove(p){
    // stove block
    p.box(92,97,124,25,'#8b5441',P.ink,1,1);
    p.R(94,100,120,3,'#c9885d'); p.R(94,103,120,1,'#5c3325');
    for(let x=102;x<212;x+=16){ p.R(x,105,1,14,'#6d3f2f'); p.R(x+1,110,15,1,'#6d3f2f'); }
    p.R(95,120,118,2,'#48271c');
    // burners
    p.el(110,99,16,4,P.ink); p.el(146,99,16,4,P.ink); p.el(188,99,19,4,P.ink);
    // pot 1 (lidded stock pot)
    p.box(96,87,28,13,'#748f89',P.ink,1,1); p.R(99,89,21,8,P.steel); p.R(101,91,15,1,P.steelL);
    p.R(92,89,4,3,P.ink); p.R(124,89,4,3,P.ink);
    p.el(110,87,15,4,P.ink); p.el(110,86,13,3,P.steelL); p.R(107,81,6,3,P.ink); p.R(109,81,2,2,P.woodL);
    // pot 2 (open broth pot)
    p.box(131,87,30,13,'#748f89',P.ink,1,1); p.R(134,89,24,9,P.steel); p.R(136,90,20,1,P.steelL);
    p.el(146,87,16,5,P.ink); p.el(146,87,14,4,'#e0e4d8'); p.el(146,87,12,3,'#b96538'); p.el(143,86,4,1,'#f2b45d'); p.el(150,88,3,1,'#e29a4d');
    p.R(127,88,4,3,P.ink); p.R(161,88,4,3,P.ink);
    // wok on stove
    p.el(188,100,25,8,P.ink); p.el(188,99,23,6,'#5d3523'); p.el(188,99,19,4,'#371d15');
    p.R(160,97,5,3,P.ink); p.R(211,97,5,3,P.ink);
    p.R(178,96,5,1,'#e6bd57'); p.R(186,98,4,1,'#3a261b'); p.R(193,97,3,1,'#c8442f'); p.R(181,98,2,1,'#77a956'); p.R(190,96,2,1,'#f4d675');
    steam(p,146,78,0.42); steam(p,190,72,0.42);
  }
  function drawAunty(p,x,y){
    // hair (short curls, no hat)
    p.el(x+13,y+8,11,9,P.ink);
    p.R(x+5,y+4,15,11,P.hair); p.R(x+4,y+7,3,6,P.hair); p.R(x+20,y+7,3,6,P.hair);
    p.R(x+7,y+2,5,3,P.hair); p.R(x+12,y+1,6,3,P.hair); p.R(x+18,y+3,4,4,P.hair);
    p.R(x+5,y+8,3,1,P.hairL); p.R(x+15,y+6,3,1,P.hairL); p.R(x+21,y+10,1,3,P.hairL); p.R(x+9,y+3,3,1,'#4a3932');
    // tiny bun at top-right with red tie
    p.el(x+22,y+4,3,3,P.ink); p.el(x+22,y+4,2,2,P.hair); p.R(x+20,y+6,4,1,P.red);
    // face
    p.box(x+7,y+8,13,12,P.skin,P.ink,1,1);
    p.R(x+6,y+13,1,3,P.skin); p.R(x+20,y+13,1,3,P.skin);
    p.R(x+7,y+8,13,3,P.hair); p.R(x+6,y+9,2,4,P.hair); p.R(x+19,y+9,2,4,P.hair);
    p.R(x+9,y+13,2,2,P.ink); p.R(x+16,y+13,2,2,P.ink); p.R(x+9,y+13,1,1,P.white); p.R(x+16,y+13,1,1,P.white);
    p.R(x+9,y+11,2,1,P.hairL); p.R(x+16,y+11,2,1,P.hairL);
    p.R(x+8,y+16,1,1,P.blush); p.R(x+18,y+16,1,1,P.blush);
    p.R(x+11,y+17,4,1,'#7c3c2c'); p.R(x+10,y+16,1,1,'#7c3c2c'); p.R(x+15,y+16,1,1,'#7c3c2c');
    p.R(x+11,y+18,4,1,'#d28e5f');
    // neck
    p.R(x+11,y+20,5,3,P.skin); p.R(x+11,y+22,5,1,P.skinD);
    // floral short-sleeve blouse (mint)
    p.box(x+4,y+23,18,20,'#6da68f',P.ink,1,1);
    p.R(x+2,y+24,4,8,'#6da68f'); p.R(x+1,y+24,5,1,P.ink); p.R(x+1,y+31,5,1,P.ink);
    p.R(x+20,y+24,4,8,'#6da98f'); p.R(x+20,y+24,5,1,P.ink); p.R(x+20,y+31,5,1,P.ink);
    // floral dots
    const fl=[[7,27,'#ffe8b0'],[17,29,'#f4b2a0'],[8,34,'#fff3ce'],[18,36,'#ffe8b0'],[6,31,'#f4b2a0']];
    fl.forEach(([dx,dy,c])=>{ p.R(x+dx,y+dy,1,1,c); p.R(x+dx-1,y+dy+1,1,1,c); p.R(x+dx+1,y+dy+1,1,1,c); p.R(x+dx,y+dy+2,1,1,c); });
    // apron (rust with straps and pocket) - no chef whites
    p.R(x+8,y+23,1,5,'#8f2f25'); p.R(x+17,y+23,1,5,'#8f2f25');
    p.box(x+8,y+27,10,16,'#a63a2d',P.ink,1,1);
    p.R(x+3,y+35,20,2,'#e7c47e'); p.R(x+3,y+37,20,1,'#6a3228');
    p.box(x+10,y+36,6,5,'#8f2f25','#d48a65',1,0);
    p.R(x+11,y+37,4,1,'#fff1c9');
    // left arm reaches to wok with chopsticks
    p.pl(x+4,y+30,x-5,y+27,P.ink,4); p.pl(x+4,y+30,x-5,y+27,P.skin,2);
    p.pl(x-5,y+27,x-10,y+25,P.ink,3); p.pl(x-5,y+27,x-10,y+25,P.skin,1);
    p.R(x-12,y+24,3,2,P.skin);
    // chopsticks
    p.pl(x-11,y+26,x-22,y+18,'#3a2215',1); p.pl(x-10,y+27,x-20,y+20,'#3a2215',1);
    // right arm resting near counter
    p.pl(x+20,y+30,x+23,y+35,P.ink,4); p.pl(x+20,y+30,x+23,y+35,P.skin,2);
    p.R(x+22,y+35,3,2,P.skin);
  }
  function drawCounter(p){
    // dark outline silhouette, wood front, light top
    p.trap(88,360,80,376,115,146,P.ink);
    p.trap(90,358,84,372,117,143,'#7b4932');
    p.trap(94,354,90,362,117,123,'#d89c5f');
    p.trap(95,353,92,360,116,119,'#f0bd78');
    p.R(92,118,272,1,'#ffe0a0');
    p.R(94,126,264,1,'#a66b43'); p.R(92,141,272,2,'#4d2c1f');
    for(let x=104;x<352;x+=34) p.R(x,128,1,12,'#5d3526');
    // 柜前两条壮锦小围边，中间给“老友粉店”招牌留空
    brocadeBand(p,96,135,98,5,'#6e2630','#f5c84d','#d79a3e');
    brocadeBand(p,264,135,86,5,'#6e2630','#f5c84d','#d79a3e');
    drawSignBit(p,198,127,'老友粉店','#f0d39b');
    // bowl stack
    for(let i=0;i<3;i++){
      const cy=114+i*2;
      p.el(113,cy+1,11,3,P.ink); p.el(113,cy,9,2,P.white); p.R(105,cy-2,16,1,'#8cc5d8');
    }
    // QR stand
    p.box(137,100,24,17,P.paper,P.ink,1,0);
    p.TB('扫码',137,100,24,9,24,P.redDark);
    p.R(142,109,14,7,P.ink);
    const qr=['0100110','1101010','0011101','1110010','0101011','1011100','0110010'];
    for(let row=0;row<7;row++)for(let col=0;col<7;col++) if(qr[row][col]==='0') p.R(142+col*2,109+row,1,1,P.paper);
    p.R(147,117,4,3,P.ink);
    // chopstick pot
    p.box(252,109,14,11,'#5d918b',P.ink,1,0); p.el(259,109,7,2,P.ink); p.R(257,101,1,8,P.woodL); p.R(261,102,1,7,P.woodH); p.R(265,100,1,9,P.woodL);
    // topping trays
    const tray=(x,y,c1,c2)=>{ p.box(x,y,28,9,P.steelL,P.ink,1,0); p.R(x+2,y+2,10,5,c1); p.R(x+16,y+2,10,5,c2); p.R(x+2,y+2,10,1,'#fff9e9'); p.R(x+16,y+2,10,1,'#fff9e9'); };
    tray(273,110,'#e8c24d','#4a3224'); tray(305,110,'#fff0bd','#c8442f');
    // chili oil jar
    p.box(338,105,12,14,'#c8563d',P.ink,1,1); p.R(340,108,8,5,'#e4633f'); p.R(339,103,10,3,P.ink); p.R(341,103,6,2,P.yellow);
  }
  function drawPerson(p,x,y,o={}){
    const skin=o.skin||P.skin, hair=o.hair||P.hair, shirt=o.shirt||'#4e83a8';
    // hair shape
    if(o.style==='bun'||o.style==='elder'){
      p.el(x+8,y+1,3,3,P.ink); p.el(x+8,y+1,2,2,hair);
    }
    if(o.style==='long'){
      p.R(x+2,y+4,3,10,P.ink); p.R(x+12,y+4,3,10,P.ink); p.R(x+3,y+5,2,8,hair); p.R(x+12,y+5,2,8,hair);
    }
    p.box(x+3,y+1,10,6,hair,P.ink,1,1);
    p.R(x+2,y+4,2,4,hair); p.R(x+12,y+4,2,3,hair);
    if(o.style==='cap'){ p.box(x+2,y,12,3,o.cap||P.yellow,P.ink,1,0); p.R(x+12,y+2,5,2,o.cap||P.yellow); p.R(x+11,y+4,1,1,P.ink); }
    if(o.style==='elder'){ p.R(x+4,y+2,2,1,'#bdb7ad'); p.R(x+10,y+2,2,1,'#bdb7ad'); }
    // face
    p.box(x+4,y+5,9,8,skin,P.ink,1,1);
    p.R(x+3,y+8,1,3,skin); p.R(x+13,y+8,1,3,skin);
    p.R(x+5,y+5,7,2,hair); p.R(x+4,y+6,2,3,hair); p.R(x+11,y+6,2,3,hair);
    p.R(x+6,y+8,1,2,P.ink); p.R(x+10,y+8,1,2,P.ink);
    p.R(x+6,y+8,1,1,P.white); p.R(x+10,y+8,1,1,P.white);
    if(o.style!=='elder'){ p.R(x+5,y+11,1,1,P.blush); p.R(x+11,y+11,1,1,P.blush); }
    p.R(x+8,y+11,2,1,'#7c3c2c');
    // neck and shirt
    p.R(x+7,y+13,3,2,skin);
    p.box(x+2,y+15,12,10,shirt,P.ink,1,1);
    p.R(x+1,y+17,2,5,shirt); p.R(x+13,y+17,2,5,shirt); p.R(x+1,y+17,2,1,P.ink); p.R(x+13,y+17,2,1,P.ink);
    p.R(x+2,y+24,3,1,P.ink); p.R(x+11,y+24,3,1,P.ink);
    // collar
    p.R(x+6,y+15,1,1,'#fff3ce'); p.R(x+9,y+15,1,1,'#fff3ce'); p.R(x+8,y+16,1,2,skin);
    // arms
    p.R(x,y+19,2,4,skin); p.R(x+14,y+19,2,4,skin);
    p.R(x,y+23,2,1,P.ink); p.R(x+14,y+23,2,1,P.ink);
    if(o.standing){
      p.box(x+4,y+25,3,6,'#56483d',P.ink,1,0); p.box(x+9,y+25,3,6,'#56483d',P.ink,1,0);
      p.R(x+3,y+30,4,2,P.ink); p.R(x+9,y+30,4,2,P.ink); p.R(x+4,y+30,3,1,'#e7d3a2'); p.R(x+10,y+30,3,1,'#e7d3a2');
    }
  }
  function drawStool(p,cx,cy){
    p.R(cx-4,cy-2,8,6,P.ink); p.R(cx-3,cy-2,6,4,P.red); p.R(cx-2,cy-2,4,1,P.redBright);
    p.R(cx-3,cy+4,2,3,P.ink); p.R(cx+1,cy+4,2,3,P.ink);
  }
  function drawTable(p,x,y,w,h){
    p.R(x+1,y+h+6,w-2,3,'rgba(74,43,22,0.20)');
    p.R(x+4,y+h+2,w-8,3,'#a57d52');
    p.R(x+5,y+h,w-10,3,'#603a26');
    p.box(x,y,w,h,P.woodL,P.ink,1,2);
    if(w>=50) brocadeBand(p,x+Math.round(w*0.22),y+6,w-Math.round(w*0.44),5,'#284654','#f5c84d','#c43c3b');
    p.R(x+3,y+2,w-6,2,P.woodH); p.R(x+3,y+h-3,w-6,1,'#9d673d');
    p.R(x+4,y+h,w-8,4,'#9c623d'); p.R(x+4,y+h+4,w-8,1,P.ink);
    p.R(x+3,y+h+4,3,4,P.ink); p.R(x+w-6,y+h+4,3,4,P.ink);
    for(let i=1;i<3;i++) p.R(x+Math.round(w*i/3),y+3,1,h-6,'#b37a46');
  }
  function drawBowl(p,cx,cy){
    p.el(cx+1,cy+2,9,3,'#8d613d');
    p.el(cx,cy,8,4,P.ink); p.el(cx,cy-1,7,3,P.white);
    p.el(cx,cy-1,5,2,'#c96535'); p.R(cx-3,cy-2,2,1,'#e8bf55'); p.R(cx+2,cy-2,2,1,'#3a2218'); p.R(cx-1,cy-2,1,1,P.greenL); p.R(cx+1,cy-1,1,1,'#f4df8a');
    p.R(cx-6,cy+1,12,1,'#e4d9c0');
    p.pl(cx+5,cy-6,cx+11,cy,'#3a2215',1); p.pl(cx+3,cy-6,cx+9,cy,'#3a2215',1);
  }
  function drawDining(p){
    // stools at table sides
    drawStool(p,68,169); drawStool(p,149,170); drawStool(p,191,195); drawStool(p,310,196); drawStool(p,318,176); drawStool(p,393,176);
    const people=[
      {x:82,y:141,shirt:'#4e83a8',style:'short'},
      {x:110,y:141,shirt:'#c8563e',style:'bun',skin:P.skinLight},
      {x:206,y:166,shirt:'#e39a43',style:'short',skin:P.skin},
      {x:232,y:164,shirt:'#5b8f55',style:'elder',hair:'#8c8379',skin:'#e3ab7a'},
      {x:262,y:166,shirt:'#4f8ca2',style:'cap',cap:'#d8aa40',skin:'#cf9360'},
      {x:331,y:147,shirt:'#ead7ae',style:'long',skin:'#edbd8c'},
      {x:356,y:147,shirt:'#b74b3a',style:'short',skin:'#d89a67'},
    ];
    people.forEach(o=>drawPerson(p,o.x,o.y,o));
    drawTable(p,76,160,62,25);
    drawTable(p,202,185,96,27);
    drawTable(p,326,166,58,24);
    // bowls on table A
    drawBowl(p,92,170); drawBowl(p,119,173); drawBowl(p,136,168);
    // bowls on table B
    drawBowl(p,218,194); drawBowl(p,243,195); drawBowl(p,271,194); drawBowl(p,286,191);
    // bowls on table C
    drawBowl(p,342,176); drawBowl(p,366,177);
    // small side items: tissue box and chili jar on B
    p.box(252,190,12,5,'#fff5dc',P.ink,1,0); p.R(253,191,10,1,'#d7c29e'); p.R(257,188,2,3,'#fff5dc');
    // steam on a few bowls
    steamSmall(p,92,161); steamSmall(p,243,185); steamSmall(p,342,167); steamSmall(p,218,185);
    // outside queue
    drawPerson(p,13,178,{shirt:'#4f8ca2',style:'short',standing:true,skin:'#e6b07d'});
    drawPerson(p,17,209,{shirt:'#7a9a52',style:'cap',cap:'#e5c64b',standing:true,skin:'#d69a67'});
    // speech bubble
    p.box(27,154,45,14,P.white,P.ink,1,1);
    p.R(36,168,3,2,P.white); p.R(39,170,2,2,P.white); p.R(37,167,3,1,P.white);
    p.TB('好香啊',27,154,45,14,24,P.ink);
  }
  // =====================================================================
  // V5 主营业场景：开罗式“斜俯整店落进街区”
  // V4 的问题是正面剖面店铺直接压在一条立面街上，像一张贴在背景上的贴纸。
  // V5 换成同一套斜俯地格：整店是骑楼楼的一层转角铺，楼上有完整二层立面，
  // 店前是连续人行道，排队、榕树、电驴、门牌与地砖全部按同一投影落地。
  // =====================================================================
  const ISO_OX=250, ISO_OY=124;
  const RX0=-72, RX1=88, RY0=-36, RY1=106;
  const FLOOR_Z=2, WALL_TOP_Z=40;
  function isoP(x,y,z=0){ return [ISO_OX+(x-y), ISO_OY+(x+y)*0.5-(z||0)]; }
  function isoPoly(p,pts,fill){
    let minY=Infinity,maxY=-Infinity;
    for(const pt of pts){ if(pt[1]<minY) minY=pt[1]; if(pt[1]>maxY) maxY=pt[1]; }
    const y0=Math.floor(minY), y1=Math.ceil(maxY);
    for(let yy=y0; yy<y1; yy++){
      const y=yy+0.5, xs=[];
      for(let i=0;i<pts.length;i++){
        const a=pts[i], b=pts[(i+1)%pts.length];
        if((a[1]<=y && b[1]>y)||(b[1]<=y && a[1]>y)){
          xs.push(a[0]+(y-a[1])/(b[1]-a[1])*(b[0]-a[0]));
        }
      }
      xs.sort((a,b)=>a-b);
      for(let i=0;i+1<xs.length;i+=2){
        const l=Math.floor(xs[i]), r=Math.ceil(xs[i+1]);
        if(r>l) p.R(l,yy,r-l,1,fill);
      }
    }
  }
  function isoQuad(p,x0,x1,y0,y1,z,fill){
    isoPoly(p,[isoP(x0,y0,z),isoP(x1,y0,z),isoP(x1,y1,z),isoP(x0,y1,z)],fill);
  }
  function isoFaceY(p,y,x0,x1,z0,z1,fill){
    isoPoly(p,[isoP(x0,y,z0),isoP(x1,y,z0),isoP(x1,y,z1),isoP(x0,y,z1)],fill);
  }
  function isoFaceX(p,x,y0,y1,z0,z1,fill){
    isoPoly(p,[isoP(x,y0,z0),isoP(x,y1,z0),isoP(x,y1,z1),isoP(x,y0,z1)],fill);
  }
  function isoLine(p,x0,y0,z0,x1,y1,z1,c,t=1){
    const a=isoP(x0,y0,z0), b=isoP(x1,y1,z1);
    p.pl(a[0],a[1],b[0],b[1],c,t);
  }
  function isoBox(p,x0,x1,y0,y1,z0,z1,cTop,cFront,cSide,edge){
    isoFaceY(p,y1,x0,x1,z0,z1,cFront);
    isoFaceX(p,x1,y0,y1,z0,z1,cSide);
    isoQuad(p,x0,x1,y0,y1,z1,cTop);
    if(edge){
      isoLine(p,x0,y1,z1,x1,y1,z1,edge,1);
      isoLine(p,x1,y0,z1,x1,y1,z1,edge,1);
      isoLine(p,x1,y1,z0,x1,y1,z1,edge,1);
      isoLine(p,x0,y1,z0,x1,y1,z0,edge,1);
    }
  }

  // ---------- 背景：南宁天空 + 远处旧城楼群 + 整片斜俯铺地 ----------
  function drawIsoBackdrop(p){
    p.R(0,34,480,230,'#b8dcd4');
    p.R(0,34,480,10,'#d9eee6'); p.R(0,44,480,14,'#cde7de'); p.R(0,58,480,22,'#bfddd5');
    p.R(30,38,38,2,'#eff9f1'); p.R(40,40,27,1,'#e0f1e9'); p.R(22,42,22,1,'#d5ebe2');
    p.R(388,38,38,2,'#eff9f1'); p.R(399,40,28,1,'#e0f1e9'); p.R(378,42,22,1,'#d5ebe2');
    // 远处高楼：只给灰青剪影与窗格，不当主景；近处骑楼会把它们压住一半。
    const far=[[0,75,29,82,'#8eadac','#a7c2bd'],[26,59,24,98,'#98b5b1','#b2cbc5'],[49,82,28,75,'#87a5a4','#a0bbb6'],[73,67,23,90,'#92b0ac','#abc4be'],[412,68,28,90,'#8eadac','#a5c0ba'],[437,55,33,103,'#84a6a3','#9fbab5'],[466,80,20,78,'#96b3ae','#aec7c0']];
    far.forEach((b,i)=>{
      const [x,y,w,h,c1,c2]=b;
      p.R(x,y,w,h,c1); p.R(x,y,w,3,c2); p.R(x+w-4,y+3,4,h-3,'rgba(40,70,75,0.12)');
      for(let yy=y+10; yy<y+h-5; yy+=12){
        for(let xx=x+5; xx<x+w-4; xx+=9){
          const lit=((xx*3+yy*5+i)%7!==0);
          p.R(xx,yy,4,5,lit?'#6d9291':'#a9c3bc'); p.R(xx+1,yy+1,2,3,lit?'#9bb9b3':'#91afaa');
        }
      }
      p.R(x+2,y+h-3,w-4,2,'#7f9f9c');
    });
    // 全屏共享同一张斜俯地格：~2:1 等距方块，不再“背景一套透视、店一套透视”。
    isoQuad(p,-185,200,-100,220,0,'#aeb19c');
    for(let xx=-180; xx<=192; xx+=24) isoLine(p,xx,-96,0,xx,216,0,'#959b8b',1);
    for(let yy=-92; yy<=212; yy+=24) isoLine(p,-180,yy,0,198,yy,0,'#959b8b',1);
    // 几种略浅/略深的石板，打破大面积平色。
    const slabs=[[-120,-24,26,20,'#b8baa4'],[-52,40,30,22,'#a5aa98'],[38,-40,24,26,'#b9bba5'],[118,18,28,24,'#a6aa97'],[82,118,32,22,'#bcc0a9'],[-52,146,34,20,'#b6b8a1'],[138,168,26,24,'#a9ad99'],[-112,80,30,22,'#b1b49f']];
    slabs.forEach(([x,y,w,h,c])=>isoQuad(p,x,x+w,y,y+h,0,c));
    for(let xx=-180; xx<=192; xx+=24) isoLine(p,xx,-96,0,xx,216,0,'#8d9486',1);
    for(let yy=-92; yy<=212; yy+=24) isoLine(p,-180,yy,0,198,yy,0,'#8d9486',1);
    // 店前人行道：靠两条外边各铺一条整砖带，视觉上与店内地台直接相接。
    const walkA=[-116,122,RY1,137], walkB=[89,147,RY0,137];
    isoQuad(p,walkA[0],walkA[1],walkA[2],walkA[3],0,'#c5c0a9');
    isoQuad(p,walkB[0],walkB[1],walkB[2],walkB[3],0,'#bcbca6');
    for(let xx=-114; xx<=120; xx+=18) isoLine(p,xx,RY1,0,xx,136,0,'#a6a590',1);
    for(let yy=RY1+7; yy<136; yy+=15) isoLine(p,-116,yy,0,122,yy,0,'#a6a590',1);
    for(let xx=96; xx<=144; xx+=16) isoLine(p,xx,RY0+2,0,xx,136,0,'#a1a38e',1);
    for(let yy=RY0+10; yy<136; yy+=16) isoLine(p,89,yy,0,147,yy,0,'#a1a38e',1);
    isoLine(p,-116,RY1,0,122,RY1,0,'#827f6b',2);
    isoLine(p,RY1-17,RY1-0,0,147,RY0,0,'#827f6b',1);
    // 少量叶影、水渍与落花，让大面石板不死板。
    const stains=[[54,184],[98,211],[148,224],[114,168],[380,204],[426,216],[348,236],[462,232],[36,204],[168,236],[302,250]];
    stains.forEach(([x,y],i)=>{ p.R(x,y,5,2,i%2?'rgba(72,86,75,0.16)':'rgba(255,246,214,0.22)'); p.R(x+2,y+2,2,1,'rgba(72,86,75,0.12)'); });
    // 前景两条补远地格：主镜头下沿两角必须继续是石板路，不能露天空青色。
    isoQuad(p,-270,115,172,350,0,'#aeb19c');
    for(let xx=-264; xx<=112; xx+=24) isoLine(p,xx,172,0,xx,350,0,'#959b8b',1);
    for(let yy=176; yy<=344; yy+=24) isoLine(p,-270,yy,0,115,yy,0,'#959b8b',1);
    isoQuad(p,105,350,-42,350,0,'#acb09b');
    for(let xx=128; xx<=344; xx+=24) isoLine(p,xx,-42,0,xx,350,0,'#929988',1);
    for(let yy=-32; yy<=344; yy+=24) isoLine(p,105,yy,0,350,yy,0,'#929988',1);
    // 补几张稍亮石板块，避免新铺前角又变成平涂。
    isoQuad(p,-150,-118,226,252,0,'#b8baa4');
    isoQuad(p,196,228,268,296,0,'#b9bca6');
    isoQuad(p,264,298,94,122,0,'#b5b8a2');
    isoQuad(p,132,162,148,176,0,'#b9bca5');
  }

  // ---------- 骑楼二层立面：同一栋转角楼的上半部，压住剖面店的“屋顶边” ----------
  function isoWindowY(p,y,c,z0,z1){
    isoFaceY(p,y,c-16,c+16,z0,z1,'#f1d9ad');
    isoFaceY(p,y,c-13,c+13,z0+3,z1-3,'#203f47');
    isoFaceY(p,y,c-10,c+10,z0+6,z1-6,'#67938f');
    for(let z=z0+9; z<z1-6; z+=4){
      isoFaceY(p,y,c-10,c+10,z,z+1,'#355f64');
      isoFaceY(p,y,c-8,c+8,z+1,z+2,'#8bb2a7');
    }
    isoFaceY(p,y,c-1,c+1,z0+6,z1-6,'#203f47');
    // open shutter leaves
    isoFaceY(p,y,c-20,c-16,z0,z1,'#8b3b36'); isoFaceY(p,y,c-19,c-17,z0+3,z1-3,'#bb5349');
    isoFaceY(p,y,c+16,c+20,z0,z1,'#8b3b36'); isoFaceY(p,y,c+17,c+19,z0+3,z1-3,'#bb5349');
  }
  function isoWindowX(p,x,c,z0,z1){
    isoFaceX(p,x,c-16,c+16,z0,z1,'#ead1a6');
    isoFaceX(p,x,c-13,c+13,z0+3,z1-3,'#203f47');
    isoFaceX(p,x,c-10,c+10,z0+6,z1-6,'#67938f');
    for(let z=z0+9; z<z1-6; z+=4){
      isoFaceX(p,x,c-10,c+10,z,z+1,'#355f64');
      isoFaceX(p,x,c-8,c+8,z+1,z+2,'#8bb2a7');
    }
    isoFaceX(p,x,c-1,c+1,z0+6,z1-6,'#203f47');
    isoFaceX(p,x,c-20,c-16,z0,z1,'#8b3b36'); isoFaceX(p,x,c-19,c-17,z0+3,z1-3,'#bb5349');
    isoFaceX(p,x,c+16,c+20,z0,z1,'#8b3b36'); isoFaceX(p,x,c+17,c+19,z0+3,z1-3,'#bb5349');
  }
  function drawUpperQilou(p){
    const UZ=92;
    // 朝右下的一面（y=RY0）
    isoFaceY(p,RY0,RX0,RX1,WALL_TOP_Z,UZ,'#c9a57b');
    isoFaceY(p,RY0,RX0,RX1,WALL_TOP_Z,49,'#d2ad82');
    isoFaceY(p,RY0,RX0,RX1,69,UZ,'#be9a72');
    isoFaceY(p,RY0,RX0,RX1,65,69,'#a27d57');
    isoFaceY(p,RY0,RX0,RX1,87,91,'#ecd2a2');
    isoFaceY(p,RY0,RX0,RX1,91,UZ,'#214b55');
    for(let xx=RX0+4; xx<RX1; xx+=12) isoLine(p,xx,RY0,91,xx,RY0,UZ,'#3f7274',1);
    let by=RX0;
    for(const c of [-53,-15,23,61]){
      isoWindowY(p,RY0,c,44,68);
      by+=38;
    }
    // 上排小气窗（在可视的右半段补层级）
    [23,61].forEach(c=>{
      isoFaceY(p,RY0,c-11,c+11,74,83,'#ead1a6'); isoFaceY(p,RY0,c-8,c+8,76,81,'#3f6d6e');
      isoFaceY(p,RY0,c-1,c+1,76,81,'#203f47'); isoFaceY(p,RY0,c-8,c+8,78,79,'#294e55');
    });
    for(let xx=RX0+18; xx<RX1; xx+=38) isoLine(p,xx,RY0,WALL_TOP_Z,xx,RY0,UZ,'#b38d63',1);
    // 白灰剥落/雨痕
    isoFaceY(p,RY0,-29,-18,50,61,'#b69068'); isoFaceY(p,RY0,39,44,52,58,'#ad8a66');
    for(let xx=8; xx<75; xx+=19) isoLine(p,xx,RY0,72,xx,RY0,86,'rgba(92,72,54,0.25)',1);
    // 朝左下的一面（x=RX0）
    isoFaceX(p,RX0,RY0,RY1,WALL_TOP_Z,UZ,'#bd9d78');
    isoFaceX(p,RX0,RY0,RY1,WALL_TOP_Z,49,'#c8a781');
    isoFaceX(p,RX0,RY0,RY1,69,UZ,'#b08f6d');
    isoFaceX(p,RX0,RY0,RY1,65,69,'#967450');
    isoFaceX(p,RX0,RY0,RY1,87,91,'#e1c79b');
    isoFaceX(p,RX0,RY0,RY1,91,UZ,'#224b54');
    for(let yy=RY0+4; yy<RY1; yy+=12) isoLine(p,RX0,yy,91,RX0,yy,UZ,'#3d6d70',1);
    for(const c of [-12,28,68]){
      isoWindowX(p,RX0,c,44,68);
    }
    for(let yy=RY0+22; yy<RY1; yy+=38) isoLine(p,RX0,yy,WALL_TOP_Z,RX0,yy,UZ,'#a68767',1);
    isoFaceX(p,RX0,10,34,75,82,'#e6cb9e'); isoFaceX(p,RX0,14,30,77,80,'#446c6c');
    isoFaceX(p,RX0,4,14,53,62,'#ae8c69'); isoLine(p,RX0,84,50,RX0,84,82,'rgba(86,69,54,0.23)',1);
    // 转角柱与檐口
    isoLine(p,RX0,RY0,WALL_TOP_Z,RX0,RY0,UZ,'#ecd3a8',2);
    isoLine(p,RX0+3,RY0,WALL_TOP_Z,RX0+3,RY0,UZ,'#7c624b',1);
    isoLine(p,RX0,RY0+3,WALL_TOP_Z,RX0,RY0+3,UZ,'#8a6c50',1);
    // 二层阳台垂下来的三角梅与一线蕨叶（只占墙边，不盖招牌与窗）
    for(let yy=10; yy<88; yy+=8){
      const q=isoP(RX0+1,yy,46-(yy%3));
      p.R(q[0]-2,q[1],4,3,'#3f7f5d'); p.R(q[0]-1,q[1]-1,2,2,'#7eb080');
      if(yy%16===2){ p.R(q[0]-3,q[1]+1,3,3,'#c83f47'); p.R(q[0]-2,q[1],2,2,'#ed7666'); p.R(q[0]+1,q[1]+2,2,2,'#a23445'); }
    }
    // 檐下小灯笼串：连接两面立面，也把注意点从二层收回到一层店口。
    const lant=(x,y)=>{ p.R(x,y,1,5,'#2a211d'); p.box(x-4,y+5,9,10,'#b43a37','#261b1b',1,2); p.R(x-2,y+6,5,1,'#e56b57'); p.R(x-2,y+13,5,1,'#7b2429'); pDiamond(p,x,y+10,2,'#f5c84d'); p.R(x,y+15,1,4,'#f0b74d'); };
    lant(326,112); lant(346,122); lant(367,133); lant(184,57);
  }
  // 主楼右侧再接一间骑楼铺：从转角落进整条街。它在榕树后面，只负责把“独栋舞台”
  // 接成连续街墙；主角仍是老友粉店，不给邻铺抢戏的招牌与人物。
  function drawAdjacentQilou(p){
    const X0=RX1, X1=212, UZ=84;
    isoFaceY(p,RY0,X0,X1,FLOOR_Z,UZ,'#bfa987');
    isoFaceY(p,RY0,X0,X1,FLOOR_Z,34,'#a9c2b6');
    for(let x=X0+4;x<X1;x+=14) isoLine(p,x,RY0,FLOOR_Z,x,RY0,34,'#7fa69e',1);
    isoFaceY(p,RY0,X0,X1,34,37,'#8b6e52');
    // 邻铺下层：关着的木排门与一段青瓦雨棚，安静退后
    isoFaceY(p,RY0,96,128,3,26,'#765139');
    isoFaceY(p,RY0,134,170,3,26,'#6c4936');
    isoFaceY(p,RY0,176,204,3,26,'#7c553b');
    for(let x=100;x<128;x+=8) isoLine(p,x,RY0,3,x,RY0,26,'#503526',1);
    for(let x=138;x<170;x+=8) isoLine(p,x,RY0,3,x,RY0,26,'#4a3125',1);
    for(let x=180;x<204;x+=8) isoLine(p,x,RY0,3,x,RY0,26,'#53382a',1);
    isoFaceY(p,RY0,X0,X1,26,30,'#254a53');
    isoFaceY(p,RY0,X0,X1,28,29,'#3e7578');
    for(let x=X0+2;x<X1;x+=9) isoLine(p,x,RY0,26,x,RY0,30,'#183a44',1);
    // 二层两扇百叶窗 + 一扇小气窗
    isoWindowY(p,RY0,116,44,63); isoWindowY(p,RY0,158,44,63);
    isoFaceY(p,RY0,132,142,70,77,'#e9d1a8'); isoFaceY(p,RY0,134,140,72,76,'#355f64');
    isoFaceY(p,RY0,183,197,70,77,'#e9d1a8'); isoFaceY(p,RY0,185,195,72,76,'#355f64');
    // 檐口、女儿墙与细窗缝
    isoFaceY(p,RY0,X0,X1,78,UZ,'#e2c79b'); isoFaceY(p,RY0,X0,X1,74,78,'#9a7759');
    isoFaceY(p,RY0,X0,X1,UZ-2,UZ,'#214952');
    for(let x=X0+5;x<X1;x+=11) isoLine(p,x,RY0,UZ-2,x,RY0,UZ,'#3a6c70',1);
    isoFaceY(p,RY0,144,151,38,47,'#ebd4ab'); isoFaceY(p,RY0,146,149,39,45,'#6b9691');
    // 邻铺门头一块小蓝牌，字只做两条压线；看不清字反而像真实街景。
    isoFaceY(p,RY0,150,168,22,27,'#305963'); isoFaceY(p,RY0,153,165,24,25,'#d9c397');
    // 两层之间滴水/旧痕
    isoLine(p,X0+7,RY0,40,X0+7,RY0,62,'rgba(80,62,48,0.22)',1);
    isoLine(p,X0+62,RY0,42,X0+62,RY0,58,'rgba(80,62,48,0.18)',1);
  }

  // ---------- 店内：地台、两面背墙（其余两面敞开为人流与街） ----------
  function drawIsoFloor(p){
    // 地台厚度（落在地面上，不再是悬浮纸盒）
    isoFaceY(p,RY1,RX0,RX1,0,FLOOR_Z,'#765a3f');
    isoFaceX(p,RX1,RY0,RY1,0,FLOOR_Z,'#664a36');
    isoQuad(p,RX0,RX1,RY0,RY1,FLOOR_Z,'#d7b27b');
    const step=16;
    let ix=0;
    for(let x=RX0; x<RX1; x+=step, ix++){
      let iy=0;
      for(let y=RY0; y<RY1; y+=step, iy++){
        const xe=Math.min(x+step,RX1), ye=Math.min(y+step,RY1);
        const c=((ix+iy)%2===0)?'#dfbc86':'#d5af78';
        isoQuad(p,x,xe,y,ye,FLOOR_Z,c);
      }
    }
    // 斜俯方砖缝，线宽 1 个逻辑像素
    for(let x=RX0; x<=RX1; x+=step) isoLine(p,x,RY0,FLOOR_Z,x,RY1,FLOOR_Z,'#b18b5f',1);
    for(let y=RY0; y<=RY1; y+=step) isoLine(p,RX0,y,FLOOR_Z,RX1,y,FLOOR_Z,'#b18b5f',1);
    // 内圈走边：贴着敞开的两条边画一圈壮锦红金足线，强调真正的地台边界。
    const inX0=RX0+5,inX1=RX1-5,inY0=RY0+5,inY1=RY1-5;
    isoLine(p,inX0,inY0,FLOOR_Z,inX1,inY0,FLOOR_Z,'#b0453c',1);
    isoLine(p,inX0,inY1,FLOOR_Z,inX1,inY1,FLOOR_Z,'#b0453c',1);
    isoLine(p,inX1,inY0,FLOOR_Z,inX1,inY1,FLOOR_Z,'#b0453c',1);
    isoLine(p,inX0,inY0,FLOOR_Z,inX0,inY1,FLOOR_Z,'#b0453c',1);
    for(let x=inX0+7; x<inX1; x+=18){
      let q=isoP(x,inY1,FLOOR_Z+0.5); pDiamond(p,q[0],q[1],2,'#f1c85f');
      q=isoP(x,inY0,FLOOR_Z+0.5); pDiamond(p,q[0],q[1],2,'#f1c85f');
    }
    // 入口几块砖的磨损与落汤渍
    p.R(145,202,10,2,'#c19a66'); p.R(176,216,14,1,'#c19866'); p.R(210,190,8,1,'#c8a26c');
    p.R(132,174,7,1,'#bd9765');
  }
  function drawIsoWalls(p){
    // 后墙一面（A→B，朝右下）
    isoFaceY(p,RY0,RX0,RX1,FLOOR_Z,WALL_TOP_Z,'#efdcb5');
    isoFaceY(p,RY0,RX0,RX1,FLOOR_Z,15,'#a3cbc2');
    for(let x=RX0; x<=RX1; x+=12) isoLine(p,x,RY0,FLOOR_Z,x,RY0,15,'#73a39c',1);
    for(let z=6; z<=14; z+=4) isoLine(p,RX0,RY0,z,RX1,RY0,z,'#86b1a9',1);
    isoFaceY(p,RY0,RX0,RX1,15,17,'#5e8f8d');
    isoFaceY(p,RY0,RX0,RX1,17,WALL_TOP_Z,'rgba(255,246,216,0.10)');
    // 后墙另一面（A→D，朝左下），略暖略暗，配合光从街口来
    isoFaceX(p,RX0,RY0,RY1,FLOOR_Z,WALL_TOP_Z,'#e7d3aa');
    isoFaceX(p,RX0,RY0,RY1,FLOOR_Z,14,'#96c0b8');
    for(let y=RY0; y<=RY1; y+=12) isoLine(p,RX0,y,FLOOR_Z,RX0,y,14,'#6f9f99',1);
    for(let z=6; z<=13; z+=4) isoLine(p,RX0,RY0,z,RX0,RY1,z,'#83afa7',1);
    isoFaceX(p,RX0,RY0,RY1,14,16,'#5b8c89');
    isoFaceX(p,RX0,RY0,RY1,16,WALL_TOP_Z,'rgba(255,244,210,0.08)');
    // 顶部木梁 / 瓦唇：把店内墙面与二层立面明确接合
    isoFaceY(p,RY0,RX0,RX1,36,WALL_TOP_Z,'#5e3a29');
    isoFaceY(p,RY0,RX0,RX1,38.5,WALL_TOP_Z,'#234b54');
    for(let x=RX0+3; x<RX1; x+=9) isoLine(p,x,RY0,39,x,RY0,WALL_TOP_Z,'#3f7072',1);
    isoFaceX(p,RX0,RY0,RY1,36,WALL_TOP_Z,'#533423');
    isoFaceX(p,RX0,RY0,RY1,38.5,WALL_TOP_Z,'#214852');
    for(let y=RY0+3; y<RY1; y+=9) isoLine(p,RX0,y,39,RX0,y,WALL_TOP_Z,'#3c6c70',1);
    isoLine(p,RX0,RY0,36,RX1,RY0,36,'#3a2419',2);
    isoLine(p,RX0,RY0,36,RX0,RY1,36,'#3a2419',2);
    // 梁上小金钉
    for(let x=RX0+8; x<RX1; x+=16){ const q=isoP(x,RY0,38); p.R(q[0],q[1],2,2,'#f0c661'); }
    for(let y=RY0+8; y<RY1; y+=16){ const q=isoP(RX0,y,38); p.R(q[0],q[1],2,2,'#f0c661'); }
  }

  // ---------- 厨房小件：用同一斜俯地格落地 ----------
  function drawIsoJar(p,cx,baseY,s,body,lid){
    const w=Math.max(4,6*s);
    p.el(cx+1*s,baseY+1*s,w,w*0.38,'rgba(40,22,14,0.22)');
    p.R(cx-w,baseY-5.6*s,w*2,5.2*s,P.ink);
    p.R(cx-w+1,baseY-4.8*s,w*2-2,4*s,body);
    p.R(cx-w+1.4,baseY-4.2*s,1.2,3*s,'rgba(255,239,200,0.52)');
    p.el(cx,baseY-5.5*s,w*1.35,w*.5,lid||'#7d382e');
    p.R(cx-w*.55,baseY-7*s,w*1.1,1.5*s,P.ink);
    p.R(cx-w*.42,baseY-7.4*s,w*.84,1.2*s,lid||'#7d382e');
    p.R(cx-w*.55,baseY-3.2*s,w*1.1,1.5*s,'#f0d39a');
  }
  function placeJar(p,x,y,z,s,body,lid){
    const q=isoP(x,y,z);
    drawIsoJar(p,q[0],q[1],s,body,lid);
  }
  function drawWallShelfDecor(p){
    // 后墙上层一架：粗陶罐、酱料瓶和一小叠灰瓷碗
    isoBox(p,-68,-20,RY0,RY0+8,27,29,'#d6a36b','#95623b','#80522e','#4c3020');
    isoLine(p,-68,RY0+8,29,-20,RY0+8,29,'#f0c184',1);
    placeJar(p,-58,-32,29,1.0,'#b55a40','#6f2f29');
    placeJar(p,-47,-32,29,0.82,'#d1c19c','#9b4436');
    placeJar(p,-37,-32,29,0.94,'#6f3f28','#3f2a26');
    placeJar(p,-27,-32,29,0.78,'#c87d45','#e8c15c');
    // 小碗叠
    for(let i=0;i<3;i++){
      const q=isoP(-13,-32,29+i*2.2);
      p.el(q[0],q[1],5,2,P.ink); p.el(q[0],q[1]-.5,4,1.6,'#f4e4c9'); p.el(q[0],q[1]-1,3,1.1,'#d6c09e');
    }
    // 左墙一架：继续用同一套陶罐色，与后墙呼应
    isoBox(p,RX0,RX0+8,10,54,25,27,'#d1a06b','#90603c','#7c502f','#4b3021');
    isoLine(p,RX0+8,10,27,RX0+8,54,27,'#efc181',1);
    placeJar(p,-67,16,27,0.9,'#a84b3b','#662c2a');
    placeJar(p,-67,28,27,0.8,'#c7b28a','#9e3d34');
    placeJar(p,-67,40,27,0.87,'#7d522e','#3a2a24');
    // 挂一串干辣椒：广西店里的生活物，位置在左墙架下空处
    drawChiliString(p,91,112);
  }

  function drawStockPot(p,cx,baseY,r){
    p.el(cx+2,baseY+2,r+2,r*.42,'rgba(26,20,15,0.25)');
    p.R(cx-r,baseY-13,r*2,13,P.ink);
    p.el(cx,baseY,r,r*.42,'#282d2b');
    p.R(cx-r+1,baseY-12,r*2-2,11,'#8c9a92');
    p.R(cx-r+2,baseY-11,3,8,'#c8d3ca');
    p.R(cx-r+1,baseY-5,r*2-2,2,'#5f6e68');
    p.el(cx,baseY-13,r,r*.45,P.ink);
    p.el(cx,baseY-13.5,r-1,r*.37,'#cbd6cc');
    p.el(cx,baseY-13.5,r-2.2,r*.28,'#8e5029');
    p.el(cx-1,baseY-14,r-4,r*.16,'#dc8c3c');
    p.R(cx-r-2,baseY-11,3,2,P.ink); p.R(cx-r-2,baseY-11,2,1,'#aeb9b1');
    p.R(cx+r-1,baseY-11,3,2,P.ink); p.R(cx+r-1,baseY-11,2,1,'#aeb9b1');
    p.R(cx-4,baseY-16,4,1,'#f0c276'); p.R(cx+2,baseY-15,2,1,'#6a3b22');
    steam(p,cx-3,baseY-22,0.7);
  }
  function drawSaucePot(p,cx,baseY,r){
    p.el(cx+1,baseY+2,r+2,r*.4,'rgba(26,20,15,0.24)');
    p.R(cx-r,baseY-9,r*2,9,P.ink);
    p.R(cx-r+1,baseY-8,r*2-2,7,'#9aa79f');
    p.R(cx-r+2,baseY-7,2,5,'#d2dcd3');
    p.el(cx,baseY-9,r,r*.42,P.ink);
    p.el(cx,baseY-9.5,r-1,r*.34,'#d5dfd4');
    p.el(cx,baseY-9.5,r-2,r*.24,'#c96e34');
    p.R(cx+2,baseY-11,3,1,'#e39242');
    p.el(cx,baseY-13,3,1.5,'#f6f0df'); p.R(cx-5,baseY-17,3,1,'#fff8e8'); p.R(cx-1,baseY-20,3,1,'#fff8e8');
  }
  function drawWok(p,cx,cy){
    p.el(cx+2,cy+6,18,5,'rgba(26,18,13,0.24)');
    p.el(cx,cy+2,17,6,P.ink);
    p.el(cx,cy+1,15,5,'#39342d');
    p.el(cx,cy-1,16,5,P.ink);
    p.el(cx,cy-2,15,4,'#7e8175');
    p.el(cx,cy-2.5,13.5,3.3,'#b06d34');
    p.el(cx-2,cy-3,9,2.6,'#c9863d');
    p.el(cx-4,cy-3.2,5,1.7,'#e4a64f');
    // 酸笋、豆豉、辣椒、蒜米、葱花
    for(const [dx,dy,w,c] of [[-8,-1,5,'#ecd06b'],[-4,1,4,'#e0bd54'],[-1,-3,4,'#f0d980'],[3,-1,3,'#d3b04d'],[6,1,3,'#eed06b']]) p.R(cx+dx,cy+dy,w,1,c);
    for(const [dx,dy,c] of [[-7,1,'#39261f'],[-2,0,'#422b22'],[2,1,'#4b2f24'],[4,0,'#35211c'],[7,0,'#42291f']]) p.R(cx+dx,cy+dy,2,1,c);
    for(const [dx,dy,c] of [[-3,-1,'#d44a35'],[1,-2,'#e56446'],[4,1,'#c63e2f'],[8,-1,'#da5b3d']]) p.R(cx+dx,cy+dy,2,1,c);
    for(const [dx,dy,c] of [[-5,-2,'#fff1ca'],[0,1,'#f4e5bd'],[5,-2,'#fff1ca'],[8,1,'#e7d6a9']]) p.R(cx+dx,cy+dy,1,1,c);
    for(const [dx,dy,c] of [[-6,-2,'#6ba852'],[2,-1,'#74b35a'],[7,2,'#63a04e'],[9,-2,'#7fbe63']]) p.R(cx+dx,cy+dy,1,2,c);
    // 锅耳 / 长勺
    p.R(cx-18,cy-1,4,2,P.ink); p.R(cx-18,cy-1,3,1,'#b5b9aa');
    p.R(cx+15,cy,4,2,P.ink); p.R(cx+15,cy,3,1,'#b5b9aa');
    p.pl(cx-2,cy-3,cx+15,cy-12,P.ink,2); p.pl(cx-2,cy-3,cx+15,cy-12,'#8a765d',1);
    p.el(cx+16,cy-13,3,2,P.ink); p.el(cx+16,cy-13,2,1.5,'#a39b85');
    steam(p,cx-4,cy-13,0.8);
    p.R(cx-11,cy+1,3,2,'#ea863d'); p.R(cx+8,cy+3,4,2,'#ec863c');
  }
  function drawIsoKitchen(p){
    // 左侧备料长案（顺左墙摆，顺斜俯地格朝里走）
    isoBox(p,-70,-48,10,72,FLOOR_Z,15,'#d8ad74','#8a5737','#76482d',P.ink);
    isoLine(p,-70,72,15,-48,72,15,'#f1c489',1);
    isoLine(p,-48,10,15,-48,72,15,'#e1b77e',1);
    for(let yy=20; yy<70; yy+=11) isoLine(p,-69,yy,15,-49,yy,15,'#b98759',1);
    // 案上：罐子、料盒、一小篮青菜
    for(const [yy,body,lid,s] of [[17,'#b1523d','#6c302a',0.92],[30,'#d1bf93','#a24435',0.8],[43,'#75452b','#3a2924',0.86],[55,'#c18a4f','#edd06e',0.74]]){
      const q=isoP(-59,yy,15);
      drawIsoJar(p,q[0],q[1],s,body,lid);
    }
    const b=isoP(-56,68,15);
    p.box(b[0]-8,b[1]-6,16,7,'#a87645',P.ink,1,1);
    for(let i=0;i<6;i++){ p.R(b[0]-6+i*2,b[1]-7-(i%2),2,2,i%2?'#5f9e51':'#7eb965'); p.R(b[0]-6+i*2,b[1]-5,2,1,'#4c8245'); }
    // 主操作台
    const CX0=-58,CX1=58,CY0=-31,CY1=-14,CZ0=2,CZ1=13;
    isoBox(p,CX0,CX1,CY0,CY1,CZ0,CZ1,'#d6a269','#865434','#70452b',P.ink);
    isoLine(p,CX0,CY1,CZ1,CX1,CY1,CZ1,'#f0bf80',1);
    isoLine(p,CX0,CY0,CZ1,CX0,CY1,CZ1,'#eac087',1);
    for(let xx=-47; xx<56; xx+=17) isoLine(p,xx,CY0,CZ1,xx,CY1,CZ1,'#ba8555',1);
    // 灶上三锅：左大汤锅、中炒锅、右小酱锅
    drawStockPot(p,234,79,11);
    drawSaucePot(p,312,118,10);
    drawWok(p,274,99);
    // 阿姆站灶后。先画人，再把柜台前脸盖回来：只露上身与翻锅的手，位置读成“人在柜台后”。
    drawAunty(p,281,78);
    isoFaceY(p,CY1,CX0,CX1,CZ0,CZ1,'#8d5736');
    isoFaceY(p,CY1,CX0,CX1,CZ0,CZ0+2,'#573422');
    isoFaceY(p,CY1,CX0,CX1,CZ1-2,CZ1,'#a66a42');
    for(let xx=CX0+6; xx<CX1; xx+=8) isoLine(p,xx,CY1,CZ0+2,xx,CY1,CZ1-2,'#704329',1);
    for(let xx=CX0+10; xx<CX1; xx+=24){
      const q=isoP(xx,CY1,CZ1-5);
      pDiamond(p,q[0],q[1],2,'#f2c95f');
    }
    isoLine(p,CX0,CY1,CZ1,CX1,CY1,CZ1,'#3b2419',1);
    // 扫码牌：白卡立在小锅旁，不压在阿姆和锅上
    p.box(298,105,13,13,'#fff8e3',P.ink,1,1);
    p.R(300,107,9,9,P.ink);
    const qr=['1010101','1101010','0011101','1110010','0101011','1011100','0110010'];
    for(let r=0;r<7;r++)for(let c=0;c<7;c++) if(qr[r][c]==='0') p.R(300+c,107+r,1,1,'#fff8e3');
    p.TB('扫码',296,118,17,8,24,P.redDark);
    // 台前地上一只接水桶和一块垫脚木，补生活气
    isoBox(p,22,40,8,25,2,8,'#98aaa1','#55726c','#435e59',P.ink);
    isoLine(p,23,8,8,39,8,8,'#c5d2ca',1);
    isoBox(p,38,56,-8,6,2,4,'#94704c','#684a31','#573e2b',P.ink);
  }

  // ---------- 餐区：圆桌 + 小胶凳 + 真坐着吃粉的人 ----------
  function drawIsoStool(p,cx,cy){
    p.el(cx+1,cy+7,7,3,'rgba(35,22,14,0.16)');
    p.R(cx-3,cy+3,2,5,P.ink); p.R(cx+2,cy+3,2,4,P.ink);
    p.R(cx-2,cy+4,1,3,'#8d8f80'); p.R(cx+2,cy+4,1,2,'#8d8f80');
    p.el(cx,cy+4,8,3,P.ink);
    p.el(cx,cy+2,7.5,2.6,'#bf3f37');
    p.el(cx-1,cy+1,5,1.6,'#e25f4e');
    p.R(cx-4,cy+1,4,1,'#f08d75');
    for(let dx=-3;dx<=3;dx+=3) p.R(cx+dx,cy+2,3,1,'#96302e');
  }
  function drawBowlAt(p,cx,cy,steamOn){
    p.el(cx+1,cy+2,6,2,'rgba(35,20,12,0.22)');
    p.el(cx,cy+1,6,2.6,P.ink);
    p.el(cx,cy,5.2,2.2,'#fff4df');
    p.el(cx,cy-.6,4.4,1.7,'#e0b37a');
    p.el(cx,cy-1,4.1,1.4,'#d48943');
    p.el(cx,cy-1.4,3.4,1,'#b96130');
    p.R(cx-3,cy-2,2,1,'#ecd16b'); p.R(cx-1,cy-2,1,1,'#3e2b21'); p.R(cx+1,cy-2,2,1,'#66a24e'); p.R(cx+2,cy-1,1,1,'#d24d37');
    p.R(cx-4,cy-1,3,1,'#fffaf0');
    p.pl(cx+4,cy-1,cx+10,cy-4,'#4a2e20',1);
    if(steamOn){ p.R(cx-1,cy-6,1,2,'#fff8e9'); p.R(cx+1,cy-9,2,2,'#fff8e9'); p.R(cx-2,cy-11,2,1,'#fff8e9'); }
  }
  function drawTableSet(p,cx,cy,people){
    p.el(cx+4,cy+9,23,9,'rgba(45,28,14,0.18)');
    const offs=people.length>1?[-22,5]:[-8];
    people.forEach((d,i)=>drawPerson(p,cx+offs[i],cy-28+(i?1:0),Object.assign({},d,{standing:false})));
    // pedestal
    p.R(cx-3,cy+2,6,15,P.ink); p.R(cx-2,cy+2,4,13,'#7b5735'); p.R(cx-2,cy+3,1,11,'#aa7948');
    p.el(cx,cy+15,9,3,P.ink); p.el(cx,cy+14,7,2,'#6e4b31');
    // round top
    p.el(cx+2,cy+4,19,8,P.ink);
    p.el(cx,cy+2,18,7.5,'#885535');
    p.el(cx,cy+.5,17.5,7,'#dfac75');
    p.el(cx-.5,cy-.5,16.5,5.8,'#ecc28b');
    p.R(cx-10,cy-1,7,1,'#d5a36c'); p.R(cx+3,cy+1,8,1,'#c89965'); p.R(cx-3,cy+2,5,1,'#b98957');
    // bowls
    const steamIdx=1;
    if(people.length>1){ drawBowlAt(p,cx-11,cy-1,false); drawBowlAt(p,cx+7,cy+1,true); }
    else { drawBowlAt(p,cx-7,cy-1,true); drawBowlAt(p,cx+7,cy,false); }
    // small dish of fried peanuts in center
    p.el(cx,cy+1,3.2,1.5,P.ink); p.el(cx,cy+.7,2.5,1.1,'#f4e5c4'); p.R(cx-1,cy,2,1,'#b7773e');
    // front empty stools
    drawIsoStool(p,cx-19,cy+7);
    drawIsoStool(p,cx+18,cy+8);
  }
  function drawIsoDiningAll(p){
    // 三桌：近门两桌+里侧一桌；全部沿 2:1 地格摆，人/桌/凳互相遮挡。
    drawTableSet(p,203,122,[
      {shirt:'#4f87a6',style:'cap',cap:'#eac057',hair:'#28201d'},
      {shirt:'#c26455',style:'bun',hair:'#3b2b25'}
    ]);
    drawTableSet(p,270,154,[
      {shirt:'#d5a74d',style:'cap',cap:'#476f7e',hair:'#30211c'},
      {shirt:'#6f9c6b',style:'long',hair:'#2f2524'}
    ]);
    drawTableSet(p,182,158,[
      {shirt:'#a34f43',style:'elder',hair:'#706a62'},
      {shirt:'#5e7e99',style:'cap',cap:'#ece0b9',hair:'#241b19'}
    ]);
    // 地上：落筷/纸巾/一只小板凳，避免地面空板
    p.R(151,175,9,2,'#f5edda'); p.R(153,176,5,1,'#d9c7a4'); p.pl(238,192,248,196,'#6a4a2d',1);
    p.pl(239,190,247,194,'#6a4a2d',1);
  }

  // ---------- 门外：一条接得上的南宁人行道（排队客流、榕树、电驴、路牌） ----------
  function drawQueue(p){
    const people=[
      {x:-56,shirt:'#4c83a7',style:'cap',cap:'#f0c24e',hair:'#28201e'},
      {x:-30,shirt:'#b54d42',style:'bun',hair:'#31221f'},
      {x:-4,shirt:'#689765',style:'elder',hair:'#6f6a61'},
      {x:22,shirt:'#d5a149',style:'cap',cap:'#405d6e',hair:'#2a201e'},
    ];
    people.forEach((d,i)=>{
      const sx=ISO_OX+d.x-128, sy=ISO_OY+(d.x+128)/2;
      p.el(sx,sy+1,9,3,'rgba(38,24,15,0.22)');
      drawPerson(p,sx-8,sy-32,Object.assign({},d,{standing:true}));
    });
    // 一条队头气泡：只用一句本地话，不把所有 NPC 都顶满气泡。
    p.box(58,106,50,18,'rgba(28,20,16,0.35)',null,0,0);
    p.box(56,104,50,18,P.cream,P.ink,1,2);
    p.R(59,106,44,1,'#fffdf5');
    p.TB('好香啊',56,104,50,18,24,P.redDark);
    p.R(68,122,3,2,P.ink); p.R(66,124,3,2,P.ink); p.R(65,126,2,1,P.ink);
  }
  function drawBanyanTree(p,bx,by){
    // 树池
    p.el(bx+2,by+5,29,10,P.ink);
    p.el(bx,by+3,28,9,'#858773');
    p.el(bx,by+1,24,7,'#5b5d4f');
    p.el(bx,by,16,4.2,'#473f33');
    for(let i=-2;i<=2;i++) p.R(bx-8+i*7,by-3,2,5,'#949682');
    // 根与主干
    p.pl(bx-1,by,bx-13,by+4,P.ink,5); p.pl(bx-1,by,bx-13,by+4,'#805636',2);
    p.pl(bx+1,by,bx+10,by+3,P.ink,4); p.pl(bx+1,by,bx+10,by+3,'#7b5234',2);
    p.pl(bx,by-1,bx-3,by-20,P.ink,9); p.pl(bx-3,by-20,bx-1,by-40,P.ink,8); p.pl(bx-1,by-40,bx-7,by-58,P.ink,7);
    p.pl(bx,by-2,bx-3,by-20,'#805433',6); p.pl(bx-3,by-20,bx-1,by-40,'#805433',5); p.pl(bx-1,by-40,bx-7,by-58,'#754c30',4);
    p.pl(bx-2,by-8,bx-4,by-22,'#a16f47',2); p.pl(bx-4,by-24,bx-2,by-38,'#a16f47',2);
    p.pl(bx-1,by-38,bx-20,by-52,P.ink,5); p.pl(bx-1,by-38,bx-20,by-52,'#7d5334',3);
    p.pl(bx-2,by-45,bx+20,by-58,P.ink,5); p.pl(bx-2,by-45,bx+20,by-58,'#815737',3);
    p.pl(bx-7,by-57,bx-21,by-65,P.ink,4); p.pl(bx-7,by-57,bx-21,by-65,'#7b5234',2);
    // 气根
    p.pl(bx-20,by-50,bx-23,by-33,'#65533b',1); p.pl(bx-12,by-52,bx-11,by-38,'#65533b',1);
    p.pl(bx+15,by-52,bx+17,by-35,'#65533b',1); p.pl(bx+9,by-48,bx+8,by-39,'#65533b',1);
    // 树冠：先剪影、再暗叶、中绿叶、亮叶，全部硬边、无渐变。
    p.el(bx-4,by-77,46,29,P.ink);
    p.el(bx-18,by-66,26,21,P.ink); p.el(bx+15,by-68,26,20,P.ink);
    p.el(bx-26,by-80,19,17,P.ink); p.el(bx+17,by-84,21,18,P.ink); p.el(bx-1,by-88,31,17,P.ink);
    p.el(bx-4,by-76,43,26,'#275c4d');
    p.el(bx-19,by-65,24,17,'#285e4f'); p.el(bx+15,by-67,23,16,'#245445'); p.el(bx-2,by-86,28,14,'#2e6755');
    const clusters=[[-17,-70,19,11,'#37765f'],[-2,-82,18,10,'#3c8067'],[17,-73,18,11,'#34735c'],[-30,-82,10,8,'#3f8268'],[7,-91,12,8,'#468d70'],[27,-85,11,8,'#3c7c63'],[-9,-60,14,7,'#3a7b61'],[15,-60,14,7,'#346e58']];
    clusters.forEach(([dx,dy,rx,ry,c])=>p.el(bx+dx,by+dy,rx,ry,c));
    const lights=[[-22,-82,8,5,'#62a47c'],[-2,-89,10,6,'#5f9f79'],[13,-79,8,5,'#579876'],[-31,-76,5,4,'#68aa81'],[7,-64,8,4,'#4f8c6c'],[24,-75,5,4,'#4d8c6b']];
    lights.forEach(([dx,dy,rx,ry,c])=>p.el(bx+dx,by+dy,rx,ry,c));
    const leaf=[[-48,-72],[-41,-84],[-32,-95],[-20,-101],[-7,-103],[8,-104],[21,-100],[34,-91],[43,-79],[47,-65],[38,-55],[24,-49],[-17,-48],[-24,-58],[-39,-62],[10,-70],[-28,-67],[30,-68],[-10,-94],[17,-92],[-38,-79]];
    leaf.forEach(([dx,dy],i)=>{
      p.R(bx+dx,by+dy,3,2,i%3===0?'#4f9171':'#397a62');
      if(i%4===0) p.R(bx+dx+1,by+dy-1,1,1,'#7eb78d');
    });
    [[-26,-73],[15,-92],[31,-68]].forEach(([dx,dy],i)=>{p.R(bx+dx,by+dy,2,2,i===1?'#f3c760':'#d7a64c');});
  }
  function drawScooter(p,x,y){
    p.el(x+1,y+3,25,5,'rgba(25,25,20,0.23)');
    [[-13,0],[15,0]].forEach(([dx])=>{
      p.el(x+dx,y-4,8,8,P.ink);
      p.el(x+dx,y-4,5.5,5.5,'#d2d5c7');
      p.el(x+dx,y-4,2.5,2.5,P.ink);
      p.R(x+dx-1,y-5,2,1,'#f4f1df');
    });
    p.el(x-15,y-12,9,5,'#254e4b');
    p.R(x-24,y-16,19,6,P.ink); p.R(x-23,y-15,17,4,'#2f7770'); p.R(x-21,y-15,10,1,'#58a298'); p.R(x-23,y-11,18,1,'#235751');
    p.R(x-21,y-20,16,5,P.ink); p.R(x-20,y-19,14,3,'#6b4530'); p.R(x-18,y-19,8,1,'#9b6b49');
    p.R(x-7,y-11,18,4,P.ink); p.R(x-6,y-10,16,2,'#b8b7a8'); p.R(x-4,y-10,10,1,'#e1dfcf');
    p.pl(x+9,y-9,x+14,y-20,P.ink,5); p.pl(x+9,y-9,x+14,y-20,'#2f7770',3); p.R(x+11,y-19,5,2,'#58a298');
    p.pl(x+13,y-20,x+11,y-29,P.ink,3); p.pl(x+13,y-20,x+11,y-29,'#b5c0b7',1);
    p.R(x+4,y-30,13,2,P.ink); p.R(x+5,y-29,10,1,'#778f88');
    p.el(x+15,y-22,2,2,'#f5d16e'); p.R(x+15,y-23,1,1,'#fff5c2');
    p.R(x+14,y-26,12,1,P.ink); p.R(x+15,y-25,10,7,P.ink); p.R(x+16,y-24,8,5,'#96744a');
    for(let i=0;i<4;i++) p.R(x+16+i*2,y-24,1,5,'#c39c68');
    for(let i=0;i<5;i++) p.R(x+16+i*2,y-27-(i%2),2,2,i%2?'#7ca66b':'#c64a4b');
    p.R(x-25,y-14,2,3,'#cf4c3f');
    p.pl(x+10,y-29,x+7,y-34,P.ink,1); p.R(x+5,y-36,4,3,'#8fa7a0'); p.R(x+6,y-36,2,1,'#dfe9e3');
  }
  function drawStreetPole(p){
    // 左边路牌：「共和路」是南宁老城真实街道名，和“壮锦纹/锅气”一样只占小面积。
    p.el(30,188,9,3,'rgba(35,26,18,0.25)');
    p.R(30,103,4,86,P.ink); p.R(31,104,2,84,'#7e9089'); p.R(31,104,1,84,'#b4c1b7');
    p.box(4,94,50,18,'#1e4e59',P.ink,1,2);
    p.R(7,96,44,1,'#3b777a'); p.R(7,108,44,1,'#143943');
    p.TB('共和路',4,94,50,18,24,P.cream);
    p.R(47,112,3,4,'#16414c'); p.R(9,112,4,3,P.ink);
    p.R(29,120,6,3,P.ink); p.R(29,131,6,2,P.ink);
    // 地上一点黄色盲道砖边，和路牌一起把左缘接回人行道。
    for(let i=0;i<4;i++){ p.R(8,177+i*5,9,2,'#d5b35c'); p.R(10,178+i*5,2,1,'#f0cd74'); p.R(14,179+i*5,2,1,'#b89342'); }
  }
  function drawForegroundBits(p){
    // 地砖缝里的小草、落花、几枚汤渍，全部压在画布下沿内侧，不出框。
    [[42,208,'#6b956c'],[48,212,'#85b27c'],[364,250,'#739f73'],[370,252,'#8fbc84'],[454,208,'#d36955'],[472,186,'#e2a54d'],[79,196,'#d8c36f'],[392,208,'#e3c77a']].forEach(([x,y,c],i)=>{
      p.R(x,y,2,2,c); p.R(x+1,y-1,1,2,c); if(i%3===0) p.R(x+3,y,1,1,'#d7d7b8');
    });
  }

  function drawShopBase(p){
    drawIsoBackdrop(p);
    drawAdjacentQilou(p);
    drawUpperQilou(p);
    drawIsoFloor(p);
    drawIsoWalls(p);
    drawWallShelfDecor(p);
    drawIsoKitchen(p);
    drawIsoDiningAll(p);
    drawQueue(p);
    drawBanyanTree(p,402,232);
    drawScooter(p,450,246);
    drawStreetPole(p);
    drawForegroundBits(p);
  }
  function drawEveningLights(p){
    // 新斜俯场景的夜灯：只沿新地格落光，不在旧窗旧坐标上乱贴。
    const pool=(x,y,z,rx,ry,c)=>{ const q=isoP(x,y,z); p.el(q[0],q[1],rx,ry,c); };
    pool(-22,34,FLOOR_Z,35,13,'rgba(255,206,94,0.11)');
    pool(34,60,FLOOR_Z,30,12,'rgba(255,206,94,0.09)');
    pool(36,122,0,28,10,'rgba(255,206,94,0.10)');
    // 二层还亮着的几扇窗：透出暖光，但不把整面立面点亮。
    [-53,-15,23,61].forEach((c,i)=>{
      isoFaceY(p,RY0,c-9,c+9,49,64,i%2===0?'rgba(255,205,94,0.44)':'rgba(255,215,120,0.32)');
      for(let z=52; z<64; z+=6) isoFaceY(p,RY0,c-9,c+9,z,z+1,'rgba(106,70,42,0.34)');
    });
    [-12,28,68].forEach((c,i)=>{
      isoFaceX(p,RX0,c-9,c+9,49,64,i%2===1?'rgba(255,205,94,0.40)':'rgba(255,215,120,0.28)');
      for(let z=52; z<64; z+=6) isoFaceX(p,RX0,c-9,c+9,z,z+1,'rgba(106,70,42,0.32)');
    });
    // 檐下四盏灯笼的柔光（灯体本身在 drawUpperQilou 已画）。
    [[326,118],[346,128],[367,139],[184,63]].forEach(([x,y])=>p.el(x,y,16,12,'rgba(255,201,92,0.12)'));
    // 桌面与锅边的暖光点。
    [[274,95],[234,74],[150,119],[217,152],[129,156]].forEach(([x,y])=>p.R(x-4,y,8,2,'rgba(255,224,132,0.16)'));
    // 街面萤火/尘点
    [[50,132],[72,181],[120,168],[458,190],[384,200],[326,226]].forEach(([x,y])=>p.R(x,y,2,2,'#ffd678'));
  }

  // ---------- card art ----------
  function drawCardArt(p,idx,x,y,w,h,d){
    p.box(x,y,w,h,d.tint,P.ink,1,1);
    // subtle pixel clouds / pattern
    p.R(x+8,y+6,12,1,d.tintD); p.R(x+6,y+8,16,1,d.tintD); p.R(x+w-34,y+23,12,1,d.tintD); p.R(x+w-38,y+25,18,1,d.tintD);
    p.R(x+5,y+h-8,10,1,d.tintD); p.R(x+w-44,y+6,8,1,d.tintD);
    if(idx===0){
      p.R(x+10,y+28,w-20,3,d.tintD);
      const sx=x+39, sy=y+5;
      p.box(sx-3,sy+1,56,5,P.red,P.ink,1,0);
      for(let i=0;i<7;i++) if(i%2===0) p.R(sx-2+i*8,sy+2,5,1,'#fff1c9');
      p.box(sx,y+6,50,24,'#f7e5ba',P.ink,1,0);
      p.R(sx+3,y+8,16,5,P.redDark); p.T('老友',sx+11,y+7,24,P.cream,{align:'center'});
      p.box(sx+5,y+16,15,13,'#9a623f',P.ink,1,0); p.R(sx+7,y+18,11,10,'#c48c59'); p.R(sx+12,y+22,1,4,P.ink);
      p.box(sx+23,y+16,22,9,'#3e2a1e',P.ink,1,0); p.R(sx+25,y+18,18,5,'#d6e7d4'); p.el(sx+34,y+21,5,2,P.redDark); p.R(sx+32,y+19,2,1,P.yellow); p.R(sx+36,y+20,2,1,P.green);
      p.R(sx+30,y+12,2,2,'#fff9e9'); p.R(sx+34,y+10,2,2,'#fff9e9'); p.R(sx+32,y+8,2,1,'#f5ead3');
      p.R(sx+31,y+30,6,1,'#8f6f4c'); p.R(sx+41,y+30,4,1,'#8f6f4c');
    } else if(idx===1){
      p.R(x+26,y+29,w-52,2,d.tintD); p.R(x+33,y+28,60,1,'#8f6f4c');
      // clay jar with red cloth lid
      p.R(x+46,y+10,34,21,P.ink); p.R(x+50,y+7,26,4,P.red); p.R(x+52,y+5,22,3,'#f1d69b');
      p.R(x+48,y+12,30,17,'#e5eee0'); p.R(x+51,y+14,24,13,'#e7c35c'); p.R(x+51,y+14,2,13,'#fff5cf'); p.R(x+74,y+14,1,13,'#9db6a8');
      for(let i=0;i<10;i++){ const px=x+54+((i*7)%21), py=y+15+((i*5)%11); p.R(px,py,2,4,'#f6df86'); p.R(px+2,py+1,1,2,'#a87525'); }
      const bubbles=[[x+58,y+22,2],[x+68,y+17,2],[x+64,y+25,1],[x+72,y+23,1],[x+55,y+15,1]];
      bubbles.forEach(([bx,by,r])=>p.el(bx,by,r+1,r+1,'#fffce9'));
      p.R(x+50,y+18,1,1,'#ffffff'); p.R(x+56,y+27,1,1,'#fffce9'); p.T('泡',x+75,y+7,24,P.redDark,{align:'center'});
    } else {
      p.R(x+18,y+29,w-36,2,d.tintD);
      // back basket
      p.box(x+36,y+10,34,16,'#a96f3f',P.ink,1,1);
      for(let i=0;i<4;i++){ p.R(x+40+i*7,y+13,1,10,'#7d4d2b'); p.R(x+39,y+16+i*3,28,1,'#d49a5d'); }
      p.el(x+45,y+9,7,3,'#5fa34f'); p.R(x+51,y+7,3,2,P.greenL); p.R(x+58,y+8,5,2,P.orange); p.R(x+62,y+7,2,1,'#ffe28a');
      p.pl(x+39,y+10,x+46,y+4,P.ink,1); p.pl(x+46,y+4,x+55,y+4,P.ink,1); p.pl(x+55,y+4,x+65,y+10,P.ink,1);
      // front basket
      p.box(x+76,y+13,36,15,'#bd8049',P.ink,1,1);
      for(let i=0;i<4;i++){ p.R(x+80+i*8,y+16,1,9,'#8b5a32'); p.R(x+79,y+19+i*3,30,1,'#e3af6d'); }
      p.R(x+82,y+9,5,5,'#e8bf50'); p.R(x+88,y+8,4,6,'#f3d677'); p.R(x+94,y+10,7,4,'#dcae43'); p.R(x+100,y+9,3,5,'#f4d884');
      p.R(x+85,y+15,11,1,'#c74532'); p.R(x+88,y+14,2,2,'#e46c4d'); p.R(x+101,y+14,2,2,'#6fa34f');
      p.pl(x+80,y+13,x+87,y+7,P.ink,1); p.pl(x+87,y+7,x+96,y+7,P.ink,1); p.pl(x+96,y+7,x+110,y+13,P.ink,1);
    }
  }
  /** 真实牌文案可能比样张小字长：只截断显示，不改真实牌数据，也不让字爬出卡框。 */
  function fittedLines(p,str,maxW,size,maxLines){
    const all=p.wrap(String(str??''),size,maxW);
    if(all.length<=maxLines) return all;
    const out=all.slice(0,maxLines);
    let last=out[maxLines-1]||'';
    while(last.length>1 && p.M(last+'…',size)>maxW) last=last.slice(0,-1);
    out[maxLines-1]=last+'…';
    return out;
  }
  function drawFitted(p,str,x,y,maxW,size,lineH,color,opt={},maxLines=1){
    const lines=fittedLines(p,str,maxW,size,maxLines);
    // 大数字/牌名是 17 格高的字框（24px 像素字实际墨高约 22px）；正文字号的行距同时就是字框。
    // 不能拿正文的行距 9 去套 48 号字，那会把合法的大字误判成纵向溢出。
    const boxH=size>=48?17:lineH;
    lines.forEach((ln,i)=>p.TB(ln,x,y+i*lineH,maxW,boxH,size,color,Object.assign({},opt,{align:'left'})));
    return lines;
  }
  function drawCard(p,idx,x,baseY,w,h,selected){
    const d=CARD_DATA[idx];
    if(!d) return;
    const y=baseY-(selected?4:0);
    p.R(x+3,y+4,w,h,'#24150f');
    if(selected){
      p.box(x,y,w,h,P.yellow,P.ink,1,2);
      p.box(x+3,y+3,w-6,h-6,d.fill,null,0,1);
    } else {
      p.box(x,y,w,h,d.fill,P.ink,1,2);
    }
    // header band (inside border)
    p.R(x+4,y+3,w-8,12,d.head);
    p.R(x+5,y+3,w-10,1,'#ffffff');
    p.R(x+5,y+14,w-10,1,'#00000030');
    // badge
    p.box(x+5,y+3,10,10,P.cream,P.ink,1,1);
    p.TB(String(idx+1),x+5,y+3,10,10,24,d.head,{bold:true});
    p.TB(d.category,x+18,y+3,w-23,12,24,P.cream,{align:'left'});
    // art
    drawCardArt(p,idx,x+5,y+17,w-10,30,d);
    // title
    drawFitted(p,d.title,x+5,y+48,w-10,48,9,P.ink,{},1);
    // body
    drawFitted(p,d.body,x+5,y+67,w-10,24,9.2,'#5a4533',{},2);
    // stat boxes
    const oneBox=d.boxes.length===1;
    const bw=oneBox?w-10:(w-10-4)/2, bx1=x+5, bx2=x+5+bw+4;
    d.boxes.forEach((b,i)=>{
      const bx=oneBox?bx1:(i===0?bx1:bx2), by=y+88;
      p.box(bx,by,bw,27,'#fff7dd','#d1b173',1,1);
      p.R(bx+2,by+1,bw-4,1,'#fffefa');
      drawFitted(p,b[0],bx+3,by+3,bw-6,24,10,'#836542',{},1);
      drawFitted(p,b[1],bx+3,by+14,bw-6,24,10,P.ink,{},1);
    });
    // quote
    p.R(x+5,y+118,2,8,d.accent);
    p.TB(d.whyLabel||'阿莫说',x+10,y+116,w-15,10,24,d.accent,{align:'left'});
    drawFitted(p,d.quote,x+5,y+127,w-10,24,9.2,'#3d2a1d',{},2);
    // footer
    p.dotted(x+5,x+w-5,y+147,'#c2a46d',3,1);
    drawFitted(p,d.foot,x+5,y+149,w-10,24,10,d.accent,{},1);
    p.TB(d.no,x+5,y+149,w-10,13,24,'#806a4d',{align:'right'});
  }

  // ---------- screen 01: select ----------
  let selected=0;
  let selectZones=[];
  function drawSelect(p,opt={}){
    p.reset(); selectZones=[];
    const count=Math.max(1,Math.min(3,CARD_DATA.length));
    if(Number.isInteger(opt.selected)) selected=Math.max(0,Math.min(count-1,opt.selected));
    if(opt.meta) SELECT_META={...SELECT_META,...opt.meta};
    drawShopBase(p);
    // dim the shop behind the opening menu
    p.R(0,34,480,230,'rgba(24,14,10,0.60)');
    p.R(0,34,480,34,'#1b100c');
    p.R(0,67,480,1,'#4a2b1c');
    // title
    p.TB('老友，今天怎么卖？',0,35,480,18,48,P.cream,{bold:true,outline:6,outlineColor:P.ink,shadow:{dx:3,dy:3,color:'#7e2430'}});
    const lead=count>=3?'三张牌，挑一张。锅气照旧，先定今天的卖法。':count===2?'今天两张牌，挑一张。锅气照旧，先定今天的卖法。':'今天只递一张牌。锅气照旧，先把今天卖顺。';
    p.TB(lead,0,51.5,480,11,24,'#fff0cf',{outline:4,outlineColor:P.ink});
    // wooden tray
    p.R(14,70,460,178,'#1b0f0b');
    p.box(10,66,460,178,'#4a2b1b',P.ink,2,3);
    p.R(15,71,450,1,'#74482f'); p.R(15,72,450,1,'#3d2418');
    p.R(17,236,446,1,'#3d2418');
    // 选牌桌也收在同一套壮锦边饰里：只做两条压边，牌面仍留给插画、数字和正文。
    brocadeBand(p,15,67,450,5,'#6e2630','#f5c84d','#d79a3e');
    brocadeBand(p,15,238,450,5,'#6e2630','#f5c84d','#d79a3e');
    // rivets
    const rivet=(x,y)=>{ p.R(x,y,3,3,P.ink); p.R(x,y,2,2,'#c99154'); };
    rivet(16,72); rivet(461,72); rivet(16,233); rivet(461,233);
    // cards
    const xs=[21,171,321], baseY=73, cw=138, ch=166;
    for(let i=0;i<count;i++){
      drawCard(p,i,xs[i],baseY,cw,ch,i===selected);
      const yy=baseY-(i===selected?4:0);
      selectZones.push({type:'card',idx:i,x:xs[i]*U,y:yy*U,w:cw*U,h:ch*U});
    }
    // bottom action bar
    p.R(0,244,480,56,'#3b2318'); p.R(0,244,480,3,P.ink); p.R(0,247,480,1,'#7e5133'); p.R(0,296,480,4,'#20130d');
    for(let x=24;x<460;x+=91){ p.R(x,254,20,1,'#513222'); }
    p.TB('← 回晨报',18,252,110,12,24,'#f2d8a5',{align:'left'});
    p.TB('Enter 开张',18,266,110,12,24,'#cfac77',{align:'left'});
    // small button
    p.box(160,254,86,34,'#f3dfb3',P.ink,1,1); p.R(164,257,78,2,'#fff4d8'); p.R(164,283,78,2,'#c5a36d');
    p.TB('牌库一览',160,254,86,34,24,P.ink,{});
    selectZones.push({type:'deck',x:160*U,y:254*U,w:86*U,h:34*U});
    // big primary button
    p.box(258,251,204,42,P.red,P.ink,1,2); p.R(264,255,192,3,P.redBright); p.R(262,285,196,5,P.redDark);
    p.R(265,258,2,26,P.cream); p.R(451,258,2,26,'#8f2a20');
    p.TB('就按这张卖 →',258,251,204,42,48,P.cream,{shadow:{dx:2,dy:2,color:'#6f1d16'}});
    selectZones.push({type:'open',x:258*U,y:251*U,w:204*U,h:42*U});
    // HUD 一样只读真实值：卡牌阶段通常今日已卖 0，但若从读档回到选牌幕也不编造。
    drawTopHud(p,{
      time:`第 ${SELECT_META.day} 天 · ${SELECT_META.time}`,
      status:'开市前',statusBg:'#8a5a1f',statusDot:P.yellow,
      served:`${Math.max(0,Math.round(SELECT_META.served))} 碗`,
      income:`¥${Math.max(0,Math.round(SELECT_META.revenue))}`,
    });
  }

  // ---------- screen 02: live shop ----------
  function drawLive(p,opt={}){
    p.reset(); drawShopBase(p);
    if(opt.chrome===false) return;
    drawTopHud(p,{time:'第 1 天 · 07:35',status:'营业中',statusBg:'#315f3c',statusDot:P.greenL,served:'43 碗',income:'¥465'});
    drawBottomHud(p,{a1:'午市正热',a2:'还有 3 桌在吃'});
  }

  // ---------- screen 03: cook ----------
  function drawCook(p){
    p.reset();
    // warm red cloth side panels with big 友 watermark
    p.R(0,34,480,230,'#a43126');
    for(let y=46;y<258;y+=56){
      p.T('友',36,y,48,'#b84435',{align:'center'});
      p.T('友',444,y,48,'#b84435',{align:'center'});
    }
    for(let y=52;y<252;y+=30){ pDiamond(p,10,y,4,'#e6ac45'); pDiamond(p,470,y+12,4,'#e6ac45'); p.R(10,y,1,1,'#fff0a6'); p.R(470,y+12,1,1,'#fff0a6'); }
    // center cooking bay
    p.R(78,34,324,230,'#f2ddb2');
    p.R(78,34,324,6,'#fbf0d0'); p.R(78,34,324,1,P.ink);
    // subtle wall bands
    for(let y=74;y<212;y+=22) p.R(84,y,312,1,'#e6cb9c');
    // vertical wooden posts
    p.box(72,34,12,230,P.wood,P.ink,1,0); p.R(75,36,2,226,P.woodH); p.R(73,36,1,226,'#dca563');
    p.box(396,34,12,230,P.wood,P.ink,1,0); p.R(399,36,2,226,P.woodH); p.R(397,36,1,226,'#dca563');
    // red side strips at edges
    p.R(0,34,3,230,P.yellow); p.R(477,34,3,230,P.yellow); p.R(0,34,1,230,P.ink); p.R(479,34,1,230,P.ink);
    // top step strip
    p.R(96,40,288,28,'#3a2116'); p.box(94,38,292,28,P.paper,P.ink,1,1);
    p.R(97,41,286,1,'#fff8df'); p.dotted(100,380,63,'#c6a56e',4,2);
    p.TB('第二步 · 爆香',102,38,160,28,48,P.redDark,{align:'left'});
    p.TB('火候',272,38,22,28,24,'#5f4631',{align:'left'});
    for(let i=0;i<5;i++){
      const bx=298+i*16, by=46;
      p.box(bx,by,12,10,i<3?(i===0?'#ff7a3c':i===1?'#ffa73f':P.yellow):'#6a4a36',P.ink,1,1);
      if(i<3){ p.R(bx+4,by+2,3,5,P.cream); p.R(bx+3,by+5,5,1,P.cream); }
    }
    // wok handles (behind wok)
    p.box(78,136,24,10,'#4a2c1c',P.ink,1,1); p.box(96,138,8,4,'#1b100c',null,0,0);
    p.box(378,136,24,10,'#4a2c1c',P.ink,1,1); p.box(378,138,8,4,'#1b100c',null,0,0);
    // flames under wok
    flame(p,118,194,1.3,P.orange,P.yellow); flame(p,143,199,1.1,P.redBright,P.orange); flame(p,345,196,1.2,P.orange,P.yellow); flame(p,366,189,1.1,P.redBright,P.orange);
    // wok
    p.el(244,151,145,58,'rgba(40,20,12,0.20)');
    p.el(240,147,145,58,'#1b110d');
    p.el(240,145,138,52,'#5c3421');
    p.el(240,143,131,48,'#24150f');
    p.el(240,148,125,43,'#3a2017');
    // rim highlight arc
    for(let a=Math.PI*1.06;a<Math.PI*1.94;a+=0.055){
      const x=240+Math.cos(a)*138, y=145+Math.sin(a)*52;
      p.R(x,y,2,1,'#8b5a39');
      if(a<Math.PI*1.6) p.R(x+1,y-1,1,1,'#d7985c');
    }
    // inner ring highlight
    for(let a=Math.PI*1.12;a<Math.PI*1.86;a+=0.08){
      const x=240+Math.cos(a)*118, y=146+Math.sin(a)*37;
      p.R(x,y,2,1,'#6d412d');
    }
    // ingredients: bamboo strips, beans, chili, garlic, scallion
    const dirs=[[-18,-8],[-8,-13],[3,-11],[13,-7],[-24,-1],[-13,-3],[-2,-5],[8,-2],[17,1],[-19,6],[-8,5],[4,4],[15,8],[25,6],[28,-2],[-27,8]];
    dirs.forEach(([dx,dy],i)=>{
      const len=7+(i%4)*2, x=240+dx*2, y=145+dy*1.35;
      p.pl(x,y,x+len*0.62,y+len*0.31,'#7d5322',2);
      p.pl(x,y,x+len*0.62,y+len*0.31,'#f1cf6c',1);
      if(i%3===0) p.R(x+2,y-1,2,1,'#ffe99a');
    });
    // black beans
    const beans=[[-7,17],[3,13],[12,20],[24,15],[33,24],[-17,24],[9,26],[18,30],[-3,30],[28,33],[-21,31],[14,35],[-8,36],[2,23]];
    beans.forEach(([bx,by],i)=>{
      const x=240+bx*2.05, y=148+by*0.95;
      p.el(x+1,y+1,3,2,'#170e0b'); p.el(x,y,3,2,'#35211a'); p.R(x-1,y-1,2,1,'#7a5033');
    });
    // chili rings
    const chilis=[[-2,9],[18,12],[30,8],[6,18],[-14,10],[21,27],[-9,29],[9,4]];
    chilis.forEach(([dx,dy],i)=>{
      const x=240+dx*2.2, y=147+dy*0.95;
      p.el(x+1,y+1,6,4,'#4b1c14'); p.el(x,y,6,3,'#d1482d'); p.el(x,y-1,4,2,'#f06a3e'); p.el(x,y-1,2,1,'#ffd078');
      if(i%2===0) p.R(x+1,y-2,2,1,'#ffe9a0');
    });
    // garlic bits
    const garlic=[[-6,19],[5,20],[14,18],[23,21],[-12,22],[1,26],[29,27],[-23,25],[11,28]];
    garlic.forEach(([dx,dy],i)=>{ const x=240+dx*2.1, y=147+dy*0.95; p.R(x,y,3,2,'#fff2c4'); p.R(x+1,y-1,2,1,'#ffe08a'); });
    // scallions
    const greens=[[-12,8],[-5,7],[0,5],[9,7],[15,4],[24,10],[30,12],[-18,14],[7,15],[20,22],[-6,24],[13,26],[-15,32],[4,32]];
    greens.forEach(([dx,dy],i)=>{ const x=240+dx*2.05, y=147+dy*0.95; p.R(x,y,2,2,i%2?'#4e8f42':'#77bd55'); if(i%3===0) p.R(x+2,y+1,1,2,'#b6e07f'); });
    // steam clouds
    steam(p,178,82,0.75); steam(p,236,76,0.85); steam(p,296,79,0.72);
    p.R(211,70,8,2,'#fff9e9'); p.R(267,68,10,2,'#fff9e9'); p.R(326,75,7,2,'#fff9e9');
    // ingredient tray strip
    const items=[['酸笋','×3','#e8c44f',true],['豆豉','×2','#4a3224',false],['蒜米','×1','#fff0bd',false],['辣椒','×2','#d24b31',false]];
    items.forEach((it,i)=>{
      const x=48+i*72, y=215;
      if(it[3]){ p.box(x-2,y-2,68,38,P.yellow,P.ink,1,2); p.box(x,y,64,34,P.paper,P.ink,1,1); }
      else { p.box(x,y,64,34,P.paper,P.ink,1,1); p.R(x+2,y+2,60,1,'#fff6da'); }
      // little ingredient icon
      if(i===0){ p.R(x+6,y+8,4,13,'#e8c44f'); p.R(x+8,y+6,4,15,'#f4d97c'); p.R(x+10,y+9,3,11,'#d39e34'); p.R(x+7,y+12,1,7,'#fff0a9'); }
      if(i===1){ p.el(x+11,y+14,2,2,'#3a2318'); p.el(x+16,y+10,2,2,'#2c1912'); p.el(x+16,y+20,2,2,'#3a2318'); p.R(x+9,y+21,4,2,'#6d4529'); }
      if(i===2){ p.R(x+7,y+12,4,8,'#fff2c4'); p.R(x+12,y+8,4,10,'#ffe08a'); p.R(x+16,y+15,8,2,'#fff2c4'); p.R(x+18,y+13,5,5,'#f4d98a'); }
      if(i===3){ p.el(x+12,y+15,5,4,'#d24b31'); p.el(x+12,y+14,3,2,'#ffb36a'); p.R(x+10,y+7,2,4,'#4d8c43'); }
      p.TB(it[0],x+23,y+7,37,11,24,P.ink,{align:'left',bold:true});
      p.TB(it[1],x+23,y+18,37,11,24,P.ink,{align:'left'});
    });
    // primary action
    p.box(348,215,86,34,P.red,P.ink,1,2); p.R(352,218,78,2,P.redBright); p.R(352,244,78,2,P.redDark);
    p.TB('下料 →',348,215,86,34,48,P.cream);
    // top bar
    p.R(0,0,480,34,'#3e261a'); p.R(0,0,480,2,'#8f5d39'); p.R(0,32,480,2,P.ink); p.R(0,11,480,1,'#482d1f'); p.R(0,22,480,1,'#482d1f');
    p.box(8,4,80,26,P.paper,P.ink,1,1); p.R(12,7,72,1,'#fff7dd');
    p.TB('← 回店',8,4,80,26,24,P.ink,{bold:true});
    p.TB('灶台手操',185,4,110,26,48,P.cream,{shadow:{dx:2,dy:2,color:'#6e1e16'}});
    p.TB('第 1 天 · 午市',354,4,116,26,24,'#f5d9a6',{align:'right'});
    // bottom hint bar
    p.R(0,264,480,36,P.paper); p.R(0,264,480,3,P.ink); p.R(0,267,480,1,'#fff5d2'); p.R(0,296,480,4,'#caa870');
    brocadeBand(p,72,259,336,5,'#6e2630','#f5c84d','#d79a3e');
    brocadeBand(p,0,294,480,3,'#6e2630','#f5c84d','#d79a3e');
    p.R(16,280,4,4,P.ink); p.R(17,281,2,2,P.orange);
    p.TB('火候正好',25,264,36,36,24,P.redDark,{align:'left',bold:true});
    p.TB('别炒糊，下料看准时机',96,264,210,36,24,'#5d4630',{align:'left'});
    p.TB('点配料下锅 →',300,264,165,36,24,P.greenDark,{align:'right',bold:true});
  }

  // ---------- screen 04: evening ----------
  function drawEvening(p,opt={}){
    p.reset();
    if(opt.view) EVENING_VIEW={...EVENING_VIEW,...opt.view};
    const v=EVENING_VIEW;
    drawShopBase(p);
    // evening tint over the shop scene only
    p.R(0,34,480,230,'rgba(17,20,55,0.36)');
    drawEveningLights(p);
    // wider dim for the modal
    p.R(0,34,480,230,'rgba(10,10,24,0.30)');
    drawTopHud(p,{
      time:`第 ${v.day} 天 · 20:40`,status:'收市中',statusBg:'#8a4f1f',statusDot:P.yellow,
      served:`${Math.max(0,Math.round(v.served))} 碗`,income:`¥${Math.max(0,Math.round(v.revenue))}`,
    });
    // report paper
    p.R(124,54,244,202,'#1a100c');
    p.box(118,48,244,202,P.paper,P.ink,2,3);
    brocadeBand(p,123,50,234,4,'#6e2630','#f5c84d','#d79a3e');
    brocadeBand(p,123,244,234,4,'#6e2630','#f5c84d','#d79a3e');
    p.R(123,53,234,1,'#fff8df'); p.dotted(132,348,242,'#d0ad76',4,2);
    // paper speckles
    const sp=[[128,68],[135,118],[342,142],[329,96],[139,212],[335,208],[145,132],[326,180],[132,190],[344,82]];
    sp.forEach(([x,y])=>p.R(x,y,1,1,'#e2c58f'));
    // header
    p.TB('老友粉店 · 共和路',125,54,230,11,24,'#6c4b2f');
    p.TB('今日晚报',128,63,224,18,48,P.redDark,{shadow:{dx:3,dy:3,color:'#d3af76'}});
    drawBronzeSun(p,333,73,8);
    p.TB(`第 ${v.day} 天 · 收市大吉`,128,82,224,11,24,'#745233');
    p.dotted(134,346,94,'#9d7b4e',4,2);
    // top dish（只显示调用方确认过的真实头牌碗数；没有就写“碗数未记”，不放 0 冒充）
    p.TB('卖得最好',136,99,100,10,24,P.greenDark,{align:'left'});
    drawFitted(p,v.topDish,136,108,104,48,10,P.ink,{},1);
    const countText=v.topDishCount===null||v.topDishCount===undefined?'碗数未记':`${Math.max(0,Math.round(v.topDishCount))} 碗`;
    drawFitted(p,countText,246,108,74,48,10,P.redDark,{},1);
    // bowl icon
    p.el(328,120,12,4,P.ink); p.el(328,119,11,3,P.white); p.el(328,117,8,3,'#c76033');
    p.R(321,118,3,1,'#e7bd53'); p.R(327,117,3,1,'#3a2218'); p.R(331,118,2,1,P.greenL);
    p.pl(334,110,343,119,'#3a2215',1); p.pl(332,110,341,119,'#3a2215',1);
    p.R(323,104,3,2,'#fff9e9'); p.R(330,101,4,2,'#fff9e9'); p.R(326,98,3,1,'#f6e8cc');
    p.dotted(134,346,132,'#bd9a63',4,2);
    // revenue row
    p.TB('今日进账',136,139,110,10,24,'#705033',{align:'left'});
    drawFitted(p,`¥${Math.max(0,Math.round(v.revenue))}`,136,148,120,48,10,P.redDark,{},1);
    p.TB('卖出',282,139,70,10,24,'#705033',{align:'left'});
    drawFitted(p,`${Math.max(0,Math.round(v.served))} 碗`,282,148,70,48,10,P.ink,{},1);
    p.dotted(134,346,172,'#bd9a63',4,2);
    // quote
    p.R(136,177,2,8,P.redDark);
    p.TB('阿莫说',141,176,80,10,24,P.redDark,{align:'left'});
    drawFitted(p,v.quote,147,186.5,198,24,10,'#3d2a1c',{},2);
    // buttons
    if(v.canPoster){
      p.box(134,214,101,27,'#f1d9a4',P.ink,1,2); p.R(138,217,93,2,'#fff4d8'); p.R(138,237,93,2,'#c6a46b');
      p.TB('存一张小报',134,214,101,27,24,P.ink,{});
    }
    p.box(241,213,105,29,P.red,P.ink,1,2); p.R(245,216,97,2,P.redBright); p.R(245,238,97,2,P.redDark);
    p.TB('明天见 →',241,213,105,29,48,P.cream,{shadow:{dx:2,dy:2,color:'#6f1d16'}});
    // bottom bar
    p.R(0,264,480,36,P.paper); p.R(0,264,480,3,P.ink); p.R(0,267,480,1,'#fff5d2'); p.R(0,296,480,4,'#caa870');
    brocadeBand(p,0,294,480,3,'#6e2630','#f5c84d','#d79a3e');
    p.R(16,280,4,4,P.ink); p.R(17,281,2,2,P.orange);
    p.TB(v.statusText,25,264,250,36,24,P.greenDark,{align:'left'});
  }

  // ---------- screen 04: deck library (V6 样板落地的 daily 牌库页) ----------
  // 只画真实 CARDS + cardAvailable/cardLockText 的数据；可打的牌显示“赌什么”，
  // 打不了的牌压成灰纸并写出原因。画布不接收点击，返回按钮仍由原 DOM 热区承担。
  function drawDeckLibrary(p,opt={}){
    p.reset();
    if(Array.isArray(opt.rows)) DECK_ROWS=opt.rows.slice(0,12);
    if(opt.meta&&typeof opt.meta==='object') DECK_META={...DECK_META,...opt.meta};
    const rows=(Array.isArray(DECK_ROWS)?DECK_ROWS:[]).slice(0,12);
    const m=DECK_META;
    const total=rows.length;
    const playable=rows.filter(r=>r&&r.available).length;
    drawShopBase(p);
    p.R(0,34,480,230,'rgba(12,18,24,0.78)');
    drawTopHud(p,{
      time:`第 ${Math.max(1,Math.round(Number(m.day)||1))} 天 · ${m.time||'06:30'}`,
      status:'开市前',statusBg:'#8a5a1f',statusDot:P.yellow,
      served:`${Math.max(0,Math.round(Number(m.served)||0))} 碗`,
      income:`¥${Math.max(0,Math.round(Number(m.revenue)||0))}`,
    });
    // 一张米纸账页压在店景上；三列四行就是 V6 牌库样张的排法。
    p.R(15,42,456,220,'rgba(8,6,5,0.38)');
    p.box(12,38,456,222,P.paper,P.ink,2,2);
    brocadeBand(p,16,40,448,4,'#6e2630','#f5c84d','#d79a3e');
    p.R(14,44,452,1,'#fff8df');
    p.TB('晨报牌库',20,45,104,18,48,P.redDark,{align:'left',shadow:{dx:2,dy:2,color:'#d3af76'}});
    drawFitted(p,`共 ${total} 张 · 今天能打 ${playable} 张`,116,50,196,24,12,'#6c4b2f',{},1);
    drawBronzeSun(p,440,54,7);
    p.TB(`全 ${total} 张`,330,50,80,12,24,'#6b5338',{align:'right'});
    const colW=140, colX=[22,168,314], rowH=36, rowY=77;
    rows.forEach((r,i)=>{
      const x=colX[i%3], y=rowY+Math.floor(i/3)*(rowH+3);
      const avail=!!r.available, steady=r.kind==='steady';
      p.R(x+2,y+2,colW,rowH,'#cfb382');
      p.box(x,y,colW,rowH,avail?'#fff7dd':'#e7deca',avail?P.ink:'#7e6d59',1,1);
      p.R(x+1,y+1,colW-2,1,avail?'#fffefa':'#f1eadb');
      // 稳=绿条，赌=壮锦红条；今天打不了的灰格保留类型色但降饱和。
      p.R(x+1,y+1,4,rowH-2,steady?(avail?P.green:'#7f9a8a'):(avail?P.red:'#a37c74'));
      p.R(x+1,y+1,4,3,steady?(avail?P.greenL:'#a8bbae'):(avail?P.redBright:'#c09a90'));
      drawFitted(p,String(r.name??''),x+9,y+1,colW-31,24,12,avail?P.ink:'#766856',{},1);
      p.TB(steady?'稳':'赌',x+colW-22,y+1,17,12,24,avail?(steady?P.greenDark:P.redDark):'#8b7b67',{align:'right'});
      const note=avail?String(r.note??''):'锁 · '+String(r.note??'今天打不了');
      drawFitted(p,note,x+9,y+18,colW-15,24,9,avail?'#6b5338':'#875a48',{},avail?1:2);
    });
    p.dotted(22,454,235,'#bd9a63',3,1);
    p.TB('稳牌绿条 · 赌牌红条 · 灰格今天打不了',22,238,334,11,24,'#6b5338',{align:'left'});
    p.box(374,236,80,21,'#f5e4ba',P.ink,1,1);
    p.TB('回选牌',374,236,80,21,24,P.ink);
  }

function setPixelV5Cards(cards){
  CARD_DATA=Array.isArray(cards)&&cards.length?cards.slice(0,3):SAMPLE_CARDS;
  selected=0;
}
function setPixelV5SelectMeta(meta){
  if(meta&&typeof meta==='object') SELECT_META={...SELECT_META,...meta};
}
function setPixelV5Evening(view){
  const base={
    day:1,title:'今日晚报',topDish:'老友粉',topDishCount:43,
    revenue:465,served:43,quote:'“火候到了，客人就闻着香来了。”',
    statusText:'营业结束 · 晚报已出',canPoster:true
  };
  EVENING_VIEW={...base,...(view&&typeof view==='object'?view:{})};
}
function setPixelV5Deck(rows,meta){
  DECK_ROWS=Array.isArray(rows)?rows.slice(0,12):[];
  DECK_META={day:1,time:'06:30',served:0,revenue:0,...(meta&&typeof meta==='object'?meta:{})};
}
function pixelV5Issues(){ return designIssues.slice(); }
function clearPixelV5Issues(){ designIssues.length=0; }

export {
  Px,
  P as PIXEL_V5_PALETTE,
  SAMPLE_CARDS as PIXEL_V5_SAMPLE_CARDS,
  drawSelect,
  drawLive,
  drawEvening,
  drawDeckLibrary,
  drawShopBase,
  drawTopHud,
  drawBottomHud,
  setPixelV5Cards,
  setPixelV5SelectMeta,
  setPixelV5Evening,
  setPixelV5Deck,
  pixelV5Issues,
  clearPixelV5Issues,
};
export const PIXEL_V5_SIZE = Object.freeze({ width: W, height: H, unit: U });
