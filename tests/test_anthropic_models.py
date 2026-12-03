"""
2026-12：Claude Sonnet 4.5 退役（11/30）→ 改用 Sonnet 5.5；新一代模型的請求格式。

    python tests/test_anthropic_models.py
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from src.analysis import polish as P                 # noqa: E402
from src.analysis import focus_today as ft           # noqa: E402
from src.analysis import refunding_zh as rz          # noqa: E402
from src.analysis import forecasts as F              # noqa: E402

ok = True


def check(name, cond, detail=""):
    global ok
    print(f"{'通過' if cond else '失敗'}  {name}" + (f" — {detail}" if detail else ""))
    ok &= bool(cond)


# ① 不再用已退役的 Sonnet 4.5
left = [str(p.relative_to(ROOT)) for p in (ROOT / "src").rglob("*.py")
        if re.search(r"claude-sonnet-4-5", p.read_text(encoding="utf-8"))]
check("① 程式裡沒有 claude-sonnet-4-5", not left, str(left))
check("① 主軸／再融資／讀圖複讀改用 Sonnet 5.5",
      ft.FOCUS_MODEL == rz.MODEL == F.VISION_MODEL["anthropic"] == "claude-sonnet-5-5")

# ② 哪些算新一代
check("② Sonnet 5.5、Opus 4.7 是新一代", P.anthropic_new_gen("claude-sonnet-5-5") and P.anthropic_new_gen("claude-opus-4-7"))
check("② Haiku 4.5（含日期版）不是", not P.anthropic_new_gen("claude-haiku-4-5")
      and not P.anthropic_new_gen("claude-haiku-4-5-20251001"))

# ③ 請求內容
msgs = [{"role": "user", "content": "x"}]
b_new = P.anthropic_payload("claude-sonnet-5-5", msgs, 8000, system="s", temperature=0.3)
check("③ 新一代：不送 temperature、送 thinking between_tools", "temperature" not in b_new
      and b_new["thinking"] == {"type": "between_tools"} and b_new["system"] == "s")
b_old = P.anthropic_payload("claude-haiku-4-5", msgs, 8000, temperature=0.3)
check("③ Haiku 4.5：照舊送 temperature、不送 thinking", b_old["temperature"] == 0.3 and "thinking" not in b_old)

# ④ 回應：跳過 thinking 區塊
resp = {"content": [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": "答案"}]}
check("④ 第一塊是 thinking 也拿得到文字", P.anthropic_text(resp) == "答案")
check("④ 沒有內容回空字串", P.anthropic_text({}) == "")

# ⑤ 實際呼叫：攔下送出的內容
seen = {}


class R:
    status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return resp


_orig = P._http
P._http = lambda method, url, **kw: (seen.update(kw.get("json") or {}), R())[1]
out = P._post_anthropic("k", "claude-sonnet-5-5", "原文", system="s", temperature=0.3)
check("⑤ _post_anthropic：新一代不送 temperature、回文字", out == "答案" and "temperature" not in seen
      and seen.get("thinking") == {"type": "between_tools"})
P._http = _orig

print()
print("全部通過" if ok else "有失敗")
sys.exit(0 if ok else 1)
