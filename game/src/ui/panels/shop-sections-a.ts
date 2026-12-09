import { streetSummary as blockSummary } from "../../sim/streets";
import { getLine } from "../../ai/lines";
import { MANAGER_MONTHLY, MAX_BRANCHES } from "../../data/branches";
import { districtNameOf } from "../../data/nanning";
import { alignMarks } from "../../sim/align";
import { branchSizeOptions, branchSummary, branchViews } from "../../sim/branches";
import { appetiteWords, districtOptions, energyWords, homeAppetiteOf, homeEnergyOf } from "../../sim/district";
import { checkGrade } from "../../sim/grade";
import { priceWarWords } from "../../sim/price-war";
import { rivalViews, standingOf, streetSummary } from "../../sim/rivals";
import { drinkTempSummary, kindLabel, sideShareOf, sideSummary, sideViews } from "../../sim/sides";
import type { GameState } from "../../sim/state";
import { newsEffectWords } from "../../sim/news";
import { nextRequest, streetMap, streetViews } from "../../sim/streets";
import { gradeOf, unlockViews } from "../../sim/unlocks";
import { devNote } from "../dev";
import { icon } from "../icons";
import { money } from "./shared";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的店铺页分段（原顺序整段搬运，一行没动）。

// 加料 / 段位 / 手艺 / 换区 / 门路 / 街面 / 街区 / 分店 / 小地图 / 人情。

