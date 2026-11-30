/**
 * 双端适配的纯函数部分。
 *
 * 批 BJ′ 建这个文件测 `fitScale()`；批 BR′（解 P577）加了舞台形态
 * `stageKindFor()` / `stageSizeOf()`，一并在这里钉住。
 *
 * 这三样错了会以「点了没反应 / 画面被裁边 / 舞台上多出一条黑」的形式出现，最难查。
 * 不测 `initViewport()`：它整个是 DOM + 事件监听，靠 `tools/gate/bp_probe.py`
 * 与 `tools/gate/br_probe.py` 在真浏览器里量（探针量的是 getBoundingClientRect，含 transform）。
 */
import { describe, expect, it } from "vitest";
import { fitScale, stageKindFor, stageSizeOf } from "./viewport";

describe("视口适配（批 BJ′，解 P550）", () => {
  it("桌面 1440×900 无安全区：按高的 768 算，1.1719", () => {
    expect(fitScale(1440, 900)).toBeCloseTo(900 / 768, 4);
  });

  it("竖屏 360×640 无安全区：按宽的 1024 算，0.3516", () => {
    expect(fitScale(360, 640)).toBeCloseTo(360 / 1024, 4);
  });

  it("刘海机左右各 44px 且宽才是瓶颈：扣掉之后舞台更小，不会溢出被裁", () => {
    // 667×375 那档高才是瓶颈（375/768 < 667/1024），扣宽度看不出差别 ——
    // 所以这里用一个「宽是瓶颈」的竖屏尺寸，才测得到 padding 的影响。
    const withPad = fitScale(375, 800, 88, 0);
    const without = fitScale(375, 800, 0, 0);
    expect(withPad).toBeLessThan(without);
    expect(withPad).toBeCloseTo((375 - 88) / 1024, 4);
  });

  it("高才是瓶颈时，扣左右 padding 不改变结果（说明只扣该扣的那一边）", () => {
    expect(fitScale(667, 375, 88, 0)).toBeCloseTo(375 / 768, 4);
  });

  it("padding 比屏还大时不让它算出负数或 0（兜到下限 0.2）", () => {
    expect(fitScale(100, 100, 400, 400)).toBe(0.2);
  });

  it("超宽屏封顶 3 倍，别把像素糊成马赛克", () => {
    expect(fitScale(8000, 6000)).toBe(3);
  });

  it("同一组数算两次结果一致（缩放不能抖）", () => {
    expect(fitScale(375, 667, 0, 0)).toBe(fitScale(375, 667, 0, 0));
  });
});

describe("舞台形态（批 BR′，解 P577）", () => {
  it("手机竖屏一律 portrait —— 这是 42% → 100% 的那个开关", () => {
    expect(stageKindFor(375, 667)).toBe("portrait");
    expect(stageKindFor(360, 640)).toBe("portrait");
    expect(stageKindFor(390, 844)).toBe("portrait");
    expect(stageKindFor(430, 932)).toBe("portrait");
  });

  it("横屏一律 landscape（横版舞台本来就是这个比例）", () => {
    expect(stageKindFor(667, 375)).toBe("landscape");
    expect(stageKindFor(1440, 900)).toBe("landscape");
    expect(stageKindFor(1024, 768)).toBe("landscape");
  });

  it("平板竖屏 768×1024 仍是 landscape —— 它装得下，不做第二套布局（P566 已由底栏兜住）", () => {
    expect(stageKindFor(768, 1024)).toBe("landscape");
    expect(stageKindFor(820, 1180)).toBe("landscape");
  });

  it("宽度 767 / 768 是这条判据的边界（与 dockModeFor 的手机分界同一处）", () => {
    expect(stageKindFor(767, 1400)).toBe("portrait");
    expect(stageKindFor(768, 1400)).toBe("landscape");
  });

  it("正方形按横屏处理（vh > vw 才换装）—— 600×600 保持 4:3 舞台", () => {
    expect(stageKindFor(600, 600)).toBe("landscape");
  });

  it("竖版舞台是 576×1024（9:16），横版是 1024×768（4:3）", () => {
    expect(stageSizeOf("portrait")).toEqual({ w: 576, h: 1024 });
    expect(stageSizeOf("landscape")).toEqual({ w: 1024, h: 768 });
    // 9:16 这一条是「零黑边」的全部理由：375/667 = 0.5622，576/1024 = 0.5625
    expect(576 / 1024).toBeCloseTo(375 / 667, 3);
  });

  it("375×667 在竖版舞台上正好铺满（scale = 375/576，高度刚好 667）", () => {
    const { w, h } = stageSizeOf("portrait");
    const scale = fitScale(375, 667, 0, 0, w, h);
    expect(scale).toBeCloseTo(375 / 576, 4);
    expect(h * scale).toBeCloseTo(667, 0);
    // 占屏 100% —— 批 BP′ 时同一条判据只有 42.1%
    expect((h * scale) / 667).toBeGreaterThan(0.99);
  });

  it("同一尺寸两次调用一致（形态不能抖）", () => {
    expect(stageKindFor(375, 667)).toBe(stageKindFor(375, 667));
  });
});
