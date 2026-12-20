import { dishNoteOf } from "../../data/dish-name";
import { PORTIONS, portionOf, suggestPriceWithMain } from "../../data/mains";
import { DEFAULT_SOUP_BASE, soupBaseById } from "../../data/soupbase";
import { dishNameOf, dishNameOfItem, isHouseBowl } from "../../sim/dish";
import { bowlPriceOf, mainSummary, mainViews, portionSummary } from "../../sim/mains";
import { masterOf, masterViews } from "../../sim/master";
import { gradeSummary } from "../../sim/materials";
import { menuCap, menuSummary, menuViews } from "../../sim/menu";
import { noodleSummary, noodleViews } from "../../sim/noodles";
import type { RecipeScore } from "../../sim/score";
import { SIGNATURE_SCOPE_WORDS, signatureSummary } from "../../sim/signature";
import { soupBaseLockWords, soupBaseSummary, soupBaseViews, soupBrothWords, soupDeltaWords, soupStagesWords } from "../../sim/soupbase";
import type { GameState, MenuItem } from "../../sim/state";
import { tierLine } from "../../sim/tier";
import { icon } from "../icons";
import { flavorBoxHtml, gradesHtml, pairBoxHtml, qualityBoxHtml } from "./recipe-boxes";
import { NOODLE_DEFS, SOUP_DEFS, escAttr, signatureRowsHtml, sliderRows } from "./shared";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 配方页：左边那块静态骨架 + 六处就地重绘（菜单 / 主料 / 份量 / 汤底 / 粉型 / 评分）。


export interface RecipeCtx {
  wrap: HTMLElement;
  priceInput: HTMLInputElement;
  priceV: HTMLElement;
  scoreBig: HTMLElement;
  gradeEl: HTMLElement;
  subList: HTMLElement;
  econ2: HTMLElement;
  flavorsEl: HTMLElement;
  pairsEl: HTMLElement;
  qualityEl: HTMLElement;
  gradesEl: HTMLElement;
  gradeSumEl: HTMLElement;
  sigEl: HTMLElement;
  sigSumEl: HTMLElement;
  noodlesEl: HTMLElement;
  noodleSumEl: HTMLElement;
  mainsEl: HTMLElement;
  mainSumEl: HTMLElement;
  basesEl: HTMLElement;
  baseSumEl: HTMLElement;
  brothEl: HTMLElement;
  deltaEl: HTMLElement;
  stepHeldEl: HTMLElement;
  menuEl: HTMLElement;
  menuSumEl: HTMLElement;
  portionsEl: HTMLElement;
  portionSumEl: HTMLElement;
  dishNameEl: HTMLElement;
  dishNoteEl: HTMLElement;
  keys: Partial<Record<string, string>>;
  /** 九个「只在这一项变了才重画」的缓存键（原来挂在 mountPanels 的闭包里） */
  caches: {
    dish: string;
    grade: string;
    sig: string;
    flavor: string;
    quality: string;
    base: string;
    noodle: string;
    main: string;
    menu: string;
    portion: number;
  };
}

export function recipeHtml(mobile?: boolean): string {
  // 批 MB75′（解 P1288 类的「手机配方面板只有左侧 175px 长条下滑」）：
  // ≤520px 走手机结构（单列全宽 + 顶部常驻评分摘要 + 滑杆前置 + 其余折叠）；
  // 桌面返回原来那份模板，一字不改（1440×900 两列 rect ±2px 的判据靠它）。
  const phone =
    mobile === undefined
      ? typeof window !== "undefined" &&
        typeof window.matchMedia === "function" &&
        window.matchMedia("(max-width: 520px)").matches
      : mobile;
  if (phone) return recipeMobileHtml();
  return recipeDesktopHtml();
}

