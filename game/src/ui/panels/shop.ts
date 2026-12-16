import { BOWL } from "../../data/anchors";
import { costFactorAt, tasteFloorAt } from "../../data/custom";
import { DEMAND_PANEL } from "../../data/demand";
import { EQUIPMENT, STATION_EQUIP, STATION_NAMES } from "../../data/equipment";
import type { StationId } from "../../data/equipment";
import { EXPANSIONS, EXPANSION_ORDER } from "../../data/expansion";
import { GEARS, GEAR_SPOT_LABEL } from "../../data/gear";
import { STYLES } from "../../data/style";
import { alignMarks } from "../../sim/align";
import { capacityGain, tightWords } from "../../sim/bottleneck";
import { bowlSummary, currentBowl, nextBowl } from "../../sim/bowl";
import { comboSummary } from "../../sim/combo";
import { crewFacts } from "../../sim/crew";
import { customLevel, customViews, customWords } from "../../sim/custom";
import { SERVE_MINUTES } from "../../sim/customer";
import { scoreOf } from "../../sim/dish";
import { equipLevel, equipLockReason, equipMaxLevel, equipNextCost, equipServeMultiplier, slowestStation, stageMinutes, stationCount } from "../../sim/equipment";
import { expansionCostTo, expansionLevel, expansionLockReason, nextExpansion } from "../../sim/expansion";
import { favorSummary, favorViews } from "../../sim/favor";
import { gearSummary, gearViews, hasGear } from "../../sim/gear";
import { checkGrade } from "../../sim/grade";
import { perkHtml } from "./perk";
import { shopMap, shopMapSummary } from "../../sim/shopmap";
import { soupStagesWords } from "../../sim/soupbase";
import { bowlMinutes } from "../../sim/staff";
import type { GameState } from "../../sim/state";
import { nextStyle, styleSummary } from "../../sim/style";
import { todayLine } from "../../sim/today";
import { devNote } from "../dev";
import { icon } from "../icons";
import { escAttr, money } from "./shared";
import { shopSectionsA } from "./shop-sections-a";
import { shopSectionsB } from "./shop-sections-b";
// 批 BV′（解 P518）：店铺页 = 抬头 + 两块分段 + 组装。原 panels.ts 785–1576 行，一行没动。


