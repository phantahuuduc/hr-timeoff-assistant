"""Chạy toàn bộ kiểm tra của module trên máy cá nhân, giống CI (HTA-60).

Truy vết: HTA-60 → góp ý mentor 22/12/2026 → AGENTS.md mục 9.4, Quy_Trinh_Development mục 5.

Chỉ dùng thư viện chuẩn của Python, chạy được trên Windows, macOS và Linux:

    python tools/run_tests.py                  # đủ 3 phần: ruff, test thuần Python, test trong Odoo
    python tools/run_tests.py --fast           # bỏ phần Odoo, không cần Docker
    python tools/run_tests.py --tags hta_audit # chỉ một nhóm test Odoo (bảng nhãn ở AGENTS.md 9.4)
    python tools/run_tests.py --setup          # lần đầu: tạo .venv, cài ruff, bật hook kiểm tra commit

Trên Windows bấm đúp tools/run_tests.cmd cũng được.

Vì sao gọi lệnh bằng danh sách tham số thay vì chuỗi shell: Git Bash trên Windows tự đổi
``/hr_timeoff_assistant`` thành đường dẫn Windows, Odoo chạy 0 ca mà vẫn báo xong (AGENTS.md 9.6).
Ngoài ra script coi "0 ca" là lỗi, kể cả khi Odoo báo thành công.
"""
from __future__ import annotations

import argparse
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / "hr_timeoff_assistant"
LOG = ROOT / "run_tests.log"  # *.log đã nằm trong .gitignore
VENV = ROOT / ".venv"
TEST_DB = "hta_test"  # AGENTS.md mục 5: chỉ dùng cơ sở dữ liệu tên bắt đầu bằng hta
RESULT = re.compile(r"odoo\.tests\.result: (\d+) failed, (\d+) error\(s\) of (\d+) tests")

_log = None


def say(text: str = "") -> None:
    print(text, flush=True)
    _log.write(text + "\n")
    _log.flush()


def run(args: list[str], cwd: Path = ROOT, check: bool = True) -> tuple[int, str]:
    """Chạy một lệnh, hiện và ghi log từng dòng, trả (mã thoát, toàn bộ đầu ra)."""
    say("> " + " ".join(args))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", MSYS_NO_PATHCONV="1")
    proc = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    lines = []
    for line in proc.stdout:
        line = line.rstrip("\n")
        lines.append(line)
        say(line)
    code = proc.wait()
    if check and code != 0:
        raise Failure(f"Lệnh lỗi (mã {code}): {' '.join(args)}")
    return code, "\n".join(lines)


class Failure(Exception):
    pass


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def python_for_tools() -> str:
    """Python trong .venv nếu đã có (có ruff), không thì chính Python đang chạy script."""
    return str(venv_python()) if venv_python().exists() else sys.executable


# ------------------------------------------------------------------ các phần


def setup() -> None:
    say("=== Chuẩn bị máy (chỉ cần làm một lần) ===")
    if not venv_python().exists():
        run([sys.executable, "-m", "venv", str(VENV)])
    # Thử lại nhiều lần và chờ lâu: mạng chập chờn làm pip báo nhầm lỗi xung đột phiên bản.
    run([str(venv_python()), "-m", "pip", "install", "--quiet", "--retries", "10", "--timeout", "60",
         "-r", str(ROOT / "requirements-dev.txt")])
    if (ROOT / ".git").exists():
        run(["git", "config", "core.hooksPath", "tools/git-hooks"])
        say("Đã bật hook kiểm tra thông điệp commit (tools/git-hooks/commit-msg).")
    else:
        # Mã tải dạng zip hoặc bản chép không có .git: vẫn chạy test được, chỉ không có hook.
        say("Thư mục này không phải repo git, bỏ qua bước bật hook commit.")


def check_ruff() -> None:
    say("\n=== 1/3  Kiểm tra mã (ruff) ===")
    py = python_for_tools()
    if subprocess.run([py, "-m", "ruff", "--version"], capture_output=True).returncode != 0:
        raise Failure("Chưa có ruff. Chạy một lần: python tools/run_tests.py --setup")
    run([py, "-m", "ruff", "check", "hr_timeoff_assistant"])


def check_pure_python() -> None:
    say("\n=== 2/3  Test thuần Python (không cần Docker) ===")
    py = python_for_tools()
    _, out1 = run([py, "-m", "unittest", "discover", "-s", "leave_rules/tests", "-t", "."], cwd=MODULE / "services" / "domain")
    _, out2 = run([py, "-m", "unittest", "discover", "-s", "services/tests", "-t", "."], cwd=MODULE)
    for name, out in (("leave_rules", out1), ("services/tests", out2)):
        ran = re.search(r"^Ran (\d+) tests?", out, re.M)
        if not ran or int(ran.group(1)) == 0:
            raise Failure(f"Bộ {name} không chạy ca nào: kiểm tra lại thư mục và Python.")
        say(f"Bộ {name}: {ran.group(1)} ca đạt.")