function recipeDesktopHtml(): string {
  return `
        <section class="pane" data-pane="recipe">
          <!--
            批 MB35b（P1057）：三拍做粉这一块折在配方页签顶部，默认收起。
            独立页签会把面板页签条从 7 枚挤到 8 枚、底栏从 6 枚挤到 7 枚，
            实测 375×667 下底栏每枚从 58.6×44 掉到 38.5×44（<44 地板）。
            data-beat-* 选择器与独立页签时完全一致，探针与单测不用改选择器。
          -->
          <button type="button" class="beatopen" data-beat-open>
            <span class="beatopentt">做这一锅</span>
            <span class="beatopenhint">煸干水分 · 爆炒 5–6 秒 · 汤 80–100℃</span>
          </button>
          <details class="beatfold" data-beatfold>
            <summary class="beatfoldhd">
              <span class="beatfoldtt">三拍做粉 · 煸 / 炒 / 汤</span>
              <span class="beatfoldhint">点开填三段读数</span>
            </summary>
            <div data-body="beat"></div>
          </details>
          <div class="rgrid">
            <div class="rcol">
              <div class="sechd">${icon("bowl")}菜单 · 今天卖几款<span class="sechint" data-menusum></span></div>
              <div class="menucards" data-menu></div>
              <div class="sechd">${icon("pot")}汤底 · 骨汤打底，再加一味<span class="sechint" data-basesum></span></div>
              <div class="lmeta" data-broth></div>
              <div class="bases" data-bases></div>
              <div class="lmeta" data-basedelta></div>
              <div class="lmeta" data-stepheld></div>
              <div class="sechd">${icon("pan")}汤底 · 8 参</div>
              <div class="sliders" data-sliders="soup">${sliderRows("soup", SOUP_DEFS)}</div>
              <div class="sechd">${icon("pan")}主料 · 这碗是什么肉<span class="sechint" data-mainsum></span></div>
              <div class="mains" data-mains></div>
              <div class="sechd">${icon("grade")}份量 · 二两还是三两<span class="sechint" data-portionsum></span></div>
              <div class="portions" data-portions></div>
              <div class="sechd">${icon("bowl")}粉型 · 卖哪种粉<span class="sechint" data-noodlesum></span></div>
              <div class="noodles" data-noodles></div>
              <div class="sechd">${icon("pan")}米粉 · 5 参</div>
              <div class="sliders" data-sliders="noodle">${sliderRows("noodle", NOODLE_DEFS)}</div>
              <div class="sechd">${icon("bowl")}进货 · 米与骨<span class="sechint" data-gradesum></span></div>
              <div class="grades" data-grades></div>
              <div class="sechd">${icon("star")}招牌 · 门口立一块<span class="sechint" data-sigsum></span></div>
              <div class="lmeta" data-sigscope>${SIGNATURE_SCOPE_WORDS}</div>
              <div data-signature></div>
              <div class="sechd">${icon("coin")}售价 · 客单价</div>
              <label class="sl"><span class="slk">每碗</span><input type="range" min="6" max="25" step="1" data-price><b data-pricev>12</b></label>
            </div>
            <div class="rcol narrow">
              <div class="sechd">${icon("star")}实时评分</div>
              <div class="dishname" data-dishname>老友粉</div>
              <div class="dishnote" data-dishnote></div>
              <div class="scorebig"><b data-scorebig>--</b><span data-grade>B</span></div>
              <div class="subs" data-sub-list></div>
              <div class="econ2" data-econ2></div>
              <div class="qbox" data-quality></div>
              <div class="flavorbox" data-flavors></div>
              <div class="pairbox" data-pairs></div>
            </div>
          </div>
        </section>
  `;
}

/**
 * 手机版配方面板（批 MB75′）：
 * - `.rcol.narrow` 提到最前、全宽、不吸顶不内滚 —— 「实时评分」成为常驻仪表盘；
 * - 常显：三拍入口 / 评分摘要（大分+等级+四维+售价成本行）/ 汤底 8 参 / 售价 / 米粉 5 参；
 * - 折叠（<details>）：菜单、骨汤底料、主料、份量、粉型、进货、评分细目默认收起；
 *   招牌默认**展开**（仍可点 summary 收起）—— 帧差老镜头（BQ′ recipe 态）抓默认态 [data-signature]，它必须可见。
 * 所有 data-* 钩子与桌面版同名同数量，renderRecipe 不用改选择器。
 * 注：模板字符串里不要写 JSX 注释，{...} 会当文本上屏。
 */
