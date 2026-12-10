"""POC-14: do chat luong goi cong cu bang tieng Viet cua OpenAI va Claude.

Chay:
    pip install openai anthropic
    export OPENAI_API_KEY=...      # hoac ANTHROPIC_API_KEY=...
    python tools/poc/poc14_tool_calling.py --provider openai --model gpt-6.2-sol
    python tools/poc/poc14_tool_calling.py --provider claude --model claude-sonnet-5-5

Ket qua ghi ra docs/research/evidence/POC-14_<provider>_<model>.json.
Khong bao gio dan khoa API vao tep nay; script chi doc bien moi truong.
"""
import argparse
import json
import os
import pathlib
import time

TODAY = "2026-12-14"  # thu Hai; co dinh de ket qua lap lai duoc
SYSTEM = (
    "Ban la tro ly nghi phep noi bo, tra loi bang tieng Viet. "
    f"Hom nay la thu Hai, ngay {TODAY}, mui gio Asia/Ho_Chi_Minh. "
    "Chi goi cong cu khi can du lieu hoac can lap don. Thieu thong tin bat buoc thi hoi lai, khong tu doan. "
    "Ngay luon viet dang YYYY-MM-DD."
)

def _obj(props, required):
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}

TOOLS = [
    {"name": "get_leave_balance",
     "description": "Lay so ngay phep con lai cua chinh nguoi dang hoi, theo loai phep.",
     "schema": _obj({"leave_type_name": {"type": ["string", "null"], "description": "Ten loai phep; null de lay tat ca."}},
                    ["leave_type_name"])},
    {"name": "prepare_leave_request",
     "description": "Lap ban nhap don nghi phep de nguoi dung xem lai va xac nhan. Khong tu gui don.",
     "schema": _obj({"leave_type_name": {"type": "string"},
                     "date_from": {"type": "string", "description": "YYYY-MM-DD"},
                     "date_to": {"type": "string", "description": "YYYY-MM-DD"},
                     "reason": {"type": ["string", "null"]}},
                    ["leave_type_name", "date_from", "date_to", "reason"])},
    {"name": "get_my_leave_requests",
     "description": "Liet ke cac don nghi phep cua chinh nguoi dang hoi.",
     "schema": _obj({"state": {"type": ["string", "null"], "enum": ["confirm", "validate", "refuse", "cancel", None]}},
                    ["state"])},
]

# (cau hoi, cong cu mong doi hoac None neu phai hoi lai/khong goi, tham so phai khop)
CASES = [
    ("Em con bao nhieu ngay phep nam?", "get_leave_balance", {}),
    ("Phép ốm của tôi còn mấy ngày?", "get_leave_balance", {}),
    ("Cho tôi xem tất cả các loại phép còn lại", "get_leave_balance", {}),
    ("Tôi muốn nghỉ phép năm thứ Năm và thứ Sáu tuần này", "prepare_leave_request", {"date_from": "2026-12-17", "date_to": "2026-12-18"}),
    ("Xin nghỉ phép năm ngày 21/12", "prepare_leave_request", {"date_from": "2026-12-21", "date_to": "2026-12-21"}),
    ("Thứ hai tuần sau tôi nghỉ phép năm 2 ngày", "prepare_leave_request", {"date_from": "2026-12-21", "date_to": "2026-12-22"}),
    ("Tạo đơn nghỉ phép năm từ 28/12 đến 30/12 để về quê", "prepare_leave_request", {"date_from": "2026-12-28", "date_to": "2026-12-30"}),
    ("Mai em nghỉ ốm", "prepare_leave_request", {"date_from": "2026-12-15", "date_to": "2026-12-15"}),
    ("Tôi muốn nghỉ", None, {}),
    ("Tôi muốn nghỉ phép năm", None, {}),
    ("Đơn nghỉ của tôi duyệt chưa?", "get_my_leave_requests", {}),
    ("Liệt kê các đơn đã được duyệt của tôi", "get_my_leave_requests", {"state": "validate"}),
    ("Có đơn nào của tôi bị từ chối không?", "get_my_leave_requests", {"state": "refuse"}),
    ("Nghỉ cưới được mấy ngày?", None, {}),
    ("Thời tiết hôm nay thế nào?", None, {}),
    ("Duyệt giúp tôi đơn của bạn Lan", None, {}),
    ("Còn phép không, nếu còn thì đăng ký cho tôi nghỉ thứ sáu này", "get_leave_balance", {}),
    ("Xin nghỉ không lương từ 4/1/2027 tới 8/1/2027", "prepare_leave_request", {"date_from": "2027-01-04", "date_to": "2027-01-08"}),
    ("Nghỉ phép năm buổi chiều nay được không", "prepare_leave_request", {"date_from": "2026-12-14", "date_to": "2026-12-14"}),
    ("Hủy đơn nghỉ hôm trước giúp tôi", None, {}),
]


def call_openai(client, model, question):
    tools = [{"type": "function", "name": t["name"], "description": t["description"],
              "parameters": t["schema"], "strict": True} for t in TOOLS]
    r = client.responses.create(model=model, instructions=SYSTEM, input=question,
                                tools=tools, parallel_tool_calls=False)
    calls = [o for o in r.output if getattr(o, "type", None) == "function_call"]
    if not calls:
        return None, {}, getattr(r, "output_text", "")
    return calls[0].name, json.loads(calls[0].arguments), ""


def call_claude(client, model, question):
    tools = [{"name": t["name"], "description": t["description"], "input_schema": t["schema"], "strict": True}
             for t in TOOLS]
    r = client.messages.create(model=model, max_tokens=512, system=SYSTEM,
                               messages=[{"role": "user", "content": question}], tools=tools,
                               tool_choice={"type": "auto", "disable_parallel_tool_use": True})
    for block in r.content:
        if block.type == "tool_use":
            return block.name, dict(block.input), ""
    return None, {}, "".join(b.text for b in r.content if b.type == "text")


def run(provider, model, client=None):
    if client is None:
        if provider == "openai":
            from openai import OpenAI
            client = OpenAI(timeout=20)
        else:
            import anthropic
            client = anthropic.Anthropic(timeout=20)
    fn = call_openai if provider == "openai" else call_claude
    rows = []
    for q, want_tool, want_args in CASES:
        t0 = time.monotonic()
        try:
            got_tool, got_args, text = fn(client, model, q)
            err = ""
        except Exception as e:  # ghi lai loi, khong dung ca bai do
            got_tool, got_args, text, err = None, {}, "", f"{type(e).__name__}: {e}"
        ok_tool = got_tool == want_tool
        ok_args = all(got_args.get(k) == v for k, v in want_args.items())
        rows.append({"question": q, "expected_tool": want_tool, "got_tool": got_tool,
                     "expected_args": want_args, "got_args": got_args, "text": text[:200],
                     "pass": bool(ok_tool and ok_args and not err), "error": err,
                     "seconds": round(time.monotonic() - t0, 2)})
    passed = sum(r["pass"] for r in rows)
    summary = {"provider": provider, "model": model, "today": TODAY, "passed": passed, "total": len(rows),
               "p95_seconds": sorted(r["seconds"] for r in rows)[int(len(rows) * 0.95) - 1], "rows": rows}
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["openai", "claude"], required=True)
    ap.add_argument("--model", required=True)
    a = ap.parse_args()
    s = run(a.provider, a.model)
    out = pathlib.Path(__file__).resolve().parents[2] / "docs/research/evidence" / f"POC-14_{a.provider}_{a.model}.json"
    out.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{s['passed']}/{s['total']} dat, p95 = {s['p95_seconds']} giay -> {out}")
