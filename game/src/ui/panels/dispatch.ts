import { PanelActions } from "./types";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的点击分发。
//
// 这一层只做「按钮 → action」的映射，不认识任何 state；唯一要回写的界面状态是
// 「分店面板里选中的区县」，由 ctx 交回 panels.ts。

export interface DispatchCtx {
  /** 选中要开分店的区县（不存档：纯粹是「我正要在这儿开」的界面状态） */
  pickBranch(id: string): void;
  branchPick(): string;
}

export function dispatchClick(kind: string, id: string, actions: PanelActions, ctx: DispatchCtx): void {
  switch (kind) {
      case "hire":
        actions.hire(id);
        break;
      case "learn": {
        const [uid, sid] = String(id).split("|");
        actions.learnSpecialty(uid ?? "", sid ?? "");
        break;
      }
      case "fire":
        actions.fire(id);
        break;
      case "rest":
        actions.toggleRest(id);
        break;
      case "rally": {
        actions.rally(String(id));
        break;
      }
      case "buy":
        actions.buy(id);
        break;
      case "buyequip":
        actions.buyEquip(id);
        break;
      case "buycustom":
        actions.buyCustom(id);
        break;
      case "opensig":
        actions.openSignature(String(id));
        break;
      case "buildexpand":
        actions.buyExpand();
        break;
      case "contest":
        actions.enterContest(id);
        break;
      case "startarena":
        actions.startArena(id);
        break;
      case "tourney":
        actions.enterTourney(id);
        break;
      case "grade":
        actions.applyGrade();
        break;
      case "movedistrict":
        actions.moveDistrict(id);
        break;
      case "toggleside":
        actions.toggleSide(id);
        break;
      case "setbase":
        actions.setSoupBase(id);
        break;
      case "setnoodle":
        actions.setNoodle(id);
        break;
      case "setmain":
        actions.setMain(id);
        break;
      case "setportion":
        actions.setPortion(Number(id));
        break;
      case "mealdeal":
        actions.toggleMealDeal();
        break;
      case "drinktemp":
        actions.setDrinkTemp(id);
        break;
      case "pickdish":
        actions.pickDish(Number(id));
        break;
      case "adddish":
        actions.addDish();
        break;
      case "removedish":
        actions.removeDish(Number(id));
        break;
      case "sellrecipe":
        actions.sellRecipe(Number(id));
        break;
      case "buypack":
        actions.buyPack();
        break;
      case "rtchannel":
        actions.setRetailChannel(id);
        break;
      case "buyinvest":
        actions.buyInvest(String(id));
        break;
      case "cancelinvest":
        actions.cancelInvest(String(id));
        break;
      case "swapinvest": {
        // 批 BE′（解 P505）：data-id 形如「旧id|新id」——`|` 在门路 id 里不会出现
        const [from, to] = String(id).split("|");
        actions.swapInvest(String(from ?? ""), String(to ?? ""));
        break;
      }
      case "ledgermore":
      // 批 MB25′（解 P975）：账本页的提示行被点了 —— 收起 / 展开「街上听来的」
      actions.toggleLedgerMore();
      break;
    case "setfixture": {
        // data-id 形如「wok|door」：件 + 候选位（`|` 不会出现在这两类 id 里）
        const [fx, pos] = String(id).split("|");
        actions.setFixture(String(fx ?? ""), String(pos ?? ""));
        break;
      }
      case "buygood":
        actions.buyGood(String(id));
        break;
      case "buyperk":
        actions.buyPerk(String(id));
        break;
      case "rtprice": {
        const [goods, dir] = String(id).split("|");
        actions.stepRetailPrice(goods ?? "", Number(dir));
        break;
      }
      case "master": {
        // data-id 形如「0|cost_set」：款号 + 方子 id
        const [idx, mid] = String(id).split("|");
        actions.applyMaster(Number(idx), String(mid ?? ""));
        break;
      }
      case "usefavor":
        actions.useFavor(String(id));
        break;
      case "toggledish":
        actions.toggleDish(Number(id));
        break;
      case "pickbranch":
        // 批 BV′（解 P518）：选中的区原来挂在 mountPanels 的闭包里，现在由 ctx 回写
        ctx.pickBranch(id);
        actions.pickBranchDistrict(id);
        break;
      case "openbranch":
        actions.openBranch(id, ctx.branchPick());
        break;
      case "buystreet":
      actions.buyStreet(id);
      break;
    case "buygear":
      actions.buyGear(id);
      break;
    case "buystyle":
      actions.buyStyle(id);
      break;
    case "setstyle":
      actions.setStyle(id);
      break;
    case "buybowl":
      actions.buyBowl(id);
      break;
    case "skill":
      actions.learnSkill(id);
      break;
    case "quality":
      actions.setQuality(id);
      break;
    case "setbowl":
      actions.setBowl(id);
      break;
    case "setrice":
      actions.setRice(id);
      break;
    case "setbone":
      actions.setBone(id);
      break;
    case "takeover":
      actions.takeOver(id);
      break;
    case "closebranch":
        actions.closeBranch(id);
        break;
      case "restart":
        actions.restart();
        break;
      case "dismiss":
        actions.dismissReport();
        break;
      default:
        break;
  }
}
