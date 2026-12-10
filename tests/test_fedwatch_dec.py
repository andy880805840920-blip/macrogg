"""
2026-12：首頁「聯準會升降息」四顆 chip 從 12/1 起擷取失敗。

原因：當月（12 月）合約有 12/9 會議、市場押升一碼，整月平均 ≈ 4.07%，比中點 3.875% 高 0.19，
舊的「當月偏離中點 >0.15 就整批不採用」把正常報價判成壞資料。

    python tests/test_fedwatch_dec.py
"""
import datetime as dt
import pathlib
import sys
import types
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import yaml                                          # noqa: E402
from src.analysis import focus_today as ft           # noqa: E402

ok = True


def check(name, cond, detail=""):
    global ok
    print(f"{'通過' if cond else '失敗'}  {name}" + (f" — {detail}" if detail else ""))
    ok &= bool(cond)


FOMC = yaml.safe_load((ROOT / "config" / "focus.yaml").read_text(encoding="utf-8"))["fomc_dates"]
# 2026-12-09 實際的 5 日收盤（Yahoo ZQ 合約）
PX = {"Z26": 95.9325, "F27": 95.835, "G27": 95.67, "H27": 95.585, "J27": 95.48, "K27": 95.395,
      "M27": 95.33, "N27": 95.295, "Q27": 95.275, "U27": 95.27, "V27": 95.27, "X27": 95.31, "Z27": 95.355}


def fake_get(url):
    sym = unquote(url).split("/chart/")[1].split("?")[0]          # ZQZ26.CBT
    p = PX.get(sym[2:5])
    js = {"chart": {"result": [{"indicators": {"quote": [{"close": [p + 0.005, p] if p else []}]},
                                "meta": {}}] if p else []}}
    return types.SimpleNamespace(raise_for_status=lambda: None, json=lambda: js)


RS = {"DFEDTARL": [{"date": "2026-12-09", "value": 3.75}], "DFEDTARU": [{"date": "2026-12-09", "value": 4.0}]}
ft._ZQ_MEMO.clear()

# ① 當月容許差距
check("① 本月沒會議：0.15", ft.cur_month_tol("2027-02", FOMC) == 0.15)
t = ft.cur_month_tol("2026-12", FOMC)
check("① 12 月（9 日開會）：0.15＋0.5×22/31 ≈ 0.50", abs(t - (0.15 + 0.5 * 22 / 31)) < 1e-9, f"{t:.3f}")

# ② 會議當天：四顆都算得出來（舊版整批不採用）
r = ft.fedwatch_path(RS, {"fomc_dates": FOMC}, _get=fake_get, today=dt.date(2026, 12, 9))
check("② 12/9：算得出來", r is not None)
if r:
    nx = r["next"]
    check("② 下次會議 12/9：升一碼為主", nx["date"] == "2026-12-09" and nx["outcomes"][0][0] == 25
          and 0.85 < nx["outcomes"][0][1] < 0.97, str(nx["outcomes"]))
    check("② 三個節點：2026 年底、2027 年中、2027 年底", [h["label"] for h in r["horizons"]] == ["2026 年底", "2027 年中", "2027 年底"])

# ③ 會議開完、FRED 目標區間還沒更新：一樣算得出來
r2 = ft.fedwatch_path(RS, {"fomc_dates": FOMC}, _get=fake_get, today=dt.date(2026, 12, 10))
check("③ 12/10（FRED 還沒更新）：算得出來、下次是 1/27", r2 is not None and r2["next"]["date"] == "2027-01-27")
check("③ 2028 日程還沒公布：第三個節點補 2027 年 3 月", r2 is not None and
      [h["label"] for h in r2["horizons"]] == ["2027 年 3 月", "2027 年中", "2027 年底"],
      str(r2 and [h["label"] for h in r2["horizons"]]))

# ④ 真的壞掉還是擋得住：當月合約離譜
ft._ZQ_MEMO.clear()
PX["Z26"] = 94.9                                    # 隱含 5.1%：差 1.2 個百分點
check("④ 當月合約離譜（差 1.2）：仍整批不採用", ft.fedwatch_path(RS, {"fomc_dates": FOMC}, _get=fake_get,
                                                    today=dt.date(2026, 12, 9)) is None)
PX["Z26"] = 95.9325
check("④ 本月沒會議時照舊 0.15（2 月合約偏 0.2 不採用）",
      ft.cur_month_tol("2027-02", FOMC) < 0.2)

# ⑤ 抓不到時三顆仍標「至 X」
cs = ft.fw_chips(None, ft.fw_horizons(FOMC, dt.date(2026, 12, 10)))
check("⑤ 失敗也標節點", [c["label"] for c in cs[1:]] == ["至 2027 年 3 月（3/17）累計", "至 2027 年中（6/9）累計",
                                                     "至 2027 年底（12/8）累計"], str([c["label"] for c in cs]))
check("⑤ 沒給節點時退回原字樣", ft.fw_chips(None)[1]["label"] == "累計升降息幅度")

# ⑥ 節點規則：平常不變
check("⑥ 10 月：今年底、明年中、明年底（不插季末）",
      [l for _, l in ft.fw_horizons(FOMC, dt.date(2026, 10, 20))] == ["2026 年底", "2027 年中", "2027 年底"])

print()
print("全部通過" if ok else "有失敗")
sys.exit(0 if ok else 1)