function recipeMobileHtml(): string {
  return `
        <section class="pane" data-pane="recipe">
          <div class="rhead">
            <span class="rheadname" data-dishname>老友粉</span><span class="rheaddot">·</span><b class="rheadscore" data-rheadscore>--</b><span class="rheadgrade" data-rheadgrade>B</span>
          </div>
          <div class="rsubs" role="tablist" aria-label="配方子页">
            <button type="button" class="rsub on" role="tab" aria-selected="true" data-recipe-sub="taste">调味</button>
            <button type="button" class="rsub" role="tab" aria-selected="false" data-recipe-sub="heat">火候</button>
            <button type="button" class="rsub" role="tab" aria-selected="false" data-recipe-sub="flour">粉型</button>
            <button type="button" class="rsub" role="tab" aria-selected="false" data-recipe-sub="price">售价</button>
          </div>
          <div class="rsubp" data-rsubpane="taste" role="tabpanel">
            <div class="rgrid">
              <div class="rcol narrow">
                <div class="scorebig"><b data-scorebig>--</b><span data-grade>B</span></div>
                <div class="rneed" data-rneed></div>
                <div class="rdims" data-rdims></div>
                <details class="rmore" data-scoremore>
                  <summary class="rfoldhd"><span class="rfoldtt">评分细目 · 酸香与成本</span><span class="rfoldhint">点开</span></summary>
                  <div class="rmorebody">
                    <div class="dishnote" data-dishnote></div>
                    <div class="subs" data-sub-list></div>
                    <div class="econ2" data-econ2></div>
                    <div class="qbox" data-quality></div>
                    <div class="flavorbox" data-flavors></div>
                    <div class="pairbox" data-pairs></div>
                  </div>
                </details>
              </div>
              <div class="rcol">
                <div class="sechd">${icon("pan")}汤底 · 3 条关键</div>
                <div class="sliders" data-sliders="soup">${sliderRows("soup", SOUP_DEFS.slice(0, 3))}
                  <details class="rmore2" data-rfold="rest">
                    <summary class="rfoldhd"><span class="rfoldtt">其余 ${SOUP_DEFS.length - 3} 参 · 咸鲜辣蒜汤浊</span><span class="rfoldhint">点开</span></summary>
                    <div class="sliders" data-sliders="souprest">${sliderRows("soup", SOUP_DEFS.slice(3), 3)}</div>
                  </details>
                </div>
                <details class="rfold" data-rfold="menu">
                  <summary class="rfoldhd"><span class="sechd">${icon("bowl")}菜单 · 今天卖几款<span class="sechint" data-menusum></span></span><span class="rfoldhint">点开</span></summary>
                  <div class="menucards" data-menu></div>
                </details>
                <details class="rfold" data-rfold="bases">
                  <summary class="rfoldhd"><span class="sechd">${icon("pot")}汤底 · 骨汤打底，再加一味<span class="sechint" data-basesum></span></span><span class="rfoldhint">点开</span></summary>
                  <div class="lmeta" data-broth></div>
                  <div class="bases" data-bases></div>
                  <div class="lmeta" data-basedelta></div>
                  <div class="lmeta" data-stepheld></div>
                </details>
                <details class="rfold" data-rfold="mains">
                  <summary class="rfoldhd"><span class="sechd">${icon("pan")}主料 · 这碗是什么肉<span class="sechint" data-mainsum></span></span><span class="rfoldhint">点开</span></summary>
                  <div class="mains" data-mains></div>
                </details>
                <details class="rfold" data-rfold="portions">
                  <summary class="rfoldhd"><span class="sechd">${icon("grade")}份量 · 二两还是三两<span class="sechint" data-portionsum></span></span><span class="rfoldhint">点开</span></summary>
                  <div class="portions" data-portions></div>
                </details>
                <details class="rfold" data-rfold="grades">
                  <summary class="rfoldhd"><span class="sechd">${icon("bowl")}进货 · 米与骨<span class="sechint" data-gradesum></span></span><span class="rfoldhint">点开</span></summary>
                  <div class="grades" data-grades></div>
                </details>
                <details class="rfold" data-rfold="signature">
                  <summary class="rfoldhd"><span class="sechd">${icon("star")}招牌 · 门口立一块<span class="sechint" data-sigsum></span></span><span class="rfoldhint">点开</span></summary>
                  <div class="lmeta" data-sigscope>${SIGNATURE_SCOPE_WORDS}</div>
                  <div data-signature></div>
                </details>
              </div>
            </div>
          </div>
          <div class="rsubp" data-rsubpane="heat" role="tabpanel" hidden>
            <button type="button" class="beatopen" data-beat-open>
              <span class="beatopentt">做这一锅</span>
              <span class="beatopenhint">煸干水分 · 爆炒 5–6 秒 · 汤 80–100℃</span>
            </button>
            <details class="beatfold" data-beatfold open>
              <summary class="beatfoldhd">
                <span class="beatfoldtt">三拍做粉 · 煸 / 炒 / 汤</span>
                <span class="beatfoldhint">点开填三段读数</span>
              </summary>
              <div data-body="beat"></div>
            </details>
          </div>
          <div class="rsubp" data-rsubpane="flour" role="tabpanel" hidden>
            <div class="sechd">${icon("bowl")}粉型 · 卖哪种粉<span class="sechint" data-noodlesum></span></div>
            <div class="noodles" data-noodles></div>
            <div class="sliders" data-sliders="noodle">
              <details class="rfold" data-rfold="noodles">
                <summary class="rfoldhd"><span class="sechd">${icon("pan")}米粉 · 5 参</span><span class="rfoldhint">点开</span></summary>
                ${sliderRows("noodle", NOODLE_DEFS)}
              </details>
            </div>
          </div>
          <div class="rsubp" data-rsubpane="price" role="tabpanel" hidden>
            <div class="sechd">${icon("coin")}售价 · 客单价</div>
            <label class="sl"><span class="slk">每碗</span><input type="range" min="6" max="25" step="1" data-price><b data-pricev>12</b></label>
            <div class="rline" data-rline></div>
          </div>
        </section>
  `;
}

