import { GEAR_BY_ID } from "../../data/gear";
import { PACK_SETUP } from "../../data/pack";
import { CHANNELS, PRICE_CEIL, PRICE_FLOOR } from "../../data/retail";
import { UPGRADES } from "../../data/shop";
import { FAMILY_NAMES } from "../../data/skill";
import type { SkillFamily } from "../../data/skill";
import { STYLE_PART_LABEL } from "../../data/style";
import { bowlViews } from "../../sim/bowl";
import { comboViews } from "../../sim/combo";
import { nextExpansion } from "../../sim/expansion";
import { GEAR_EFFICIENCY_IDS, gearViews } from "../../sim/gear";
import { goodWords, goodsSummary, goodsViews } from "../../sim/goods";
import { investSummary, investViews, investWords } from "../../sim/invest";
import { packOwned, packRateWords, packSkuLines, packSkuWords, packSummary } from "../../sim/pack";
import { channelOf, retailBowlLoad, retailLines, retailSummary, retailThroughput } from "../../sim/retail";
import { upgradeCost, upgradeLevel } from "../../sim/shop";
import { skillEffectWords, skillLine, skillSummary, skillViews } from "../../sim/skill";
import { filledCount, fixtureBlocked, fixturePlaced, fixturePos, fixturePosPct, fixtureScale, fixtureSummary, layoutOf, layoutSummary, slotSetSummary, slotSetViews, slotSetWords, slotWant, stageCells } from "../../sim/slots";
import { FIXTURES, FIXTURE_ALL_ID, FIXTURE_ALL_POS, type FixturePos } from "../../data/slots";
import type { GameState } from "../../sim/state";
import { styleViews } from "../../sim/style";
import { todayLine } from "../../sim/today";
import { icon } from "../icons";
import type { IconName } from "../icons";
import { money } from "./shared";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的店铺页分段（原顺序整段搬运，一行没动）。

// 袋装线 / 货架 / 九十六格 / 家当 / 搭配 / 门面 / 碗 / 摆件。

