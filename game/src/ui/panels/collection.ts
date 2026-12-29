import { BOWLS, BOWL_BY_ID, BOWL_TOTAL } from "../../data/bowl";
import { CONTEST_RIVALS } from "../../data/contest";
import { CUSTOMER_ARCHETYPES, LIKE_DIMS_ORDER, LIKE_LABELS, likeValueLabel } from "../../data/customers";
import { FLAVORS, FLAVOR_TOTAL } from "../../data/flavor";
import { TOPPINGS } from "../../data/ingredients";
import { MANUAL_TOTAL, manualSections } from "../../data/manual";
import { noodleById } from "../../data/noodles";
import { NOTE_GROUPS } from "../../data/notebook";
import { placeLineOf, placeShortsOf } from "../../data/places";
import { DIMS, TIER_WORDS, tierWord } from "../../data/tier";
import { TROPHY_GROUP_LABEL, TROPHY_GROUP_ORDER } from "../../data/trophies";
import { LIKES_TOTAL, collectionProgress, likeStats } from "../../sim/collection";
import { localSummary } from "../../sim/local";
import { manualRead, manualReadWords } from "../../sim/manual";
import { districtPitchOf, mapCells, mapSize, mapSummary } from "../../sim/map";
import { newsDate, newsEffectWords, newsList, newsSummary } from "../../sim/news";
import { noteSummary, noteViews } from "../../sim/notebook";
import { favoriteArchetypes } from "../../sim/regulars";
import type { GameState } from "../../sim/state";
import { nextTrophy, trophySummary, trophyViews } from "../../sim/trophies";
import { icon } from "../icons";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 图鉴页（含店里那张地图与手册 / 新闻两段）。