export function renderRecipe(s: GameState, score: RecipeScore, ctx: RecipeCtx): void {
  const { wrap, priceInput, priceV, scoreBig, gradeEl, subList, econ2, flavorsEl, pairsEl, qualityEl,
    gradesEl, gradeSumEl, sigEl, sigSumEl, dishNameEl, dishNoteEl, keys, caches } = ctx;
      (["soup", "noodle"] as const).forEach((group) => {
        const defs = group === "soup" ? SOUP_DEFS : NOODLE_DEFS;
        const values = group === "soup" ? s.recipe.soup : s.recipe.noodle;
        defs.forEach((d, i) => {
          const input = wrap.querySelector<HTMLInputElement>(`[data-param="${group}:${i}"]`);
          if (input) {
            if (document.activeElement !== input) {
              input.value = String(values[i] ?? d.min);
            }
            input.min = String(d.min);
            input.max = String(d.max);
          }
          const label = wrap.querySelector<HTMLElement>(`[data-slval="${group}:${i}"]`);
          if (label) label.textContent = String(Math.round(values[i] ?? 0));
        });
      });
      if (document.activeElement !== priceInput) priceInput.value = String(s.price);
      priceV.textContent = `¥${s.price}`;
      renderMenu(s, ctx);
    renderMains(s, ctx);
      renderPortions(s, ctx);
      renderBases(s, ctx);
      renderNoodles(s, ctx);
      // 这碗粉叫什么（P43）：四轴（做法×主料×粉型×加料）从当前配置推出来，评语按分数 5 档
      const dishKey = `${dishNameOf(s)}|${score.total}`;
      if (dishKey !== caches.dish) {
        caches.dish = dishKey;
        const note = dishNoteOf(score.total);
        dishNameEl.textContent = dishNameOf(s);
        dishNoteEl.textContent = `${note.word} —— ${note.line}`;
      }
      scoreBig.textContent = String(score.total);
      gradeEl.textContent = score.grade;
      gradeEl.className = `grade g${score.grade}`;
      const suggested = suggestPriceWithMain(s.main, s.portion);
      // 毛利按「实收价」算：三两加 ¥2 是收进来的钱，不能只拿菜单价减成本
      const realMargin = bowlPriceOf(s) - score.cost;
      // 批 MB75′：手机版顶部的四维行 + 售价/成本行（只在这两处元素存在时写，桌面版没它们）
      const rdimsEl = wrap.querySelector<HTMLElement>("[data-rdims]");
      if (rdimsEl) {
        rdimsEl.textContent = `汤 ${Math.round(score.soup)} · 粉 ${Math.round(score.noodle)} · 魅 ${Math.round(score.charm)} · 门店 ${Math.round(score.storeScore)}`;
      }
      const rlineEl = wrap.querySelector<HTMLElement>("[data-rline]");
      if (rlineEl) {
        rlineEl.textContent = `成本 ¥${score.cost.toFixed(1)} · 毛利 ¥${realMargin.toFixed(1)} · 参考价 ¥${suggested}`;
      }
      // 批 MB79′：四子页签 —— 顶部摘要（老友粉 · 68 B 来自 state）与「还差 N 分到 70」一行（随分数变）
      const rheadScoreEl = wrap.querySelector<HTMLElement>("[data-rheadscore]");
      if (rheadScoreEl) rheadScoreEl.textContent = String(score.total);
      const rheadGradeEl = wrap.querySelector<HTMLElement>("[data-rheadgrade]");
      if (rheadGradeEl) rheadGradeEl.textContent = score.grade;
      const rneedEl = wrap.querySelector<HTMLElement>("[data-rneed]");
      if (rneedEl) {
        const need = Math.max(0, 70 - Math.round(score.total));
        rneedEl.textContent = need > 0 ? `还差 ${need} 分到 70` : "已达标 70 分";
      }
      const gKey = `${s.rice}|${s.bone}`;
      const qualityKey = `${s.quality ?? "plain"}|${Math.floor(s.cash / 1000)}`;
      if (gKey !== caches.grade) {
        caches.grade = gKey;
        gradesEl.innerHTML = gradesHtml(s);
        gradeSumEl.textContent = ` ${gradeSummary(s)}`;
      }
      // 招牌（批 BI′）：挂了几块 / 段位 / 钱档三样都读 —— 挂上那一刻与「钱终于够了」
      // 那一刻都要重画（缓存键自己一个变量，不占 `keys.recipe`，那是子项的分）。
      const sigK = `${(s.signature ?? []).join(",")}|${s.gradeLevel}|${Math.floor(s.cash / 100)}`;
      if (sigK !== caches.sig) {
        caches.sig = sigK;
        sigEl.innerHTML = signatureRowsHtml(s);
        sigSumEl.textContent = ` ${signatureSummary(s)}`;
      }
      const fKey = `${s.noodle}|${s.recipe.toppings.join(",")}`;
      if (fKey !== caches.flavor) {
        caches.flavor = fKey;
        flavorsEl.innerHTML = flavorBoxHtml(s);
        pairsEl.innerHTML = pairBoxHtml(s);
      }
      if (qualityKey !== caches.quality) {
        caches.quality = qualityKey;
        qualityEl.innerHTML = qualityBoxHtml(s);
      }
      econ2.innerHTML = `魅力 <b>${score.charm}</b> · 性价比 <b>${score.valueScore}</b><br>成本 ¥${score.cost.toFixed(1)} · 实收 ¥${bowlPriceOf(s).toFixed(0)} · 毛利 ¥${realMargin.toFixed(1)}<br>建议卖 ¥${suggested}<br>门店吸引力 <b>${score.storeScore}</b>`;
      const subKey = score.subs.map((x) => Math.round(x.value)).join(",");
      if (keys.recipe !== subKey) {
        keys.recipe = subKey;
        subList.innerHTML = score.subs
          .map(
            (x) =>
              `<div class="subrow"><span>${x.label}</span><span class="sbar"><i class="${x.group}" style="width:${Math.round(x.value)}%"></i></span><b>${Math.round(x.value)}</b></div>`,
          )
          .join("");
      }
      return;
}

