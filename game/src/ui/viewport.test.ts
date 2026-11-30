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

  /**
   * 批 BS′（解 P586）：竖版舞台的高度不再写死 1024，而是按视口比例算。
   *
   * 写死那会儿 390×844 只能吃到 693/844 = 82%（151px 黑边）。
   * 现在高度 = 576 × vh/vw，夹在 [576, PORTRAIT_MAX_H]。
   */
  describe("竖版舞台按视口比例（批 BS′，解 P586）", () => {
    it("375×667 → 1024（与批 BR′ 写死的数一致，老截图不受影响）", () => {
      expect(stageSizeOf("portrait", 375, 667)).toEqual({ w: 576, h: 1024 });
    });

    it("390×844 → 1246（844/390×576 = 1246.5，floor 取 1246）—— 黑边从 151px 收到 0", () => {
      const { w, h } = stageSizeOf("portrait", 390, 844);
      expect(w).toBe(576);
      expect(h).toBe(1246);
      const scale = fitScale(390, 844, 0, 0, w, h);
      // floor 之后宽度仍先撞墙：scale = 390/576
      expect(scale).toBeCloseTo(390 / 576, 6);
      // 占屏 100%：667 那档是 99.94%，这档 844 全用上
      expect((h * scale) / 844).toBeGreaterThan(0.99);
    });

    it("375×812（19.5:9 的 iPhone X 档）→ 1247", () => {
      expect(stageSizeOf("portrait", 375, 812).h).toBe(1247);
    });

    it("360×640（16:9 的安卓档）→ 1024 —— 与 375×667 不同宽高比、同一个舞台高", () => {
      expect(stageSizeOf("portrait", 360, 640).h).toBe(1024);
    });

    it("超高屏夹在 PORTRAIT_MAX_H = 1344 —— 舞台不能无限长，否则顶栏与底栏之间拉成真空", () => {
      // 360×1000 纯比例算出来是 1600，夹到 1344
      expect(stageSizeOf("portrait", 360, 1000).h).toBe(1344);
    });

    it("不传视口或有悖于竖屏时退回 576×1024（老调用点与老单测不受影响）", () => {
      expect(stageSizeOf("portrait")).toEqual({ w: 576, h: 1024 });
      expect(stageSizeOf("portrait", 0, 0)).toEqual({ w: 576, h: 1024 });
      // 传了横屏数也退回默认：stageSizeOf 只回答「这套舞台多大」，形态判定在 stageKindFor
      expect(stageSizeOf("portrait", 400, 300)).toEqual({ w: 576, h: 1024 });
    });

    it("横版舞台与视口无关（4:3 就该是 1024×768）", () => {
      expect(stageSizeOf("landscape", 390, 844)).toEqual({ w: 1024, h: 768 });
      expect(stageSizeOf("landscape", 1440, 900)).toEqual({ w: 1024, h: 768 });
    });

    it("画布高度恒为 576×0.75 = 432，舞台变长只长 HUD 余量（画面不许拉长）", () => {
      for (const [vw, vh] of [
        [375, 667],
        [390, 844],
        [360, 640],
      ] as const) {
        const { w, h } = stageSizeOf("portrait", vw, vh);
        expect(w * 0.75).toBeCloseTo(432, 6);
        expect(h).toBeGreaterThanOrEqual(Math.round(w * 0.75));
      }
    });
  });
});
