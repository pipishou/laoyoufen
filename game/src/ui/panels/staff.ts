import { specialtiesOfRole } from "../../data/specialty";
import { HIRE_FEE_RATE, MAX_STAFF, ROLE_LABEL, monthlyWageOf, nextStaffNeed, staffSlots } from "../../data/staff";
import { FINISH_SKILL_TOTAL, STAFF_SKILL_TOTAL } from "../../data/staff-skill";
import { crewFacts } from "../../sim/crew";
import { rallyMember, rallyViews, rallyWords } from "../../sim/rally";
import { specialtySummary } from "../../sim/specialty";
import { dailyWage } from "../../sim/staff";
import { growWords } from "../../sim/staff-grow";
import type { GameState } from "../../sim/state";
import { icon } from "../icons";
import { money } from "./shared";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 员工页。


export function staffHtml(s: GameState): string {
    const roster = s.staff.roster
      .map((m) => {
        const fatigueClass = m.fatigue >= 70 ? "hot" : m.fatigue >= 40 ? "warm" : "";
        return `<div class="lrow${m.resting ? " resting" : ""}">
          <div class="lname">${m.name}<span class="tag2">${ROLE_LABEL[m.role]}</span><span class="tag2">技能 ${m.skill}</span>${
            m.specialty ? `<span class="tag2 on">${specialtiesOfRole(m.role).find((d) => d.id === m.specialty)?.name ?? "专精"}</span>` : ""
          }</div>
          <div class="lmeta">日薪 ¥${m.wage}${m.resting ? " · 今天休息（半薪）" : ""}${
            m.specialty ? "" : ` · 能学：${specialtiesOfRole(m.role).map((d) => `${d.name}（${d.what}）`).join(" / ")}`
          }</div>
          <div class="lmeta grow" data-grow="${m.uid}">${growWords(m)}</div>
          <div class="fat"><i class="${fatigueClass}" style="width:${Math.min(100, m.fatigue)}%"></i></div>
          <div class="lbtns">${
            m.specialty
              ? ""
              : specialtiesOfRole(m.role)
                  .map(
                    (d) =>
                      `<button type="button" data-act="learn" data-id="${m.uid}|${d.id}" ${
                        s.favor < d.favorCost || s.cash < d.costYuan ? "disabled" : ""
                      } title="${d.line}">学${d.name}</button>`,
                  )
                  .join("")
          }
            <button type="button" data-act="rest" data-id="${m.uid}">${m.resting ? "复工" : "休息"}</button>
            <button type="button" class="danger" data-act="fire" data-id="${m.uid}">辞退</button>
          </div>
        </div>`;
      })
      .join("");

    /**
     * 批 V′（开罗 rally.txt：店员累了先闹一次）：顶到门槛不是立刻走人，
     * 先在这儿摆三条路 —— 卖个人情、加点工钱、让他歇两天。
     * 三条路的代价都写在同一行里，玩家不用去别处算。
     */
    const rallyWho = rallyMember(s);
    const rallyBlock = rallyWho
      ? `<div class="sec rallybox" data-rally="${rallyWho.uid}">
        <div class="sechd">${icon("staff")}${rallyWho.name} 想走了</div>
        <div class="sechint">${rallyWords(s)}</div>
        ${rallyViews(s)
          .map(
            (v) => `<div class="lrow${v.affordable ? "" : " locked"}">
            <div class="lname">${v.def.name}</div>
            <div class="lmeta">${v.def.what}｜${v.costText}${v.affordable ? "" : ` · ${v.reason}`}</div>
            <div class="lbtns"><button type="button" data-act="rally" data-id="${v.def.id}" ${
              v.affordable ? "" : "disabled"
            } title="${v.def.why}">${v.def.name}</button></div>
          </div>`,
          )
          .join("")}
        <div class="hint">今天不答话，人明天就走。</div>
      </div>`
      : "";

    const slots = staffSlots(s.totalCustomers);
    const nxt = nextStaffNeed(s.totalCustomers);
    const fullStaff = s.staff.roster.length >= slots;
    const cands = s.staff.candidates
      .map(
        (m) => `<div class="lrow">
          <div class="lname">${m.name}<span class="tag2">${ROLE_LABEL[m.role]}</span><span class="tag2">技能 ${m.skill}</span></div>
          <div class="lmeta">日薪 ¥${m.wage} · 介绍费 ¥${m.wage * HIRE_FEE_RATE} · 月薪约 ¥${monthlyWageOf(m.wage)}</div>
          <div class="lbtns"><button type="button" data-act="hire" data-id="${m.uid}" ${fullStaff ? "disabled" : ""}>雇佣</button></div>
        </div>`,
      )
      .join("");

    // 批 AR′/AS′：灶位与掌勺的人 —— 与店面页同一句，不各写一套
    const crew = crewFacts(s);
    const crewBlock =
      crew.idle > 0
        ? `<div class="crewbox" data-crew-idle>
            <div class="lmeta crewline">${crew.words}。</div>
            ${crew.why ? `<div class="lmeta crewwhy" data-crew-why>${crew.why}</div>` : ""}
            ${crew.cost ? `<div class="lmeta crewcost" data-crew-cost>${crew.cost}</div>` : ""}
          </div>`
        : "";
    return `<div class="sec">
        <div class="sechd">${icon("staff")}在职 ${s.staff.roster.length}/${slots} · 日薪 ${money(dailyWage(s))} · ${specialtySummary(s)}</div>
        ${crewBlock}
        ${roster || `<div class="empty2">还没雇人。你自己一个人炒锅，出碗 6 分钟。</div>`}
        ${rallyBlock}
        <div class="hint">${s.staff.lastEvent || "疲劳到 100 会辞职，记得安排休息。"} 人是一天一天熟起来的：四属性到门槛就自动学会手艺，不用点。${STAFF_SKILL_TOTAL} 项手艺、${FINISH_SKILL_TOTAL} 门毕业技（四属性都到 3 级才有）。</div>
      </div>
      <div class="sec">
        <div class="sechd">${icon("staff")}今日候选 · 每天换一批</div>
        ${cands || `<div class="empty2">今天没人来问工。</div>`}
        <div class="hint">${
          nxt
            ? `下一个人要累计接待 ${nxt.need} 位才肯来（还差 ${nxt.short} 位）。店里越忙，越招得到人。`
            : `人手已经招满 ${MAX_STAFF} 人。`
        }</div>
      </div>`;
  }