export function renderBases(s: GameState, ctx: RecipeCtx): void {    const views = soupBaseViews(s);
  const { basesEl, baseSumEl, brothEl, deltaEl, stepHeldEl, caches } = ctx;
    const key = views.map((v) => `${v.def.id}:${v.on ? 1 : 0}:${v.unlocked ? 1 : 0}`).join(",");
    const lock = soupBaseLockWords(s);
    baseSumEl.textContent = ` ${soupBaseSummary(s)}`;
    baseSumEl.title = lock;
    brothEl.textContent = soupBrothWords();
    const deltaWords = soupDeltaWords(s);
    deltaEl.textContent = deltaWords;
    deltaEl.hidden = deltaWords === "";
    // 工序反馈（批 AC′，解 P398）：三道里谁最慢就是谁卡着，与出碗速度共用同一个事实
    stepHeldEl.textContent = soupStagesWords(s);
    if (key === caches.base) return;
    caches.base = key;
    basesEl.innerHTML = views
      .map((v) => {
        const cls = ["ncard", "bcard"];
        if (v.on) cls.push("on");
        if (!v.unlocked) cls.push("locked");
        const delta = [
          v.def.soupDelta === 0 ? "汤底不动" : `汤底 +${v.def.soupDelta}`,
          v.def.costDelta === 0 ? "料钱不动" : `料钱 +¥${v.def.costDelta}`,
        ];
        const foot = v.unlocked
          ? `<span class="nfit">${delta.join(" · ")}</span>`
          : `<span class="nfit">还差 ${v.short} 位客人</span>`;
        return `<button type="button" class="${cls.join(" ")}" data-act="setbase" data-id="${v.def.id}" ${v.unlocked ? "" : "disabled"} title="${v.def.why}">
          <span class="nname">${v.def.name}</span>
          <span class="btag">骨汤 + ${v.def.extra}</span>
          ${foot}
          <span class="nline">${v.def.look}</span>
        </button>`;
      })
      .join("");
  }