export function collectionHtml(s: GameState, openManuals?: ReadonlySet<string>): string {
    const p = collectionProgress(s);
    // 批 MB55′（解 P1202）：极端数值时顶栏的「常客/喜好」格会被 data-tight 收起，
    // 图鉴是那两项的「别处入口」—— 这里补一行常客数（取值同 hud.ts:1619 的 favoriteArchetypes）。
    const regsN = favoriteArchetypes(s).length;
    const chip = (name: string, unlocked: boolean): string =>
      `<span class="cchip${unlocked ? " on" : ""}">${unlocked ? name : "？？"}</span>`;

    const toppingChips = TOPPINGS.map((t) => chip(t.name, s.collection.toppings.includes(t.id))).join("");
    const customerChips = CUSTOMER_ARCHETYPES.map((c) =>
      chip(c.name, s.collection.customers.includes(c.id)),
    ).join("");
    const gradeChips = ["S", "A", "B", "C", "D"]
      .map((g) => chip(g, s.collection.grades.includes(g)))
      .join("");
    const provinceChips = CONTEST_RIVALS.map((r) =>
      chip(r.province, s.collection.provinces.includes(r.id)),
    ).join("");
    // 喜好按顾客聚合：同一位顾客发现了几维就亮几维，并显示已问出的具体取值
    const likeChips = CUSTOMER_ARCHETYPES.map((c) => {
      const found = LIKE_DIMS_ORDER.filter((d) => s.collection.likes.includes(`${c.id}:${d}`))
        .map((d) => `${LIKE_LABELS[d]}${likeValueLabel(c.prefs, d)}`)
        .join(" · ");
      return `<span class="cchip${found ? " on" : ""}">${c.name}${found ? ` · ${found}` : ""}</span>`;
    }).join("");
    // 分维进度：对标开罗 RallyData 的 GetLikeSoupNum，告诉玩家哪一口还没摸透
    const likeDimChips = likeStats(s)
      .map((d) => `<span class="cchip${d.found > 0 ? " on" : ""}">${LIKE_LABELS[d.dim]} ${d.found}/${d.total}</span>`)
      .join("");

    // 成就（B 批）：按组铺开，未达成的也写名字 —— 这批的目的就是「告诉玩家还有什么」，
    // 藏成「？？」等于把目标感又收回去了。
    const tv = trophyViews(s);
    const trophyGroups = TROPHY_GROUP_ORDER.map((g) => {
      const list = tv.filter((v) => v.def.group === g);
      const got = list.filter((v) => v.earned).length;
      const cards = list
        .map(
          (v) =>
            `<span class="tcard${v.earned ? " on" : ""}" title="${v.def.note}">${v.def.name}${
              v.earned ? "" : `<b class="tprog">${v.progressText}</b>`
            }</span>`,
        )
        .join("");
      return `<div class="tgroup"><div class="tgname">${TROPHY_GROUP_LABEL[g]} ${got}/${list.length}</div><div class="cgrid">${cards}</div></div>`;
    }).join("");
    // 味道（B1）：六条成型吃法，凑成一次就记下。每张卡都写清楚要哪几味、什么时候吃。
    const gotFlavors = s.collection.flavors ?? [];
    const flavorCards = FLAVORS.map((def) => {
      const got = gotFlavors.includes(def.id);
      const parts = def.toppings.map((id) => TOPPINGS.find((t) => t.id === id)?.name ?? id);
      if (def.noodle) parts.push(noodleById(def.noodle)?.short ?? def.noodle);
      const src = def.source.map((x) => x.label).join("；");
      return `<span class="tcard${got ? " on" : ""}" title="${def.why}｜出处：${src}">${def.name}<b class="tprog">${
        got ? def.when : parts.join(" + ")
      }</b></span>`;
    }).join("");
    /**
     * 街坊报（A11）：最近几天的头版，一天一条。
     * 只读不点 —— 报纸是拿来看的，做成任务就变味了。
     */
    const newsRows = newsList(s)
      .map((n) => `<div class="nrow"><span class="ndate">${newsDate(n)}</span><span class="ntext">${n.text}</span></div>`)
      .join("");
    /**
     * 报上那条乘数（批 MB20′，解 P892）：今天还算数的那一句。
     *
     * 句子本身来自 `sim/news.ts` 的 `newsEffectWords` —— 这里只负责摆位置，
     * 一个百分点都不许写死在界面里（写死了，报上换一条它就撒谎）。
     */
    const newsWords = newsEffectWords(s);
    const newsFuel = newsWords
      ? `<div class="lmeta nfuel" style="padding:0 2px 8px"><b>${newsWords}</b></div>`
      : "";
      /**
   * 南宁轻地图（A10）：十二个区摆在 6×4 格子上，上北下南。
   * 一格一句话 —— 你在哪、有没有分店、还有几家在抢。不做可走地图。
   */
  /** 地图下方那一行：这一片常去的地方（批 N′，只写名字不落数值） */
  function mapPlaceLine(s: GameState): string {
    const here = placeLineOf(s.district);
    if (!here) return "";
    return `这一片常去的地方：${here}。`;
  }

  function mapHtml(s: GameState): string {
    const cells = mapCells(s);
    const size = mapSize();
    /**
     * 锁住的格子不是不画，而是画成空框写「第 N 段能看到这一片」——
     * 直接不画会让地图缺角，看不出这城还有多大（批次九）。
     */
    const grid = cells
      .map((c) =>
        c.locked
          ? `<div class="mcell lock" style="grid-column:${c.x + 1};grid-row:${c.y + 1}" title="第 ${c.gate} 段能看到这一片">` +
            `<b>?</b><span class="mlock">第 ${c.gate} 段</span></div>`
          : `<div class="mcell${c.here ? " here" : ""}${c.branch ? " br" : ""}${c.rivals > 1 ? " hot" : ""}" ` +
            `style="grid-column:${c.x + 1};grid-row:${c.y + 1}" title="${c.name}｜每天约 ${c.traffic} 人｜${districtPitchOf(c.id)}${placeLineOf(c.id) ? `｜常去：${placeLineOf(c.id)}` : ""}${c.local ? `｜这一片产${c.local}` : ""}">` +
            `<b>${c.short}</b>` +
            (placeShortsOf(c.id).length > 0 ? `<span class="mplace">${placeShortsOf(c.id)[0]}</span>` : "") +
            (c.local ? `<em class="mprod">${c.local.slice(-2)}</em>` : "") +
            (c.rivals > 0 ? `<i>${c.rivals}</i>` : "") +
            (c.here ? `<span class="mhere">在这</span>` : c.branch ? `<span class="mbr">分店</span>` : "") +
            `</div>`,
      )
      .join("");
    return `<div class="sec">
        <div class="sechd">${icon("street")}南宁 · ${mapSummary(s)}</div>
        <div class="mmap" style="--mw:${size.w};--mh:${size.h}">${grid}</div>
        <div class="hint">${localSummary(s)}。格子里的小数字是同一条街上还在营业的同行；红框是竞争最挤的区；空框写着要几段才看得见。想搬区去「街面 · 换区」。</div>
        <div class="lmeta" data-places>${mapPlaceLine(s)}</div>
      </div>`;
  }

/**
   * 阿婆的笔记本（批次八）：图鉴最末一段。
   * 已解开的写正文（六十来字，阿婆口吻），没解开的只留一句「等你遇上」——
   * **不写条件**，写了就变成任务清单，册子就不是册子了。
   */
  const noteSec = `<div class="sec">
      <div class="sechd">${icon("book")}阿婆的笔记本 · ${noteSummary(s)}</div>
      <div class="sechint">她写字慢，一条一条来；遇上过的事，她才肯写下来。</div>
      ${NOTE_GROUPS.map((g) => {
        const rows = noteViews(s).filter((v) => v.def.group === g.id);
        const got = rows.filter((v) => v.unlocked).length;
        return `<div class="ngroup">
          <div class="nghd">${g.name} · ${got} / ${rows.length}</div>
          ${rows
            .map((v) =>
              v.unlocked
                ? `<div class="nrow2" title="阿婆原话：${v.def.elder}"><div class="ntitle">${v.def.title}</div><div class="nbody">${v.def.body}</div></div>`
                : `<div class="nrow2 locked"><div class="ntitle">${v.def.title}</div><div class="nbody">${v.def.cue}</div></div>`,
            )
            .join("")}
        </div>`;
      }).join("")}
    </div>`;

  /**
   * 店里的手册（批 N′ 十二页 + 批 Y′ 四页 = 十六页，一页一件事）。
   *
   * 页数不再写死在注释里：抬头那个数直接取 `MANUAL_TOTAL`，批 Y′ 加四页之后
   * 这里也没跟着改过（批 BB1′ 顺手把注释与 `manual_probe` 一起对齐）。
   *
   * 用 `<details>` 而不是弹窗：手册是拿来翻的，玩家常常只想扫标题。
   * 默认全收起 —— 打开图鉴就看到一大段说明书，反而不想读。
   * 批 MB103′（解 P1446）：`openManuals` 只带「此刻展开着」的页 id，
   * 让面板重画后仍保持展开；「读过」不自动等于展开。
   */
  const manualSec = `<div class="sec">
      <div class="sechd">${icon("book")}店里的手册 · ${MANUAL_TOTAL} 页<span class="sechint" data-manualread>${manualReadWords(s)}</span></div>
      <div class="sechint">一页一件事，点开看。手册只讲这间店真有的规矩。</div>
      ${manualSections()
        .map(
          (grp) => `<div class="mgroup"><div class="mghd">${grp.section}</div>
          ${grp.pages
            .map(
              (pg) => `<details class="mpage" data-manual="${pg.id}"${openManuals?.has(pg.id) ? " open" : ""}${manualRead(s).includes(pg.id) ? ' data-read="1"' : ""}><summary>${pg.title}${manualRead(s).includes(pg.id) ? '<span class="mread">读过</span>' : ""}</summary>
            <div class="mgist">${pg.gist}</div><div class="mbody">${pg.body}</div></details>`,
            )
            .join("")}
        </div>`,
        )
        .join("")}
    </div>`;

  const newsSec = `<div class="sec">
      <div class="sechd">${icon("book")}街坊报 · ${newsSummary(s)}</div>
      <div class="lmeta" style="padding:0 2px 8px">每天打烊出一条，写这条街上真发生过的事 —— 开了店、评了段、赢了赛、同行关门、街上修好了什么。报上不评价你，只把事记下来。</div>
      ${newsFuel}
      ${newsRows || `<div class="lmeta">今天还没出报，明天打烊就有了。</div>`}
    </div>`;
  const mapSec = mapHtml(s);
    const flavorSec = `<div class="sec"><div class="sechd">${icon("pan")}味道 · ${gotFlavors.length}/${FLAVOR_TOTAL}<span class="sechint">每条都是南宁真有人这么吃的，凑成一次就记下</span></div><div class="tgroups"><div class="tgroup"><div class="tgname">成型吃法</div><div class="cgrid">${flavorCards}</div></div></div></div>`;

    const near = nextTrophy(s);
    /**
     * 四维图例（批次一）：九档是「读法」，所以图鉴里要说清每一维看什么、
     * 九档各是什么话——玩家学的是客人的判断，不是看分数表。
     */
    const tierSec = `<div class="sec"><div class="sechd">${icon("star")}四维 · 九档<span class="sechint">客人评价一碗粉，只说这四句：够不够味、镬气有没有、够不够饱、好不好看</span></div><div class="tlegend">${DIMS.map(
      (d) =>
        `<div class="trow2" title="${d.what}"><span class="tdim2">${d.name}</span><span class="tcells2">${TIER_WORDS[d.id]
          .map((w, i) => `<i title="${tierWord(i + 1)}：${w}"></i>`)
          .join("")}</span><span class="twhat">${d.what}</span></div>`,
    ).join("")}</div></div>`;
    const trophySec = `<div class="sec"><div class="sechd">${icon("star")}成就 · ${trophySummary(s)}<span class="sechint">${
      near ? `下一条最近：「${near.def.name}」 ${near.progressText}` : "全收齐了"
    }</span></div><div class="tgroups">${trophyGroups}</div></div>`;

    const gotBowls = BOWLS.filter((b) => b.free || (s.bowls ?? []).includes(b.id) || (BOWL_BY_ID.has(b.id) && s.bowl === b.id));    const bowlCards = BOWLS.map((b) => {
      const on = gotBowls.includes(b);
      return `<div class="tcard${on ? " on" : ""}"><b class="tname">${b.name}</b><span class="tprog">${
        on ? b.effectText : "？？"
      }</span></div>`;
    }).join("");
    const bowlSec = `<div class="sec"><div class="sechd">${icon("bowl")}碗 · ${gotBowls.length}/${BOWL_TOTAL}<span class="sechint">端出去的那只 —— 消毒钢碗、搪瓷碗、大盆、瓦煲、打包碗</span></div><div class="tgroups"><div class="tgroup"><div class="tgname">用过的手感</div><div class="cgrid">${bowlCards}</div></div></div></div>`;

    return `<div class="sec"><div class="sechd">浇头 ${p.toppings}/${TOPPINGS.length}</div><div class="cgrid">${toppingChips}</div></div>
      <div class="sec"><div class="sechd">顾客 ${p.customers}/${CUSTOMER_ARCHETYPES.length}</div><div class="cgrid">${customerChips}</div></div>
      <div class="sec"><div class="sechd">口味喜好 ${p.likes}/${LIKES_TOTAL}</div><div class="lmeta" data-collection-regs>常客 ${regsN} 位 —— 对上哪位顾客的口味，他就常来，回访更勤</div><div class="cgrid">${likeDimChips}</div><div class="cgrid">${likeChips}</div></div>
      <div class="sec"><div class="sechd">评级 ${p.grades}/5</div><div class="cgrid">${gradeChips}</div></div>
      <div class="sec"><div class="sechd">赢过的省 ${p.provinces}/${CONTEST_RIVALS.length}</div><div class="cgrid">${provinceChips}</div></div>
      ${tierSec}
      ${trophySec}
      ${flavorSec}${mapSec}${newsSec}${noteSec}${manualSec}
      ${bowlSec}`;
  }

  /**
   * 手艺页（批 K′）：四条线 × 四格 = 十六项。
   *
   * 为什么是一格一格的树而不是一列长列表：这是「点」的动作，开罗的点数树也是
   * 一格一格往上点。四条线各用一个已有色（镬气红 / 刀工金 / 记性绿 / 人情蓝），
   * **不新增颜色** —— 色板只有十二个（`game/src/render/palette.ts`）。
   */