def ensure_env_file() -> None:
    env_file = ROOT / ".env"
    if env_file.exists():
        return
    # docker-compose.yml đọc DB_PASSWORD từ .env; khóa API để trống vì test dùng FakeLlmClient.
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    text = re.sub(r"^DB_PASSWORD=.*$", f"DB_PASSWORD={secrets.token_urlsafe(18)}", text, flags=re.M)
    env_file.write_text(text, encoding="utf-8", newline="\n")
    say("Đã tạo .env với mật khẩu cơ sở dữ liệu ngẫu nhiên (không commit tệp này).")


def check_odoo(tags: str) -> None:
    say("\n=== 3/3  Test trong Odoo 19 (Docker) ===")
    if not shutil.which("docker"):
        raise Failure("Không thấy lệnh docker. Cài và mở Docker Desktop, hoặc chạy với --fast.")
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        raise Failure("Docker chưa chạy. Mở Docker Desktop, chờ báo 'Engine running' rồi chạy lại.")
    ensure_env_file()
    run(["docker", "compose", "build", "odoo"])
    run(["docker", "compose", "up", "-d", "db"])
    wait_for_db()
    drop_test_db()
    started = time.monotonic()
    # run --rm chứ không exec (AGENTS.md mục 5); run không mở cổng 8069 nên không đụng Odoo đang chạy.
    code, out = run(["docker", "compose", "run", "--rm", "odoo", "odoo", "-d", TEST_DB,
                     "-i", "hr_timeoff_assistant", "--test-enable", "--test-tags", tags,
                     "--stop-after-init", "--log-level=test"], check=False)
    drop_test_db()
    found = RESULT.findall(out)
    if not found:
        raise Failure("Không thấy dòng tổng kết của Odoo (odoo.tests.result). Xem run_tests.log.")
    failed, errors, total = map(int, found[-1])
    if total == 0:
        raise Failure(f"Odoo chạy 0 ca với --test-tags {tags}. Kiểm tra lại nhãn (AGENTS.md 9.4).")
    if code != 0 or failed or errors:
        raise Failure(f"Test Odoo hỏng: {failed} ca sai, {errors} ca lỗi trên {total} ca.")
    say(f"Test Odoo: {total} ca đạt trong {int(time.monotonic() - started)} giây.")


def wait_for_db() -> None:
    for _ in range(30):
        ok = subprocess.run(["docker", "compose", "exec", "-T", "db", "pg_isready", "-U", "odoo"],
                            cwd=ROOT, capture_output=True).returncode == 0
        if ok:
            return
        time.sleep(2)
    raise Failure("PostgreSQL chưa sẵn sàng sau 60 giây. Xem: docker compose logs db")


def drop_test_db() -> None:
    # Cơ sở dữ liệu test cũ còn sót thì -i sẽ cập nhật đè, kết quả không sạch.
    # --force: Odoo đang mở để dùng (docker compose up) giữ kết nối tới mọi cơ sở dữ liệu, dropdb thường bị từ chối.
    run(["docker", "compose", "exec", "-T", "db", "dropdb", "-U", "odoo", "--if-exists", "--force", TEST_DB], check=False)


# ------------------------------------------------------------------ chạy


def main() -> int:
    global _log
    parser = argparse.ArgumentParser(description="Chạy kiểm tra của hr_timeoff_assistant trên máy cá nhân.")
    parser.add_argument("--setup", action="store_true", help="tạo .venv, cài ruff, bật hook kiểm tra commit")
    parser.add_argument("--fast", action="store_true", help="bỏ phần test trong Odoo (không cần Docker)")
    parser.add_argument("--tags", default="/hr_timeoff_assistant", help="nhãn test Odoo, mặc định toàn bộ")
    args = parser.parse_args()

    _log = LOG.open("w", encoding="utf-8")
    say(f"Bắt đầu {time.strftime('%Y-%m-%d %H:%M:%S')} — Python {sys.version.split()[0]} — {sys.platform}")
    if sys.version_info < (3, 10):
        say("Cần Python 3.10 trở lên (nhóm dùng 3.12, giống ảnh odoo:19.0).")
        return 1
    try:
        if args.setup:
            setup()
        check_ruff()
        check_pure_python()
        if args.fast:
            say("\nBỏ qua test trong Odoo (--fast). CI vẫn chạy phần này trên mọi PR.")
        else:
            check_odoo(args.tags)
    except Failure as exc:
        say(f"\nCHƯA ĐẠT: {exc}")
        say(f"Nhật ký đầy đủ: {LOG}")
        return 1
    say("\nĐẠT: mọi phần kiểm tra đều xanh.")
    say(f"Nhật ký: {LOG} — chép vào docs/testing/evidence/HTA-xx_ket_qua_test.txt khi mở PR.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