export function renderNoodles(s: GameState, ctx: RecipeCtx): void {
  const { noodlesEl, noodleSumEl, caches } = ctx;
    const views = noodleViews(s);
    const key = views
      .map((v) => `${v.def.id}:${v.on ? 1 : 0}:${v.unlocked ? 1 : 0}:${v.fit}:${v.seasonFactor}`)
      .join(",");
    noodleSumEl.textContent = ` ${noodleSummary(s)}`;
    if (key === caches.noodle) return;
    caches.noodle = key;
    noodlesEl.innerHTML = views
      .map((v) => {
        const cls = ["ncard"];
        if (v.on) cls.push("on");
        if (!v.unlocked) cls.push("locked");
        const seasonTag = v.def.season
          ? v.inSeason
            ? `<b class="ntag hot">当季 ×1.15</b>`
            : `<b class="ntag cold">反季 ×0.85</b>`
          : `<b class="ntag all">全年</b>`;
        const foot = v.unlocked
          ? `<span class="nfit">契合 <b>${v.fit}%</b></span>`
          : `<span class="nfit">还差 ${v.short} 位客人</span>`;
        return `<button type="button" class="${cls.join(" ")}" data-act="setnoodle" data-id="${v.def.id}" ${v.unlocked ? "" : "disabled"}>
          <span class="nname">${v.def.name}</span>
          ${seasonTag}
          ${foot}
          <span class="nline">${v.def.line}</span>
        </button>`;
      })
      .join("");
  }

  /**
   * 主料卡片（P46）：老友粉的菜单是按主料分行的 —— 老友粉 / 老友猪杂粉 /
   * 老友牛肉粉 / 老友牛腩粉…… 所以主料不是滑块，是十张能点的卡。
   * 每张卡说清：料钱贵多少、建议加价多少、满意加多少、还差几位客人。
   */