export function shopSectionsB(s: GameState, today: ReturnType<typeof todayLine>, gv: ReturnType<typeof gearViews>) {
    /**
     * 袋装老友粉（A7）：一次买断的包装机 + 每天按口碑出的货。
     * 没买时只有一行按钮；买了显示「每天出 N 袋 · 约 ¥M/天」和风味还原度 ——
     * 还原度就是「店里的粉好不好吃」折算过来的，提醒玩家这件事吊在粉上。
     */
    const packSec = `
      <div class="sec">
      <div class="sechd">${icon("crate")}袋装老友粉 · ${packSummary(s)}</div>
      <div class="hint2">酱料包、酸笋、干粉分开装，客人拿回家煮两分钟 —— 这是南宁真做成的一条路子。不占餐位、不占人手，出货量看口碑，也看店里的粉到底好不好吃。</div>
      <div class="lrow${packOwned(s) ? " locked" : ""}">
        <div class="lbtns">${
          packOwned(s)
            ? `<span class="tag2 on">在卖</span>`
            : `<button type="button" class="pickbtn" data-act="buypack" ${s.cash >= PACK_SETUP.costYuan ? "" : "disabled"}>¥${PACK_SETUP.costYuan.toLocaleString("zh-CN")}</button>`
        }</div>
        <span class="lname">封口机与首批包装</span>
        <div class="lmeta">${packOwned(s) ? `${packRateWords(s)} · 每天出 ${packSummary(s).replace("每天出 ", "").replace(" 袋 · 约 ¥", " 袋，赚 ¥").replace("/天", "")}` : `一次置办，每天出几袋卖到外地；袋子、酱料包、干粉都算在里面`}</div>
      </div>
      ${
        packOwned(s)
          ? `<div class="lmeta" data-packsku>${packSkuWords(s)}</div>
        ${packSkuLines(s)
          .map(
            (l) => `<div class="lrow" data-sku="${l.def.id}">
          <span class="lname">${l.def.name}</span>
          <span class="tag2">${l.count} 件</span>
          <div class="lmeta">${l.def.line}｜一件 ¥${l.def.priceYuan}，赚 ¥${Math.round(l.def.priceYuan - l.def.costPerPack)}${
            l.count > 0 ? "" : " · 今天没分到量"
          }</div>
        </div>`,
          )
          .join("")}`
          : ""
      }
      </div>`;
    /**
   * 货架（批次七）：把店里的手艺做成货。
   *
   * 三层渠道 + 每款自己定价 + 与堂食抢产能。
   * 面板只写「渠道 / 每款价 / 今天约几件 / 要占掉几碗」，
   * 净值留给打烊单 —— 让玩家定的时候盯着取舍，不是盯着收益表。
   */
  const rtChannel = channelOf(s);
  const rtRows = retailLines(s)
    .map((l) => {
      return `<div class="lrow">
        <div class="lbtns">
          <button type="button" class="pickbtn" data-act="rtprice" data-id="${l.def.id}|-1">−</button>
          <button type="button" class="pickbtn" data-act="rtprice" data-id="${l.def.id}|1">+</button>
        </div>
        <span class="lname">${l.def.name}</span>
        <div class="lmeta">出厂 ¥${l.def.costYuan.toFixed(1)} ｜ 卖 ¥${l.price.toFixed(1)} ｜ 今天约 ${l.units} 件 ｜ 净 ¥${Math.round(l.net)}</div>
      </div>`;
    })
    .join("");
  const rtChannelRows = CHANNELS.map((c) => {
    const gate = (s.gradeLevel ?? 0) < c.gradeGate;
    const on = c.id === rtChannel.id;
    return `<div class="lrow${gate ? " locked" : ""}">
      <div class="lbtns">${
        on
          ? `<span class="tag2 on">在走</span>`
          : gate
            ? `<span class="tag2">第 ${c.gradeGate + 1} 段</span>`
            : `<button type="button" class="pickbtn" data-act="rtchannel" data-id="${c.id}">换这条</button>`
      }</div>
      <span class="lname">${c.name}</span>
      <div class="lmeta">${c.note}${c.cut > 0 ? `（抽 ${Math.round(c.cut * 100)}%）` : ""}</div>
    </div>`;
  }).join("");
  /**
   * 店里九十六格（批次十）：只画不玩。
   *
   * 开罗 `casket` 是家具摆放预设表；我们此前家当坐标写死（P112），买新件不挪窝。
   * 这一格图把「灶 / 桌 / 备料 / 门面」四类摆出来，换门面只换配色不换格局。
   */
  /**
   * 街上的门路（批 B′）：花一次钱，买一天的「量」。
   *
   * `make` / `voice` 两类都只买「今天多做出几碗 / 今天多进来几个人」，一个乘数都不买 ——
   * 料钱已经叠了五层（品质档、行情、物产、技法），再叠就没人算得清了（P154）。
   * 批 BB′ 加了第三类 `hedge`：买的是「那条行情这半个月抽不到」，同样不是乘数。
   *
   * 批 BC′：约束从「同类只能走一条」换成**门路位**（2 位起，第 5 段 3 位、第 8 段 4 位）。
   * 抬头那句 `investSlotsWords` 就是「挂了几条 / 一共几位」，判据要求这个数写在面板上 ——
   * 所以它进 `sechd` 而不是藏进任何说明段。满位时按钮不写价钱，写「先撤一条」（一分不扣），
   * 正在走的那行给一个「撤一条」按钮：不撤就没法换，看着像死局。
   *
   * 批 BD′ 加了第四类 `lean`（趁势）：与 `hedge` 成对，买的是「这几天那条好事一定来」。
   * 两类都只改**抽到哪一条行情**，乘数仍只来自 `data/market.ts` —— 所以 `hint2` 那一句
   * 要把「坏事不来」和「好事一定来」一起说出来，否则界面只承认一半的钱花在哪。
   *
   * 批 BE′（解 P505）：位子满时那一行不再只有「先撤一条」一句话，还多一个
   * 「换掉「X」」按钮 —— 一次点击同时撤旧、买新，位子从头到尾不空。
   * 这按钮的 `data-id` 是 `旧|新` 两个 id 拼起来的（`|` 在 id 里不会出现），
   * 所以 `case "swapinvest"` 那边一眼能拆开。
   */
  const investSec = `
  <div class="sec">
    <div class="sechd">${icon("crate")}街上的门路 · ${investSummary(s)}</div>
    <div class="hint2">钱能买到的是「今天多做出几碗」「今天多进来几个人」，还有「这半个月烦人的那条不来」「这几天好事一定来」。买不到乘数。位子挂满了可以换一条（一步换好，位子不空），也可以先撤一条，撤掉不退钱。</div>
    ${investViews(s)
      .map(
        // 批 BB′：每行钉一个 `data-invest-id`。原先这一格只能靠「行里有没有买按钮」来认，
        // 买下之后按钮换成「在走 · 还剩 N 天」，整行就认不出来了 —— 探针 `bb_probe`
        // 的 `report_shows_running` / `meat_blocked_by_class` 两条红就是这么来的（不是界面没刷新）。
        (v) => `<div class="lrow${v.affordable || v.active ? "" : " locked"}" data-invest-id="${v.def.id}">
      <div class="lbtns">${
        v.active
          ? `<span class="tag2 on">在走 · 还剩 ${v.leftDays} 天</span><button type="button" class="pickbtn ghost" data-act="cancelinvest" data-id="${v.def.id}" title="撤掉不退钱，位子当天就能让别人用">撤一条</button>`
          : v.affordable
            ? `<button type="button" class="pickbtn" data-act="buyinvest" data-id="${v.def.id}">${money(v.def.costYuan)}</button>`
            : v.swapFrom
              ? // 批 BE′（解 P505）：位子满又不差钱 —— 按钮在前（一步换好），
                // 后面那句把「也可以先撤一条」留着，否则玩家会以为只剩一条路
                `<button type="button" class="pickbtn" data-act="swapinvest" data-id="${v.swapFrom.id}|${v.def.id}" title="一步换：撤掉「${v.swapFrom.name}」同时买下这条，位子不空；前面那条的钱不退">换掉「${v.swapFrom.name}」· ${money(v.def.costYuan)}</button><span class="tag2">${v.reason}</span>`
              : `<span class="tag2">${v.reason}</span>`
      }</div>
      <span class="lname">${v.def.name}</span>
      <div class="lmeta">${v.def.what}｜${investWords(v.def)}${v.def.days > 1 ? `｜管 ${v.def.days} 天` : ""}</div>
      <div class="lmeta" title="${v.def.source.map((x) => `${x.label}（${x.url}）：${x.quote}`).join("  ／  ")}">${v.def.why}</div>
    </div>`,
      )
      .join("")}
  </div>`;
  /**
   * 杂货铺（批 B′）：花人情，买一天的方便。
   *
   * 三件都是「身边就能办到」的事 —— 多备一筐粉、借三台电扇、现炸一筐油条。
   * 没有库存（P205），所以买的不是货，是**今天的那个状态**，第二天自动失效。
   */
  const GOOD_ICON: Record<string, string> = {
    noodle_pile: "bowl",
    fan: "clock",
    dough: "pan",
    soymilk: "cup",
    mung_bean: "bean",
    lamp: "lamp",
    stool_row: "shop",
    chalkboard: "chalk",
    helper: "staff",
  water_bucket: "cup",
  };
  const goodsSec = `
  <div class="sec">
    <div class="sechd">${icon("shop")}杂货铺 · ${goodsSummary(s)}</div>
    <div class="hint2">这里花的是人情，不是钱。买了只管当天，第二天自动没了。</div>
    ${goodsViews(s)
      .map(
        (v) => `<div class="lrow${v.affordable || v.active ? "" : " locked"}">
      <div class="lbtns">${
        v.active
          ? `<span class="tag2 on">今天在用</span>`
          : v.affordable
            ? `<button type="button" class="pickbtn" data-act="buygood" data-id="${v.def.id}">用 ${v.def.favorCost} 点人情</button>`
            : `<span class="tag2">${v.reason}</span>`
      }</div>
      <span class="lname">${icon((GOOD_ICON[v.def.id] ?? "shop") as IconName)}${v.def.name}</span>
      <div class="lmeta">${v.def.what}｜${goodWords(v.def)}</div>
      <div class="lmeta" title="${v.def.source.map((x) => `${x.label}（${x.url}）：${x.quote}`).join("  ／  ")}">${v.def.why}</div>
    </div>`,
      )
      .join("")}
  </div>`;
  const lyt = layoutOf(s);
  const slotSets = slotSetViews(s);
    /**
     * 「进店+4% 耐心−2%」这种短语（批 MB20′ / P890）。
     * 批 MB21′（解 P902）：按钮上显示的是**当前店面大小下**的数（`fixturePosPct`），
     * 不是表里的裸值 —— 玩家看到的就是真正生效的那个数。
     */
  const fixturePosWords = (p: FixturePos): string => {
    const v = fixturePosPct(s, p);
    const pct = (n: number): string => `${(n * 100).toFixed(1).replace(/\.0$/, "")}%`;
    const bits: string[] = [];
    if (v.attractPct) bits.push(`进店${v.attractPct > 0 ? "+" : ""}${pct(v.attractPct)}`);
    if (v.patiencePct) bits.push(`耐心${v.patiencePct > 0 ? "+" : ""}${pct(v.patiencePct)}`);
    return bits.length > 0 ? bits.join(" ") : "不加不减";
  };
const layoutSec = `
  <div class="sec">
    <div class="sechd">${icon("shop")}店里 · ${layoutSummary(s)}</div>
    <div class="sechint" data-floor>铺开了 ${lyt.floor} / ${lyt.floorTotal} 格（第 ${lyt.level} 档 · ${lyt.storeName}）${lyt.upstairs > 0 ? `，另有楼上 ${lyt.upstairs} 格` : ""}</div>
    <div class="sechint">${filledCount(s)} / ${stageCells()} 格摆了东西；空槽是自己买得还不够，不是坏了。灰着的那几格还没铺开 —— 把隔墙打通就多一片。</div>
    <div class="g96" style="--gw:${lyt.w};--gh:${lyt.h}">${lyt.cells
      .map((c) => {
        const pos = `grid-column:${c.x + 1};grid-row:${c.y + 1}`;
        if (c.filled) {
          return `<span class="gc on ${c.kind}" style="${pos}" data-slot-cell data-x="${c.x}" data-y="${c.y}" data-out="${c.floor ? "0" : "1"}" title="${c.label}">${c.label}</span>`;
        }
        if (c.kind) {
          return `<span class="gc slot ${c.kind}" style="${pos}" data-slot-cell data-x="${c.x}" data-y="${c.y}" data-out="${c.floor ? "0" : "1"}" title="${c.floor ? "空槽位" : "空槽位（这一片还没铺开）"}"></span>`;
        }
        if (!c.floor) {
          const nextName = nextExpansion(s)?.name ?? "换区开分店";
          return `<span class="gc bare" style="${pos}" data-slot-cell data-x="${c.x}" data-y="${c.y}" data-bare="1" title="还没铺开 —— 下一步「${nextName}」"></span>`;
        }
        return `<span class="gc" style="${pos}" data-slot-cell data-x="${c.x}" data-y="${c.y}"></span>`;
      })
      .join("")}</div>
    <div class="sechint" data-fixture-summary>摆设摆在哪 · ${fixtureSummary(s)}（每件三个位子，加起来的数一样 —— 选的是偏向进店还是偏向留住人）</div>
    <div class="sechint" data-fixture-seats-note>雨棚与灯笼算「桌」这一类：摆上场就占一张桌位（抬头「桌 N/12」里的 N 已经含它们）。</div>
    <div class="sechint" data-fixture-scale>店面越大，摆在哪一头越值钱：现在是第 ${lyt.level} 档，按 ×${fixtureScale(s).toFixed(2)} 算（默认位不加不减，缩放也缩不到它头上）。</div>
    ${FIXTURES.map((fx) => {
      const cur = fixturePos(s, fx.id);
      const placed = fixturePlaced(s, fx.id);
      // 批 MB22′（解 P928）：三种「没上场」分开说 —— 门没开 / 桌位不够 / 还没到手
      const blocked = fixtureBlocked(s, fx.id);
      const why =
        blocked === "gate"
          ? `门还没开：${fx.gate?.why ?? ""}`
          : blocked === "quota"
            ? `桌位不够（现有 ${slotWant(s)[fx.kind]} 张）：先摆表里靠前的那件`
            : !placed
              ? "还没到手，先选好位子也不给加成"
              : "";
      const tag2 = placed
        ? ""
        : blocked === "gate"
          ? "门没开"
          : blocked === "quota"
            ? "桌位不够"
            : "还没到手";
      return `<div class="lrow${placed ? "" : " locked"}" data-fixture="${fx.id}">
      <div class="lname">${fx.name}<span class="tag2">${cur.name}</span>${tag2 ? `<span class="tag2">${tag2}</span>` : ""}</div>
      <div class="lmeta">${fx.line}</div>
      <div class="lbtns">${fx.positions
        .map(
          (p) =>
            `<button type="button" class="pickbtn${p.id === cur.id ? " on" : ""}" data-act="setfixture" data-id="${fx.id}|${p.id}" title="${p.note}">${p.name} · ${fixturePosWords(p)}</button>`,
        )
        .join("")}</div>
      <div class="lmeta">${cur.note}${why ? `｜${why}` : ""}</div>
    </div>`;
    }).join("")}
    <div class="lrow" data-fixture-reset>
      <div class="lbtns"><button type="button" class="pickbtn" data-act="setfixture" data-id="${FIXTURE_ALL_ID}|${FIXTURE_ALL_POS}">都按中间摆</button></div>
      <span class="lname">一键回默认</span>
      <div class="lmeta">把每件都放回自己的默认位 —— 默认位正好不加不减；摆错了想反悔就点它。</div>
    </div>
    <div class="sechint">成套 · ${slotSetSummary(s)}（配齐一类，坐着更松、门口更显眼；多坐一个人还是得另买凳子）</div>
    ${slotSets
      .map(
        (v) =>
          `<div class="lrow${v.done ? " setdone" : " locked"}"><div class="lname">${v.def.name}<span class="tag2">${v.done ? "已凑齐" : v.progress}</span></div><div class="lmeta">${slotSetWords(v)}｜${v.def.line}</div></div>`,
      )
      .join("")}
  </div>`;
  const retailSec = `
  <div class="sec">
    <div class="sechd">${icon("crate")}货架 · ${retailSummary(s)}</div>
    <div class="hint2">干粉、酸笋包、老友酱、汤底包、自热、礼盒、整箱 —— 八款都是南宁货架上真有的东西。做货占案台与手，<b>今天要做的件数会从当天的碗里扣掉 ${retailBowlLoad(s)} 碗</b>；产能 ${retailThroughput(s)} 件/天。</div>
    <div class="sechint">走哪条渠道</div>
    ${rtChannelRows}
    <div class="sechint">八款货 · 价能下调 ${Math.round((1 - PRICE_FLOOR) * 100)}%、上调 ${Math.round((PRICE_CEIL - 1) * 100)}%</div>
    ${rtRows}
  </div>`;
  /**
   * 手上的功夫（批次 6）：十二支技法，每支三级。
   * 与「店员专精」分开：这一层是老板自己的手，店员走了也还在。
   */
  const skv = skillViews(s);
  const skillRows = (["heat", "knife", "host", "trade"] as SkillFamily[])
    .map((fam) => {
      const rows = skv
        .filter((v) => v.branch.family === fam)
        .map((v) => {
          const pips = [1, 2, 3]
            .map((n) => `<i class="${n <= v.level ? "on" : ""}"></i>`)
            .join("");
          const eff = v.next ? skillEffectWords(v.next.effect) : "";
          return `<div class="lrow${v.level >= 3 ? " locked" : ""}" data-skill="${v.branch.id}">
          <div class="lbtns">${
            v.level >= 3
              ? `<span class="tag2 on">练满了</span>`
              : `<button type="button" class="pickbtn" data-act="skill" data-id="${v.branch.id}" ${
                  v.affordable ? "" : "disabled"
                }>练</button>`
          }</div>
          <span class="lname">${v.branch.name}<span class="skpips">${pips}</span></span>
          <div class="lmeta">${v.branch.what}${eff ? `　·　${eff}` : ""}<br>${skillLine(v)}</div>
        </div>`;
        })
        .join("");
      return `<div class="sechd" style="margin-top:6px">${FAMILY_NAMES[fam]}</div>${rows}`;
    })
    .join("");
  const skillSec = `
      <div class="sec">
        <div class="sechd">${icon("pan")}手上的功夫 · ${skillSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">你自己练出来的手艺：十二支，每支三级，一级一级往上练，练过就永久在身上。人情是街坊给的面子，钱是买料自己练。店员学的「专精」是别人的手，这一层是你自己的。</div>
        ${skillRows}
      </div>`;

  const gearRows = gv
      .map(
        (v) => `<div class="lrow${v.owned ? " locked" : ""}${!v.owned && today?.gearId === v.def.id ? " hotrow" : ""}">
          <div class="lname">${v.def.name}<span class="tag2">${v.owned ? "已买" : money(v.def.costYuan)}</span>${
            !v.owned && GEAR_EFFICIENCY_IDS.has(v.def.id) ? '<span class="tag2 hot2">省事</span>' : ""
          }</div>
          <div class="lbtns">${
            v.owned
              ? ""
              : `<button type="button" data-act="buygear" data-id="${v.def.id}" ${v.affordable ? "" : "disabled"}>${v.affordable ? "搬进来" : "钱不够"}</button>`
          }</div>
          <div class="lmeta">${v.def.effect}｜${v.def.line}</div>
        </div>`,
      )
      .join("");
    const comboRows = comboViews(s)
      .map((v) => {
        const pairText = v.def.pairs
          .map(([a, b]) => `${GEAR_BY_ID.get(a)?.name ?? a} + ${GEAR_BY_ID.get(b)?.name ?? b}`)
          .join(" ／ ");
        const tag = v.active ? "凑齐了" : v.missing.length === 1 ? "差 1 件" : "差 2 件";
        return `<div class="lrow${v.active ? "" : " locked"}">
          <div class="lname">${v.def.name}<span class="tag2">${tag}</span></div>
          <div class="lmeta">${pairText}｜${v.active ? v.def.line : v.def.note}</div>
        </div>`;
      })
      .join("");
    const styleRows = styleViews(s)
      .map((v) => {
        const parts = (Object.keys(v.def.parts) as (keyof typeof v.def.parts)[])
          .map((k) => `${STYLE_PART_LABEL[k]}${v.def.parts[k]}`)
          .join(" · ");
        const btn = v.active
          ? `<span class="tag2 on">正在用</span>`
          : v.owned
            ? `<button type="button" data-act="setstyle" data-id="${v.def.id}">换上</button>`
            : `<button type="button" data-act="buystyle" data-id="${v.def.id}" ${v.affordable ? "" : "disabled"}>${money(v.def.costYuan)}</button>`;
        return `<div class="lrow${v.owned ? "" : " locked"}">
          <div class="lbtns">${btn}</div>
          <div class="lname">${v.def.name}<span class="tag2">${v.def.effectText}</span></div>
          <div class="lmeta">${v.def.look}｜${parts}｜${v.def.where}</div>
        </div>`;
      })
      .join("");
    const bowlRows = bowlViews(s)
      .map((v) => {
        const btn = v.active
          ? `<span class="tag2 on">正在用</span>`
          : v.owned
            ? `<button type="button" data-act="setbowl" data-id="${v.def.id}">换上</button>`
            : `<button type="button" data-act="buybowl" data-id="${v.def.id}" ${v.affordable ? "" : "disabled"}>${money(v.def.costYuan)}</button>`;
        return `<div class="lrow${v.owned ? "" : " locked"}">
          <div class="lbtns">${btn}</div>
          <div class="lname">${v.def.name}<span class="tag2">${v.def.effectText}</span></div>
          <div class="lmeta">${v.def.packWord ? `${v.def.packWord}｜` : ""}${v.def.look}｜${v.def.where}</div>
        </div>`;
      })
      .join("");
    const ups = UPGRADES.map((u) => {      const lv = upgradeLevel(s, u.id);
      const cost = upgradeCost(s, u.id);
      const maxed = lv >= u.maxLevel;
      return `<div class="lrow">
        <div class="lname">${u.name}<span class="tag2">Lv ${lv}/${u.maxLevel}</span></div>
        <div class="lmeta">${u.desc}</div>
        <div class="lbtns"><button type="button" data-act="buy" data-id="${u.id}" ${maxed ? "disabled" : ""}>${maxed ? "已满级" : money(cost)}</button></div>
      </div>`;
    }).join("");
  return {
    packSec,
    rtRows,
    rtChannelRows,
    investSec,
    goodsSec,
    layoutSec,
    retailSec,
    skillSec,
    gearRows,
    comboRows,
    styleRows,
    bowlRows,
    ups,
  };
}