export function shopSectionsA(s: GameState, marks: ReturnType<typeof alignMarks>, branchPick: string) {
    // 加料台与饮料柜（P41 客单价结构）：照开罗 Toppings「可单独卖」+ Customers 1「钱包是上限」
    const sv = sideViews(s);
    const share = (sideShareOf(s) * 100).toFixed(1);
    const sidesSec = `<div class="sec">
        <div class="sechd">${icon("cup")}加料台与饮料柜 · ${sideSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">一碗粉之外再卖一件 —— 加料不占座、不占灶，只加客单价。客人钱包是硬上限，价钱开到钱包外头就没人点了。三样加料凑齐才算组合（老友味 / 全套加蛋），两样是本分，不稀奇。</div>
        ${sv
          .map(
            (v) => `<div class="lrow${v.unlocked ? "" : " locked"}">
              <div class="lname">${v.def.name}<span class="tag2">${kindLabel(v.def.kind)}</span>${
                v.on && v.unlocked
                  ? '<span class="tag2">在架</span>'
                  : v.unlocked
                    ? '<span class="tag2">下架</span>'
                    : `<span class="tag2">还差 ${v.short} 人</span>`
              }<span class="tag2">卖 ¥${v.def.priceYuan} / 本 ¥${v.def.costYuan}</span></div>
              <div class="lmeta">满意 +${v.def.satBonus}｜已卖 ${v.sold} 份｜${v.def.line}${devNote("开罗：" + v.def.kairo)}</div>
              <div class="lmeta" style="color:#8a7a63">「${v.def.line}」</div>
              <div class="lbtns"><button type="button" data-act="toggleside" data-id="${v.def.id}" ${v.unlocked ? "" : "disabled"}>${
                v.on && v.unlocked ? "下架" : v.unlocked ? "上架" : "还没解锁"
              }</button></div>
            </div>`,
          )
          .join("")}
        <div class="lrow">
          <div class="lname">粉 + 饮料套餐<span class="tag2">${s.sides.mealDeal ? "开着" : "关着"}</span><span class="tag2">饮料 −¥1</span></div>
          <div class="lmeta">打包一起卖，客人觉得划算（满意 +1），但饮料少收一块钱。客单价不是把粉卖贵，是多卖一件。</div>
          <div class="lbtns"><button type="button" data-act="mealdeal">${s.sides.mealDeal ? "关掉套餐" : "开套餐"}</button></div>
        </div>
        <div class="lrow">
          <div class="lname">饮料冰热<span class="tag2">${s.sides.drinkTemp === "ice" ? "冰" : "热"}</span></div>
          <div class="lmeta">${drinkTempSummary(s)}</div>
          <div class="lbtns">
            <button type="button" data-act="drinktemp" data-id="ice"${s.sides.drinkTemp === "ice" ? ' class="on"' : ""}>上冰的</button>
            <button type="button" data-act="drinktemp" data-id="hot"${s.sides.drinkTemp === "hot" ? ' class="on"' : ""}>上热的</button>
          </div>
        </div>
        <div class="lmeta" style="padding:6px 2px 0">累计加购 ${money(s.tally.sideRevenue)}（占营业额 ${share}%）· 凑出组合 ${s.tally.comboHits} 次</div>
      </div>`;

    // 段位评定（开罗 Grading Tests）：交费 + 累计人次达标才升段，升段才能报更高档比赛
    const gc = checkGrade(s);
    const gradeSec = `<div class="sec">
        <div class="sechd">${icon("grade")}段位评定 · 现在第 ${gc.current} 段</div>
        ${
          gc.next
            ? `<div class="lrow">
                 <div class="lname">评「${gc.next.title}」<span class="tag2">评定费 ${money(gc.next.feeYuan)}</span></div>
                 <div class="lmeta">${gc.next.note}｜门槛 ${gc.next.minCustomers.toLocaleString("zh-CN")} 位客人（已接待 ${s.totalCustomers.toLocaleString("zh-CN")}）｜通过奖励 ${money(gc.next.rewardYuan)}</div>
                 <div class="lmeta">评委：「${gc.next.remark}」</div>
                 <div class="lbtns"><button type="button" data-act="grade" class="${marks.gradeHot ? "" : "soft"}" title="${marks.gradeHot ? "" : "够格了，但今天这一件不是评定 —— 想先评也行"}" ${gc.ready ? "" : "disabled"}>${gc.ready ? "交费评定" : gc.shortCustomers > 0 ? `还差 ${gc.shortCustomers.toLocaleString("zh-CN")} 位` : `还差 ¥${Math.ceil(gc.shortCash).toLocaleString("zh-CN")}`}</button></div>
               </div>`
            : `<div class="lrow"><div class="lname">已经是最高段位</div><div class="lmeta">非遗传承人 —— 账本翻到最后一页。</div></div>`
        }
      </div>`;

    // 手艺树（P39，对齐开罗 rank.txt）：升一段 → 多一件能做的事
    const views = unlockViews(s);
    const liveViews = views.filter((v) => !v.pending);
    const gotCount = liveViews.filter((v) => v.unlocked).length;
    const craftSec = `<div class="sec">
        <div class="sechd">${icon("grade")}手艺树 · 第 ${gradeOf(s)} 段 · 已会 ${gotCount}/${liveViews.length}</div>
        <div class="lmeta" style="padding:0 2px 8px">扩建、排队位、买更大的店 —— 升一段多一件能做的事，不是多一个数字。灰色的要先去评段位。</div>
        ${views
          .map(
            (v) => `<div class="lrow${v.unlocked ? "" : " locked"}">
              <div class="lname">第 ${v.grade} 段 · ${v.name}<span class="tag2">${v.unlocked ? (v.pending ? "预告" : "已会") : `还差 ${v.short} 段`}</span></div>
              <div class="lmeta">${v.effect}｜${v.line}${devNote("开罗：" + v.kairo)}</div>
              <div class="lmeta" style="color:#8a7a63">「${v.line}」</div>
            </div>`,
          )
          .join("")}
      </div>`;

    // 换区（开罗 Sales Areas 2）：本区客人吃腻、别处越长越旺
    const opts = districtOptions(s);
    /**
     * 报上那条乘数（批 MB20′，解 P892）：今天还算数的那句 —— 挂在换区段（那里讲客流）。
     * 句子由数据拼，界面不写死百分比。
     */
    const newsWords = newsEffectWords(s);
    const newsLine = newsWords ? `<div class="lmeta nfuel" style="padding:0 2px 8px"><b>${newsWords}</b></div>` : "";
    const districtSec = `<div class="sec">
        <div class="sechd">${icon("street")}换区 · 现在 ${opts.find((o) => o.current)?.name ?? s.district}</div>
        <div class="lmeta" style="padding:0 2px 8px">${energyWords(s)}；别处每季度 +6%%。客人还吃得下多少也在变：本区每季度 −4%（最低 75%），搬完两条都从 100% 重新养。</div><div class="lmeta" style="padding:0 2px 8px">这一片：客流 ×${homeEnergyOf(s).toFixed(2)} · 胃口 ×${homeAppetiteOf(s).toFixed(2)} —— ${appetiteWords(s)}</div>
        ${newsLine}
        ${opts
          .slice(0, 6)
          .map(
            (o) => `<div class="lrow">
              <div class="lname">${o.name}${o.current ? '<span class="tag2">当前</span>' : ""}<span class="tag2">日客流 ${o.effective}</span></div>
              <div class="lmeta">能量 ${(o.energy * 100).toFixed(0)}%% · 潜在 ${o.traffic} 客/日 · ${o.pitch}</div>
              ${
                o.current
                  ? ""
                  : `<div class="lbtns"><button type="button" data-act="movedistrict" data-id="${o.id}" ${o.affordable ? "" : "disabled"}>搬过去 ${money(o.feeYuan)}</button></div>`
              }
            </div>`,
          )
          .join("")}
      </div>`;

    // 分店（S6）：照开罗 Buy Small → Buy Amazing Shop 的四档店面
    const bv = branchViews(s);
    const bOpts = branchSizeOptions(s);
    const pickName = branchPick ? districtNameOf(branchPick) : "";
    const signed = (n: number): string => (n >= 0 ? `+${money(n)}` : `−${money(-n)}`);
    const openRows = bv
      .map(
        (v) => `<div class="lrow">
          <div class="lname">${v.districtName} · ${v.def.name}<span class="tag2">口碑 ${(v.branch.warmth * 100).toFixed(0)}%</span><span class="tag2">今天约 ${v.dayBowls} 碗</span></div>
          <div class="lmeta">月租 ${money(v.def.rentMonthly)} + 店长 ${money(MANAGER_MONTHLY)} · 一个月约 ${signed(v.monthNet)}${
            v.monthNet < 0 ? "（口碑还没养熟，满口碑后转正）" : ""
          } · 累计 ${v.branch.bowlsTotal} 碗</div>
          <div class="lbtns"><button type="button" class="danger" data-act="closebranch" data-id="${v.branch.id}">关店（退 ${money(v.refundYuan)}）</button></div>
        </div>`,
      )
      .join("");
    // M1 同条街：这条街不止你一家。同行抢同一批客，赢比赛能让他们服气，撑不住的可以接手。
    const rv = rivalViews(s);
    const standing = Math.round(standingOf(s) * 100);
    const streetRows = rv
      .map((v) => {
        const sig = v.def.signature;
        const state2 = v.state;
        const tags = [
          `<span class="tag2">${v.tierWord}</span>`,
          state2.closed ? `<span class="tag2">已关门</span>` : `<span class="tag2">抢走 ${v.sharePct} 个点</span>`,
          state2.pacified ? `<span class="tag2">服气</span>` : "",
        ].join("");
        const mine = (s.takenOver ?? []).includes(v.def.id);
        const meta = mine
          ? `这间铺子已经是你的 · 租金打折、门口多一个入口`
          : state2.closed
            ? `铺子空着 · 接手要 ${money(v.def.takeoverFeeYuan)}（租金打折、门口多一个入口）`
            : state2.pacified
              ? `招牌 ${sig.name} ¥${sig.price} · 实力 ${sig.taste} · 服气了，抢的人砍半`
              : `招牌 ${sig.name} ¥${sig.price} · 实力 ${sig.taste} · 再赢 ${v.toPacify} 场就服气`;
        // 菜单上的第二款：同行不是只有一个价，比价才是真有对手的决策（批次 4.5）
        const menuLine = `<div class="lmeta">菜单：${sig.name} ¥${sig.price} ／ ${v.def.second.name} ¥${v.def.second.price}</div>`;
        const btn = v.canTakeOver
          ? `<div class="lbtns"><button type="button" data-act="takeover" data-id="${v.def.id}">接手 ${money(v.def.takeoverFeeYuan)}</button></div>`
          : v.takeoverReason
            ? `<div class="lbtns"><button type="button" disabled>${v.takeoverReason}</button></div>`
            : "";
        const rumour = getLine(
          { kind: "rival_rumor", key: v.def.id, context: { 店: v.def.name, 档: v.tierWord }, month: s.month, day: s.day },
          state2.lastLine,
        );
        return `<div class="lrow">
          <div class="lname">${v.def.name}${tags}</div>
          <div class="lmeta">${meta}</div>
          ${menuLine}
          ${rumour ? `<div class="lmeta rumour">街坊说：${rumour}</div>` : ""}
          ${btn}
        </div>`;
      })
      .join("");
    const streetSec = `<div class="sec">
        <div class="sechd">${icon("people")}同条街 · ${streetSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">这条街不止你一家，客人是同一批人：他们抢走多少，你就少卖多少。比赛赢多了他们会服气（每家 3 次），服气后抢的人砍半；撑不下去关门的铺子可以接手，租金打折。</div>
        <div class="lmeta"><b>你在这条街的口碑 ${standing}</b>（跟这条街最强的同行比：越高越是你说了算）</div>
        <div class="lmeta" data-pricewar>${priceWarWords(s)}</div>
        ${streetRows || `<div class="empty2">这条街就你一家。</div>`}
      </div>`;
    // 街面（M2）：这条街上属于大家的东西，你出钱修，客人顺着这些路走进来
    const bViews = streetViews(s);
    const bNext = nextRequest(s);
    // 街坊提的事：本地有兜底句，配了代理时由 main.ts 预取换成在线版（只换文字，不动机制）
    const bAsk = bNext
      ? { kind: "street_request" as const, key: bNext.id, context: { 街: bNext.name }, month: s.month, day: s.day }
      : null;
    const bLine = bNext ? getLine(bAsk!, bNext.request) : "";
    const grid = streetMap(s);
    const miniTiles = grid
      .flat()
      .map((c) => `<i class="mc-${c === "." ? "e" : c}"></i>`)
      .join("");
    const blockRows = bViews
      .map(
        (v) => `<div class="lrow${v.built ? " locked" : ""}">
          <div class="lname">${v.def.name}<span class="tag2">${v.scope}</span>${v.built ? '<span class="tag2">已修</span>' : ""}</div>
          <div class="lmeta">${v.def.effect}${v.built ? "" : ` · ¥${v.def.costYuan.toLocaleString("zh-CN")}`}</div>
          ${
            v.built
              ? ""
              : `<div class="lbtns"><button type="button" data-act="buystreet" data-id="${v.def.id}" ${v.affordable ? "" : "disabled"}>${v.affordable ? `修 ${money(v.def.costYuan)}` : "钱不够"}</button></div>`
          }
        </div>`,
      )
      .join("");
    const blockSec = `<div class="sec">
        <div class="sechd">${icon("street")}街面 · ${blockSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">这条街不只有店：路灯、雨棚、斑马线修好了，别人才愿意走过来。修好了就一直是你这条街的。</div>
        <div class="minimap" title="本区俯视：红点是你，棕点是同行，绿点是修好的街面">${miniTiles}</div>
        ${bNext ? `<div class="lmeta" style="padding:6px 2px 8px">街坊来提：「${bLine}」</div>` : `<div class="lmeta" style="padding:6px 2px 8px">这条街该有的都修齐了。</div>`}
        ${blockRows}
      </div>`;
    const branchSec = `<div class="sec">
        <div class="sechd">${icon("shop")}分店 · 已开 ${bv.length}/${MAX_BRANCHES}${bv.length ? ` · ${branchSummary(s)}` : ""}</div>
        <div class="lmeta" style="padding:0 2px 8px">主店评到第 8 段就能在别处再开一家（标准店第 9 段、大店第 10 段、旗舰第 11 段）。分店自己养口碑：开张时只有 45%，每天涨 3%，大约 18 天熟。同一个区连开几家要分客流，池子小的区开不了。</div>
        ${openRows || `<div class="empty2">还没开分店。</div>`}
        <div class="sechd" style="margin-top:10px">在哪个区开 · 点一下选中</div>
        <div class="dpicks">${opts
          .map(
            (o) =>
              `<button type="button" class="dpick${branchPick === o.id ? " on" : ""}${o.current ? " here" : ""}" data-act="pickbranch" data-id="${o.id}"><b>${o.name}</b><span>日客流 ${o.effective}</span></button>`,
          )
          .join("")}</div>
        <div class="hint">${pickName ? `已选中 ${pickName}` : "先在上面点一个区，再挑店面大小。"}</div>
        ${bOpts
          .map(
            (o) => `<div class="lrow${o.locked ? " locked" : ""}">
              <div class="lname">${o.def.name}<span class="tag2">${money(o.def.openFeeYuan)}</span><span class="tag2">日做 ${o.def.dayBowls} 碗</span>${o.locked ? `<span class="tag2">第 ${o.def.minGrade} 段解锁</span>` : ""}</div>
              <div class="lmeta">${o.def.pitch} · 月租 ${money(o.def.rentMonthly)} + 店长 ${money(MANAGER_MONTHLY)} · 满负荷月净 ${signed(o.monthNet)} · 约 ${o.payback} 个月回本</div>
              <div class="lbtns"><button type="button" data-act="openbranch" data-id="${o.def.id}" ${
                o.locked || !pickName || s.cash < o.def.openFeeYuan ? "disabled" : ""
              }>${o.locked ? "段位不够" : pickName ? "在这里开" : "先选区"}</button></div>
            </div>`,
          )
          .join("")}
      </div>`;

    // 店里那 12×8 格：买下一件家当，它就在格子里出现（P53）
  return {
    sidesSec,
    gradeSec,
    craftSec,
    districtSec,
    streetSec,
    blockSec,
    branchSec,
  };
}