export function renderMains(s: GameState, ctx: RecipeCtx): void {
  const { mainsEl, mainSumEl, caches } = ctx;
    const views = mainViews(s);
    const key = views
      .map((v) => `${v.def.id}:${v.on ? 1 : 0}:${v.unlocked ? 1 : 0}`)
      .join(",");
    mainSumEl.textContent = ` ${mainSummary(s)}`;
    if (key === caches.main) return;
    caches.main = key;
    mainsEl.innerHTML = views
      .map((v) => {
        const cls = ["ncard", "mcard"];
        if (v.on) cls.push("on");
        if (!v.unlocked) cls.push("locked");
        const money = v.def.costYuan === 0 ? "不额外花料钱" : `料钱 ${v.def.costYuan > 0 ? "+" : "−"}¥${Math.abs(v.def.costYuan).toFixed(1)}`;
        const suggest =
          v.def.suggestAddYuan === 0
            ? "建议价照旧"
            : `建议加价 ${v.def.suggestAddYuan > 0 ? "+" : "−"}¥${Math.abs(v.def.suggestAddYuan)}`;
        const foot = v.unlocked
          ? `<span class="nfit">${money} · ${suggest}</span>`
          : `<span class="nfit">还差 ${v.short} 位客人</span>`;
        return `<button type="button" class="${cls.join(" ")}" data-act="setmain" data-id="${v.def.id}" ${v.unlocked ? "" : "disabled"}>
          <span class="nname">${v.def.name}</span>
          ${v.def.satBonus > 0 ? `<b class="ntag hot">满意 +${v.def.satBonus}</b>` : `<b class="ntag all">基础</b>`}
          ${foot}
          <span class="nline">${v.def.line}</span>
        </button>`;
      })
      .join("");
  }

  /**
   * 菜单（P47）：同时卖几款。
   *
   * 开罗的售卖机上挂一排券，客人自己挑一款买票（help.txt `Staff 3`），
   * 店铺人气按菜单里所有款聚合（`Shop Stats`）。这里的卡片就是那排券：
   * 点一张切过去编辑它，上架/下架决定客人今天买不买得到。
   */
  /**
   * 一款的「方子」那一行（A6）。
   *
   * 没定过：四个小印章按钮，人情/钱不够就灰掉并在 title 里写原因；
   * 定过：只显示那个印章和方子名 —— 一锅只定一条，定了就不再给别的选项。
   */

export function renderPortions(s: GameState, ctx: RecipeCtx): void {
  const { portionsEl, portionSumEl, caches } = ctx;
    const size = portionOf(s.portion).size;
    portionSumEl.textContent = ` ${portionSummary(s)}`;
    if (size === caches.portion) return;
    caches.portion = size;
    portionsEl.innerHTML = PORTIONS.map((p) => {
      const on = p.size === size;
      const foot =
        p.priceDelta === 0
          ? "菜单价就是这个"
          : `成本 +¥${p.costYuan.toFixed(1)} · 卖价 +¥${p.priceDelta} · 出碗慢 ${Math.round((p.serveFactor - 1) * 100)}%`;
      return `<button type="button" class="pbtn${on ? " on" : ""}" data-act="setportion" data-id="${p.size}">
        <b>${p.name}</b><span>${foot}</span>
      </button>`;
    }).join("");
  }