export function shopHtml(s: GameState, branchPick: string): string {
    // 批次二：出碗拆成三段（炒锅 / 汤锅 / 粉篓），面板要把「现在卡在哪一段」写出来 ——
    // 只写一个「几分/碗」的话，玩家不知道该买哪一件（这正是 P117 / P152 的病根）。
    const st = stageMinutes(s);
    const slow = slowestStation(s);
    // 批 D′（试玩 11-22）：真正卡住的往往不是灶，是座位 ——
    // 两座、吃一碗六分多，一天只接得住三十来碗，买灶再多也没用。这一行必须写出来。
    const tight = tightWords(s);
    const seatFix = GEARS.filter((g) => (g.seats ?? 0) > 0 && !hasGear(s, g.id)).sort(
      (a, b) => a.costYuan - b.costYuan,
    )[0];
    const tightLine =
      tight === "座位坐不下" && seatFix
        ? `今天卡在座位：${seatFix.name} ${money(seatFix.costYuan)} 就能多坐 ${seatFix.seats} 位（吃一碗要六分多钟，座位周转不过来）`
        : `今天卡在：${tight}`;
    // 批 AF′（解 P409）：这一页与配方页现在读同一条句子，不再各说一半
    const stageLine = soupStagesWords(s);
    /**
     * 批 AO′（解 P446）：来客天花板压下来的时候，厨房再快也卖不动。
     *
     * 旧文案一律写「哪一段最慢就添哪一段」——玩家在有 70 碗就满街的日子里照买灶，
     * 买完一碗不多。这里只换说法，不动任何数值：增益为 0 时说清「卡不在店里」，
     * 并指出真正能抬来客量的几处（街面、同行、口碑、换区、口味）。
     */
    const gainBlocked = capacityGain(s).demandBlocked;
    const equipHint = gainBlocked
      ? `<span data-demand-blocked>${DEMAND_PANEL}</span>`
      : `哪一段最慢就添哪一段，添别的会被最慢那段吃掉。`;
    /**
     * 批 AR′（解 P449 的前半）：灶位只是上限，真正开火的是**掌勺的人**。
     *
     * 实测（`game/src/sim/kitchen-never-binds.test.ts`）：6 座 × 灶 1/2/3/4 口
     * 全部不是瓶颈，8 座下灶 1 口与 3 口都卖 111.4 碗 —— 因为
     * `serveParallel = min(stoves, cookSlots) × 每灶批数`，而 `cookSlots = 1 + 在职煮粉师傅`。
     * 界面上从来没有这句话，玩家花 ¥1,500 买第二口灶只会觉得「买了没反应」。
     * 只在真有灶没人看的时候出现；不劝买、不给价钱。
     */
    const crew = crewFacts(s);
    const crewBox = (tail: string): string =>
      crew.idle > 0
        ? `<div class="crewbox" data-crew-idle>
            <div class="lmeta crewline">${crew.words}${tail}</div>
            ${crew.why ? `<div class="lmeta crewwhy" data-crew-why>${crew.why}</div>` : ""}
            ${crew.cost ? `<div class="lmeta crewcost" data-crew-cost>${crew.cost}</div>` : ""}
          </div>`
        : "";
    const crewLine = crewBox("");
    /**
     * 批 F′（试玩 11-22-2109 第 5 条）：这一页只留一条主提示。
     * 主句照钩子，副句由 `sim/today.ts` 算回本与位置 —— 开罗把「这件东西在哪一段」
     * 写进帮助（`Construction (Other)`），我们没有帮助页，就把它写在这一行里。
     */
    // 换招牌（批 Y′）：开张时填过名字，之后就没地方改了 —— 这一行补上
    const nameBox = `<div class="shopname" data-shopname-box>
      <span class="shopmark" aria-hidden="true">${icon("shop", "lg")}</span>
      <label title="开张之后也能改，两个字到十二个字"><span>招牌</span><input type="text" maxlength="12" data-rename-shop value="${escAttr(s.shopName)}"></label>
      <span class="tag2">换名字不改任何数，只是街坊改口</span>
    </div>`;

    // 批 AK′（解 P430）：这一页上所有会亮的东西都来问这一个裁定 ——
    // 今天只动一件，其余的写到 todayBox 底部那行灰字里，不许再亮。
    const marks = alignMarks(s);
    const today = todayLine(s);
    const todayBox = today
      ? `<div class="todaybox" data-todaybox>
        <div class="tmain" data-todaybox-main>${today.main}</div>
        <div class="tvoice" data-todaybox-voice></div>
        ${today.detail ? `<div class="tdetail" data-todaybox-detail>${today.detail}</div>` : ""}
        ${marks.demoted.length > 0 ? `<div class="tdemoted" data-demoted>今天先不动：${marks.demoted.join("；")}</div>` : ""}
      </div>`
      : "";

    const equipRows = EQUIPMENT.map((e) => {
      const lv = equipLevel(s, e.id);
      const cost = equipNextCost(s, e.id);
      const maxed = !Number.isFinite(cost);
      // 第 5 档（批 AZ′）：不是「已到顶档」，是「段位没到」——两句话不能混
      const lock = maxed ? equipLockReason(s, e.id) : null;
      const next = maxed ? (lock ? "第 5 档未开" : "已到顶档") : e.effects[lv] ?? "";
      const now =
        e.id === "bench"
          ? `现在日上限 ${s.capacity} 碗`
          : (() => {
              const k = (Object.keys(STATION_EQUIP) as StationId[]).find((x) => STATION_EQUIP[x] === e.id);
              if (!k) return "";
              return `现在 ${stationCount(s, k)} ${k === "basket" ? "筒" : "口"} · ${st[k].toFixed(1)} 分`;
            })();
      return `<div class="lrow${today?.equipId === e.id ? " hotrow" : ""}">
        <div class="lname">${e.name}<span class="tag2">Lv ${lv}/${equipMaxLevel(s, e.id)}</span><span class="tag2">${next}</span></div>
        <div class="lmeta">${now}｜${e.desc}${lock ? `｜${lock}` : ""}</div>
        <div class="lbtns"><button type="button" data-act="buyequip" data-id="${e.id}" ${maxed ? "disabled" : ""}>${maxed ? (lock ? "段位没到" : "已到顶档") : money(cost)}</button></div>
      </div>`;
    }).join("");
    /**
     * 店底子（批 BA′）：买断的两类上限，各五级。
     *
     * 界面三条（`game-ui-ux` 的规矩）：
     *   ① 一行只说一件事 —— 角标给「买到第几级」与「这一项现在值多少」，价钱在按钮上；
     *   ② 三态写死：已买满 / 买得起（标价）/ 钱不够（也标价，点了会说还差多少，与设备同一条规矩）；
     *   ③ 不写死像素，一律复用 `lrow` / `lname` / `tag2` / `lmeta` / `lbtns`，
     *      小市的三个断点（375 / 768 / 1440）跟着既有的收缩规则走，这一页不加新样式。
     */
    const customRows = customViews(s)
      .map((v) => `<div class="lrow" data-custom-row="${v.def.id}">
        <div class="lname">${v.def.name}<span class="tag2" data-custom-lv>Lv ${v.level}/${v.max}</span><span class="tag2" data-custom-now>${customWords(s, v.def.id)}</span></div>
        <div class="lmeta">${v.maxed ? `${v.def.ceiling}｜买满了` : `${v.def.effect}｜下一级：${v.nextName} —— ${v.nextWhy}`}</div>
        <div class="lbtns"><button type="button" data-act="buycustom" data-id="${v.def.id}" ${v.maxed ? "disabled" : ""}>${v.maxed ? "已买满" : money(v.nextCost)}</button></div>
      </div>`)
      .join("");
    const customHead = (() => {
      const taste = customLevel(s, "taste");
      const cost = customLevel(s, "cost");
      return `卖相 +${Math.round(tasteFloorAt(taste) * 100)}% · 料钱 −${Math.round((1 - costFactorAt(cost)) * 100)}%`;
    })();
    /**
     * 这一碗料钱现在是多少 —— 玩家买「料钱的底子」之后当场能看到那个数字往下走，
     * 不必等到打烊结算。这一行也是探针验「买断真的接进了报价」的那一眼。
     */
    const bowlCostNow = scoreOf(s).cost;
    const serveNow = bowlMinutes(s, SERVE_MINUTES, equipServeMultiplier(s));
    // 流失超过 45%：这一页最该看的不是菜单，是「店面」和「设备」（P70）
    /**
   * 红标只标「钩子点名的那一段」。
   *
   * 试玩 11-21 第 5 条：走失高的日子店面和设备两处同时亮红，
   * 「← 现在最缺」既指着打通隔墙又指着猛火灶，玩家反而不知道该买哪件。
   * 钩子每天只说一件事，红标也只说这一件。
   */
  // 红标与打烊单的钩子必须是**同一句**（试玩 11-24 第 2 / 5 条：买完矮凳后红标移到竹躺椅，
  // 打烊钩子却改去评「摆摊仔」，两处各说一件）。旧版这里多一道 `lostRateOf >= 阈值` 的闸，
  // 而钩子那边用的是打烊样本的阈值 —— 两个口径一错开就分叉。现在两边都只问同一个裁定。
  // 批 AK′：裁定搬到 `sim/align.ts`，这一页只读结果，不再自己算第二遍。
  const hotSeat = marks.seatHot ? " hot" : "";
  const hotEquip = marks.equipHot ? " hot" : "";


    // 扩建：四档阶梯（data/expansion.ts + 开罗 store_data 的容量阶梯）。
    // 批 T′ 把它从「只写下一步」改成「四步都写出来」——玩家要看得到自己走到第几步、
    // 后面还有几步、每一步换到什么；数值仍然只由 buyExpansion 给。
    const nextExp = nextExpansion(s);
    const expLv = expansionLevel(s);
    const expLock = expansionLockReason(s);
    const expSteps = EXPANSION_ORDER.map((id) => EXPANSIONS.find((e) => e.id === id)!)
      .map((def, idx) => {
        const done = idx < expLv;
        const isNext = idx === expLv;
        // 批 OA′（解 P725）：四档语气统一成肯定式 ——「随时可动工」/「第 3 段解锁」。
        // 原来写的是「不用段位」（肯定）与「需第 3 段」（否定）混排，同一列里两种语气。
        const lockText = def.minGrade > 0 ? `第 ${def.minGrade} 段解锁` : "";
        // 批 NA′（解 P722）：免段位那两档原来一枚标签都没有 ——
        // 「第 N 段解锁」只在有门槛时出现，玩家把「什么都没写」读成「一样要看段位」。
        const freeTag = def.minGrade === 0 ? `<span class="tag2" data-exp-free-tag>随时可动工</span>` : "";
        // 批 OA′（解 P726）：第 3、4 步要能回答「还得攒多久」—— 用累计口径
        // （到这一步为止前面每一档都算上），单档价钱答不了这个问题。
        const gapTo = Math.max(0, expansionCostTo(s, idx) - s.cash);
        const gapText = gapTo > 0 ? `还差 ¥${gapTo.toLocaleString("zh-CN")}` : "钱够了，先买上面那一步";
        // 批 BB1′（解体检 P-B）：「灶」这个词在界面上被两件事共用 —— 扩建买的**灶位**
        // （1–3，`venue.stoves`）与设备炒锅的**口数**（1–6，`stationCount("wok")`）。
        // 九十六格那张图数的是后者，抬头改叫「炒锅」；这里与店面抬头一律叫「灶位」。
        const gain = `座位 +${def.seats}${def.stoves ? ` · 灶位 +${def.stoves}` : ""} · 日上限 +${def.capacity}`;
        if (done) {
          return `<div class="lrow expdone"><div class="lname">${def.name}<span class="tag2">已扩建</span></div><div class="lmeta">${gain}</div></div>`;
        }
        if (isNext) {
          return `<div class="lrow${expLock ? " locked" : ""}">
          <div class="lname">${def.name}<span class="tag2">第 ${idx + 1}/4 步</span>${lockText ? `<span class="tag2">${lockText}</span>` : freeTag}</div>
          <div class="lmeta">${def.desc}</div>
          <div class="lmeta">${gain}</div>
          <div class="lbtns"><button type="button" data-act="buildexpand" ${s.cash < def.costYuan || expLock ? "disabled" : ""}>${expLock ? `第 ${def.minGrade} 段解锁` : money(def.costYuan)}</button></div>
        </div>`;
        }
        return `<div class="lrow locked"><div class="lname">${def.name}<span class="tag2">第 ${idx + 1}/4 步</span>${freeTag}</div><div class="lmeta">先买上面那一步 · ${gain} · <span data-exp-gap>${gapText}</span></div></div>`;
      })
      .join("");
    const expRow =
      expSteps +
      (nextExp
        ? ""
        : `<div class="lmeta" data-exp-top>已经扩到顶了 —— 座位 ${s.venue.seats} · 灶位 ${s.venue.stoves}。下一步是换区开分店。</div>`);


    const mapCells = shopMap(s)
      .flat()
      .map((c) => {
        if (c === "cust") return '<i class="sm sm-cust" title="等位的客人"></i>';
        if (c === "staff") return '<i class="sm sm-staff" title="店里帮忙的人"></i>';
        return c
          ? `<i class="sm sm-${c}" title="${GEAR_SPOT_LABEL[c]}"></i>`
          : '<i class="sm sm-e"></i>';
      })
      .join("");
    const gearCount = (s.gear ?? []).length;
    // 人情（M3b）：三样花法，用不了就写还差多少
    const fv = favorViews(s);
    const favorRows = fv
      .map(
        (v) => `<div class="lrow${v.affordable ? "" : " locked"}">
          <div class="lname">${v.def.name}<span class="tag2">${v.def.costPoints} 点</span></div>
          <div class="lbtns"><button type="button" data-act="usefavor" data-id="${v.def.id}" ${v.affordable ? "" : "disabled"}>${v.affordable ? "用掉" : v.reason}</button></div>
          <div class="lmeta">${v.def.effect}｜${v.def.line}${devNote("开罗：" + v.def.kairo)}</div>
        </div>`,
      )
      .join("");
    const gv = gearViews(s);
    /** 试玩二轮 F7 + 批 AK′：家当这一段只在「今天这一件就在家当里」时标红 */
    const gearHot = marks.gearHot;
  const gc = checkGrade(s);
  const A = shopSectionsA(s, marks, branchPick);
  const B = shopSectionsB(s, today, gv);
  const sidesSec = A.sidesSec;
  const gradeSec = A.gradeSec;
  const craftSec = A.craftSec;
  /**
   * 批 BX′（解 P591）：手艺点树接进店铺页。
   *
   * **为什么落在这里、不是底栏第七枚**：底栏那六枚是 `hud.ts` 里的 `MENU_ITEMS`，
   * 而手机横屏的 `strip` 形态把六枚页签并进状态行（`phoneDock.ts` 的注释写着
   * 「十枚 44，667 宽里放得下」）—— 加第七枚实测 `dockH` 涨到三行，
   * `bp_probe` 的 `landscape_dock_two_rows`（`dockH <= 130`）当场红。
   * 那是 BW′（手机端）的地盘，不在这批的白名单里。
   *
   * 放在店铺页也**更对**：开罗把这块叫 Rank Bonuses，就在店铺菜单里
   * （取证 `_help.txt` 第 153 行：「You can use rank bonus points to get bonuses
   * that will help you manage your shop.」），跟段位、技法同一格，不是第七个并列的东西。
   *
   * 代价写在账上：底栏那枚 `perk` 页签仍然是死的（P591 只解了一半）——
   * 现在玩家从「店铺」页能看见并点它，但从页签走不到。
   */
  const perkSec = perkHtml(s);
  const districtSec = A.districtSec;
  const streetSec = A.streetSec;
  const blockSec = A.blockSec;
  const branchSec = A.branchSec;
  const packSec = B.packSec;
  const investSec = B.investSec;
  const goodsSec = B.goodsSec;
  const layoutSec = B.layoutSec;
  const retailSec = B.retailSec;
  const skillSec = B.skillSec;
  const gearRows = B.gearRows;
  const comboRows = B.comboRows;
  const styleRows = B.styleRows;
  const bowlRows = B.bowlRows;
  const ups = B.ups;
    // 批 MB55′（解 P1205）：扩店段挂 `data-anchor="shop-expand"` —— 「去店铺 ↳」要直接
    // 把滚动容器落到这段（原本到的是店铺页顶部：换招牌 / 今日 / 门面，扩店段在首屏之下）。
    // 锚点在外层 `.sec` 上（与抬头 `.sechd` 同起点），只作定位用，不动外观。
    return `${nameBox}${todayBox}${gc.ready ? "" : ""}<div class="sec" data-anchor="shop-expand">
        <div class="sechd${hotSeat}">${icon("shop")}店面 · 座位 ${s.venue.seats} · 灶位 ${s.venue.stoves}</div>
        <div class="lmeta" data-exp-free style="padding:0 2px 8px">扩建一次要几万，等于一两个月的净利；但座位和灶位只从这里涨（灶位管几口锅能同时开火，设备那一栏管每口锅多快）。<b>前两步随时可动工，钱够就行</b> —— 后巷第 3 段解锁、二楼第 6 段解锁。</div>
        ${expRow}
      </div>
      <div class="sec">
        <div class="sechd${hotEquip}">${icon("crate")}设备 · 现在出碗 ${serveNow.toFixed(1)} 分/碗${
          marks.slowHot
            ? `<span class="tag2 hot">最慢：${STATION_NAMES[slow.station]} ${slow.minutes.toFixed(1)} 分</span>`
            : `<span class="tag2 soft" data-slow-soft>参考：${STATION_NAMES[slow.station]} ${slow.minutes.toFixed(1)} 分最慢</span>`
        }</div>
        <div class="lmeta tightline" data-tight>${tightLine}</div>
        ${crewLine}
        <div class="lmeta" style="padding:0 2px 8px">一碗分成三段：${stageLine}。${equipHint} 钱不够就先别动，一碗毛利只有 ¥${(s.price - BOWL.costYuan).toFixed(1)}。</div>
        ${equipRows}
      </div>
      <div class="sec">
        <div class="sechd">${icon("star")}店底子 · ${customHead}</div>
        <div class="lmeta" style="padding:0 2px 8px">花钱把两个上限往上抬一格：手艺的底子让每碗都好看一点，料钱的底子让每碗料钱永久便宜一点。买了就一直在 —— 不管今天进哪档货、也不管忙不忙。品质档照样三档、照样每天能换，这一层只是把三档各自的加成抬高。</div>
        <div class="lmeta" data-custom-bowlcost style="padding:0 2px 8px">这一碗料钱 ¥${bowlCostNow.toFixed(2)}（买断只降配料那一段，主料与份量照原价）</div>
        ${customRows}
      </div>
      <div class="sec">
        <div class="sechd">${icon("crate")}店里 · 摆了 ${gearCount}/12 件家当<span class="sechint" data-shopmap-sum> ${shopMapSummary(s)}</span></div>
        <div class="lmeta" style="padding:0 2px 8px">买下一件就摆进店里，空格是还没添的东西。左边四列是后厨，中间是堂食，靠右是门口 —— 排队的人从门口往里站，绿点是在店里帮忙的人。</div>
        <div class="shopmap" data-style="${s.style ?? "none"}">${mapCells}</div>
        <div class="smlegend"><span class="smk sm-seat"></span>座位 <span class="smk sm-kitchen"></span>后厨 <span class="smk sm-wall"></span>墙面 <span class="smk sm-counter"></span>柜台 <span class="smk sm-decor"></span>摆设 <span class="smk sm-cust"></span>客人 <span class="smk sm-staff"></span>店员</div>
      </div>
      <div class="sec">
        <div class="sechd">${icon("heart")}人情 · ${favorSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">街坊给的面子：一碗吃到底、把不要的配方转手、比赛拿名次、熟客回礼都会攒。钱买不到，只能攒。</div>
        ${favorRows}
      </div>
      <div class="sec">
        <div class="sechd${gearHot ? " hot" : ""}">${icon("crate")}家当 · ${gearSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">店里那些不值钱、但天天用得上的旧东西。一件几十到几千，买一件算一件，效果都是常驻的。标「省事」的几件直接帮你把出碗、料钱、累不累往好里带。</div>
        ${gearRows}
        <div class="sechd" style="margin-top:8px">${icon("star")}搭配 · ${comboSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">两件东西凑一块才有的那点好处：一样都不贵，凑齐了比单买多一截。</div>
        ${comboRows}
      </div>
      <div class="sec">
        <div class="sechd">${icon("shop")}店的样子 · ${styleSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">门面、地面、桌子凳子整套换。店里同一时间只摆一套，装过的可以随时换回来，换不花钱。左边那张店图会跟着换颜色。${nextStyle(s) ? `最便宜还差「${nextStyle(s)!.def.name}」（${money(STYLES.find((d) => d.id === nextStyle(s)!.def.id)?.costYuan ?? 0)}）。` : "六套都装过了。"}</div>
        ${styleRows}
      </div>
      <div class="sec">
        <div class="sechd">${icon("bowl")}碗 · ${bowlSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">端出去的那只碗。同一时间只用一只，买过的随时换回来，换不花钱。钢碗不用自己洗所以出碗快，瓦煲要现煮所以慢一些 —— 但客人愿意等。${nextBowl(s) ? `最便宜还差「${nextBowl(s)!.name}」（${money(nextBowl(s)!.costYuan)}）。` : `五只都齐了。`}</div>
        ${bowlRows}
        <div class="lmeta" style="padding:4px 2px 0">现在这只：${currentBowl(s).line}</div>
      </div>
${layoutSec}${packSec}  ${retailSec}
      ${investSec}
      ${goodsSec}
      <div class="sec">
        <div class="sechd">${icon("crate")}摆件</div>
        ${ups}
      </div>
      ${sidesSec}
      ${gradeSec}
      ${skillSec}
      ${craftSec}
      ${perkSec}
      ${streetSec}
      ${blockSec}
      ${branchSec}
      ${districtSec}
      <div class="sechd">${icon("flag")}换一局</div>
      <div class="lrow">
        <div class="lmeta">存档只保留这一局。想换个铺位、换个区从头再试，点右边（会清掉现在的存档）。</div>
        <button data-act="restart">新开一局</button>
      </div>`;
}
