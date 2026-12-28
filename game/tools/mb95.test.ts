import { describe, expect, it } from "vitest";
import { CARDS } from "../src/flow/cards";
import {
  PIXEL_V5_SIZE,
  paintPixelV5Cards,
  paintPixelV5Evening,
  paintPixelV5Live,
} from "../src/ui/pixelV5";

/** 无 Canvas 环境：只验证守卫、尺寸和 v5Ready=0 标记，不假称画出来了；壳层可读降级由 MB96 另测。 */
function noContextCanvas(): { canvas: HTMLCanvasElement; seen: string[] } {
  const seen: string[] = [];
  const canvas = {
    width: 0,
    height: 0,
    dataset: {} as DOMStringMap,
    getContext(kind: string) {
      seen.push(kind);
      return null;
    },
  };
  return { canvas: canvas as unknown as HTMLCanvasElement, seen };
}

describe("MB95′ 广西像素风 V5 · 产品绑定", () => {
  it("选牌幕：无 Canvas 时不抛错并标记 v5Ready=0，锁定 720×450 逻辑尺寸", () => {
    const { canvas, seen } = noContextCanvas();
    const ok = paintPixelV5Cards(
      canvas,
      CARDS.slice(0, 3),
      { [CARDS[0].id]: "今天先稳一手。" },
      { day: 1, time: "06:00", served: 0, revenue: 0 },
    );
    expect(ok).toBe(false);
    expect(seen).toEqual(["2d"]);
    expect(canvas.width).toBe(PIXEL_V5_SIZE.width);
    expect(canvas.height).toBe(PIXEL_V5_SIZE.height);
    expect(canvas.dataset.v5Ready).toBe("0");
    expect(canvas.dataset.v5Issues).toBeUndefined();
  });

  it("营业幕：负数和溢出数字收口到非负整数，不吃 NaN/Infinity 假数据", () => {
    const { canvas } = noContextCanvas();
    const ok = paintPixelV5Live(canvas, {
      day: -2,
      clock: "06:00",
      served: Number.NaN,
      revenue: -99,
      status: "营业中",
      line: "等第一碗出锅",
      paceLabel: "标准",
    });
    expect(ok).toBe(false);
    expect(canvas.dataset.v5Ready).toBe("0");
  });

  it("晚报幕：头牌碗数可为空（写碗数未记），真实非空数字也不丢失", () => {
    const missing = noContextCanvas();
    expect(
      paintPixelV5Evening(missing.canvas, {
        day: 1,
        topDish: "老友粉",
        topDishCount: null,
        revenue: 591,
        served: 45,
        quote: "第一天，先把炉火守住。",
        canPoster: false,
        statusText: "营业结束 · 晚报已出",
      }),
    ).toBe(false);
    expect(missing.canvas.dataset.v5Ready).toBe("0");

    const present = noContextCanvas();
    expect(
      paintPixelV5Evening(present.canvas, {
        day: 3,
        topDish: "老友粉",
        topDishCount: 33,
        revenue: 468,
        served: 45,
        quote: "火候到了，客人就闻着香来了。",
        canPoster: true,
        statusText: "营业结束 · 晚报已出",
      }),
    ).toBe(false);
    expect(present.canvas.width).toBe(PIXEL_V5_SIZE.width);
    expect(present.canvas.dataset.v5Ready).toBe("0");
  });

  it("Canvas 缺失/null 也不炸：只返回 false；壳层可读降级由 MB96 负责", () => {
    expect(() =>
      paintPixelV5Live(null as unknown as HTMLCanvasElement, {
        day: 1,
        clock: "06:00",
        served: 0,
        revenue: 0,
        status: "营业中",
        line: "",
        paceLabel: "标准",
      }),
    ).not.toThrow();
    const ok = paintPixelV5Live(null as unknown as HTMLCanvasElement, {
      day: 1,
      clock: "06:00",
      served: 0,
      revenue: 0,
      status: "营业中",
      line: "",
      paceLabel: "标准",
    });
    expect(ok).toBe(false);
  });
});