export function renderMenu(s: GameState, ctx: RecipeCtx): void {
  const { menuEl, menuSumEl, caches } = ctx;
    const views = menuViews(s);
    /* 批 P1-2026-12-14（P1-D05）：缓存键里没有**分数**，所以拨滑杆后菜单卡上的
       「味道 66」不会重画（实测：大分数已 52、菜单卡还是 66，切页签才对）。
       把每款的 `score.total + grade + 四维读数` 并进键里 —— 分数一动就重画，其余时候仍然不重画。
       本仓踩过 13 次的老坑（新字段进了状态没进 key），这次连同四维一起钉住。 */
    const scoreKey = views
      .map((v) => `${Math.round(v.score.total)}${v.score.grade}:${v.score.subs.map((x) => Math.round(x.value)).join("/")}:${v.item.recipe.toppings.join("-")}`)
      .join(",");
    const key = `${views.map((v) => `${v.item.id}:${v.item.on ? 1 : 0}:${v.editing ? 1 : 0}:${v.item.price}:${v.sold}`).join(",")}|${views.map((v) => s.menuAlias?.[String(v.item.id)] ?? "").join(",")}|${s.gradeLevel}|${views.map((v) => v.item.master ?? "").join(",")}|${s.favor}|${s.cash}|${views.map((v) => `${v.item.main}${v.item.noodle}${v.item.portion}:${v.item.recipe.toppings.join("-")}:${v.item.recipe.base ?? ""}`).join(",")}|${scoreKey}`;
    menuSumEl.textContent = ` ${menuSummary(s)}`;
    if (key === caches.menu) return;
    caches.menu = key;
    const cards = views
      .map((v) => {
        const cls = ["dcard"];
        if (v.item.on) cls.push("on");
        if (v.editing) cls.push("editing");
        const sold = v.sold > 0 ? `已卖 ${v.sold} 碗` : "还没开张";
        return `<div class="${cls.join(" ")}">
          <button type="button" class="dhead" data-act="pickdish" data-id="${v.index}">
            <span class="nname">${dishNameOfItem(s, v.item)}</span>
            <b class="dprice">¥${v.price}</b>
          </button>
          <label class="drename" title="自己起个名，八个字以内；留空改回系统名"><span>叫</span><input type="text" maxlength="8" data-rename="${v.item.id}" value="${escAttr(dishNameOfItem(s, v.item))}"></label>
          ${isHouseBowl(v.item) ? '<span class="dmine" title="老友猪杂伊面 —— 南宁最家常的一碗，也是老板自己想吃的那碗">老板那碗</span>' : ""}
          ${baseBadge(v.item)}
          <span class="nfit">味道 ${Math.round(v.score.total)} · ${v.score.grade} · ${sold}</span>
          <span class="ntier" title="四维九档：客人怎么评价这一碗">${tierLine(v.item, v.score)}</span>
          <div class="dacts">
            <button type="button" class="dbtn${v.item.on ? " on" : ""}" data-act="toggledish" data-id="${v.index}" ${v.canToggle ? "" : "disabled"}>${v.item.on ? "在架" : "下架"}</button>
            <button type="button" class="dbtn" data-act="sellrecipe" data-id="${v.index}" ${v.canRemove ? "" : "disabled"} title="转手给别人，换人情">转手</button>
          </div>
          ${masterRow(s, v.item, v.index)}
        </div>`;
      })
      .join("");
    const cap = menuCap(s);
    const full = views.length >= cap;
    const addLabel = full ? `菜单位满了（${views.length}/${cap}）· 评到第 ${s.gradeLevel + 2} 段再挂一款` : `＋ 加一款（照着这碗改）`;
    menuEl.innerHTML = `${cards}<button type="button" class="dcard add" data-act="adddish" ${full ? "disabled" : ""}>${addLabel}</button>`;
  }

  /** 份量（P46）：店里的原话就是「二两还是三两」 */

  function baseBadge(item: MenuItem): string {
    const def = soupBaseById(item.recipe?.base);
    const cls = def.id === DEFAULT_SOUP_BASE ? "dbase muted" : "dbase";
    return `<span class="${cls}" title="这一款打底：骨汤 + ${def.extra}">骨汤+${def.extra}</span>`;
  }


  function masterRow(s: GameState, item: MenuItem, index: number): string {
    const cur = masterOf(item);
    if (cur) {
      return `<div class="macts done" title="${cur.line}｜${cur.what}"><span class="mseal">${cur.seal}</span><span class="mname">${cur.name}</span></div>`;
    }
    const views = masterViews(s, item);
    const chips = views
      .map((v) => {
        const cost = [v.def.favorCost > 0 ? `人情 ${v.def.favorCost}` : "", v.def.costYuan > 0 ? `¥${v.def.costYuan}` : ""]
          .filter(Boolean)
          .join(" · ");
        const tip = `${v.def.name}：${v.def.what}（要 ${cost || "不花钱"}）`;
        return `<button type="button" class="mact" data-act="master" data-id="${index}|${v.def.id}" ${v.affordable ? "" : "disabled"} title="${tip}"><span class="mseal">${v.def.seal}</span></button>`;
      })
      .join("");
    return `<div class="macts"><span class="mlead" title="师傅定的方子一锅只能定一条，定了不能改">请师傅定</span>${chips}</div>`;
  }
