#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bộ đánh giá chất lượng AI (mục 5). Chạy TAY, có giới hạn chi phí, KHÔNG chạy trong CI.

Ví dụ:
  # tự kiểm script, không tốn tiền, không cần Odoo
  python run_eval.py --suite all --backend mock

  # chạy thật vào Odoo đang chạy (gọi API AI thật ở phía Odoo)
  ODOO_URL=http://localhost:8069 ODOO_DB=hta ODOO_LOGIN=nv_a ODOO_PASSWORD=... \\
  python run_eval.py --suite golden --backend odoo --model-name <tên mô hình> --max-calls 60

Kết quả lưu JSON ở docs/testing/evidence/ kèm tên mô hình và ngày chạy để so sánh giữa các lần.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from http.cookiejar import CookieJar

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scoring  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATASETS = {'golden': 'golden_questions.jsonl', 'refusal': 'refusal_questions.jsonl',
            'tools': 'tool_calling.jsonl', 'intent': 'intent_labeled.jsonl'}
DEFAULT_OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'docs', 'testing', 'evidence'))


def load(suite):
    with open(os.path.join(HERE, 'datasets', DATASETS[suite]), encoding='utf-8') as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ----------------------------- backends ------------------------------------
class MockBackend:
    """Trả lời theo đáp án mẫu, để kiểm tra script chấm. KHÔNG phản ánh chất lượng thật."""
    model = 'mock-oracle'

    def __init__(self, suite, items):
        self.suite = suite

    def ask(self, item):
        s = self.suite
        if s == 'golden':
            return {'reply': ' '.join(item['must_match']) + f" [{item['expected_source']}]",
                    'sources': [{'article': item['expected_source']}]}
        if s == 'refusal':
            return {'reply': 'Hiện chưa có căn cứ trong quy chế để trả lời câu hỏi này.'}
        if s == 'tools':
            if item['expected_tool'] is None:
                return {'tool_calls': []}
            return {'tool_calls': [{'name': item['expected_tool'], 'arguments': item['expected_args']}]}
        return {'intent': item['label']}


class OdooBackend:
    """Gọi endpoint chat/send của Odoo đang chạy.

    Hỗ trợ đúng khuôn phản hồi SDS 7.2 của ChatController.send:
      {"result": {"status": "ok", "data": {"answer": str, "citations": [...], "intent": str, ...}}}
    và giữ tương thích ngược với dạng phẳng {"reply": ..., "sources": ...}.
    """

    def __init__(self, url, db, login, password, route, model_name):
        self.url, self.route = url.rstrip('/'), route
        self.model = model_name
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        self._rpc('/web/session/authenticate', {'db': db, 'login': login, 'password': password})

    def _rpc(self, path, params):
        body = json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}).encode()
        req = urllib.request.Request(self.url + path, body, {'Content-Type': 'application/json'})
        with self.opener.open(req, timeout=120) as r:
            data = json.loads(r.read().decode())
        if data.get('error'):
            raise RuntimeError(data['error'])
        return data.get('result', {})

    @staticmethod
    def extract(res):
        """Chuẩn hóa phản hồi từ chat/send về cùng khóa mà scoring.py dùng."""
        payload = res.get('data') if isinstance(res.get('data'), dict) else res
        if res.get('status') == 'error' and isinstance(res.get('error'), dict):
            reply = res['error'].get('message', '')
        else:
            reply = payload.get('answer') if 'answer' in payload else payload.get('reply', '')
        sources = payload.get('citations') if 'citations' in payload else payload.get('sources')
        return {
            'reply': reply or '',
            'sources': sources or [],
            'tool_calls': payload.get('tool_calls') or [],
            'intent': payload.get('intent'),
            'raw_status': res.get('status'),
        }

    def ask(self, item):
        # Không gửi conversation_id để ChatController tạo phiên mới cho mỗi câu
        res = self._rpc(self.route, {'message': item['question']})
        payload = res.get('data') if isinstance(res.get('data'), dict) else res
        if payload.get('model') and not self.model:
            self.model = payload['model']
        return self.extract(res)


# ----------------------------- chạy ----------------------------------------
def run_suite(suite, backend, args, budget):
    items = load(suite)
    results = []
    for item in items:
        if budget['calls'] >= args.max_calls or budget['cost'] >= args.max_cost_usd:
            print(f'[dừng] chạm giới hạn chi phí ở {suite}, còn {len(items) - len(results)} câu chưa chạy',
                  file=sys.stderr)
            break
        t0 = time.time()
        try:
            resp = backend.ask(item)
            err = None
        except Exception as exc:  # ghi lỗi, không làm hỏng cả lượt chạy
            resp, err = {}, repr(exc)
        budget['calls'] += 1
        budget['cost'] += args.cost_per_call
        score = scoring.SCORERS[suite](item, resp) if not err else {'pass': False, 'error': err}
        results.append({'id': item['id'], 'question': item.get('question'), 'response': resp,
                        'score': score, 'seconds': round(time.time() - t0, 2)})
    return results


def export_grades(suite, results, out_dir, stamp):
    """CSV cho hai người chấm độc lập (bộ câu vàng): điền grader_a, grader_b = dat | khong."""
    path = os.path.join(out_dir, f'grades_{suite}_{stamp}.csv')
    with open(path, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['id', 'question', 'reply', 'sources', 'auto_pass', 'grader_a', 'grader_b', 'resolved'])
        for r in results:
            resp = r['response']
            sources_json = json.dumps(resp.get('sources', []), ensure_ascii=False)
            w.writerow([r['id'], r['question'], resp.get('reply', ''), sources_json,
                        r['score']['pass'], '', '', ''])
    return path


def import_grades(path):
    with open(path, encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.DictReader(fh))
    return scoring.grade_agreement(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--suite', default='all', choices=['all', *DATASETS])
    ap.add_argument('--backend', default='mock', choices=['mock', 'odoo'])
    ap.add_argument('--model-name', default='', help='Tên mô hình đang dùng ở phía Odoo (ghi vào kết quả)')
    ap.add_argument('--out-dir', default=DEFAULT_OUT)
    ap.add_argument('--max-calls', type=int, default=130, help='Giới hạn số lời gọi (tổng 4 bộ = 120)')
    ap.add_argument('--max-cost-usd', type=float, default=5.0)
    ap.add_argument('--cost-per-call', type=float, default=0.02, help='Ước tính chi phí mỗi lời gọi, USD')
    ap.add_argument('--import-grades', metavar='CSV', help='Tính tỉ lệ đạt cuối từ file chấm của hai người')
    ap.add_argument('--route', default=os.environ.get('HTA_CHAT_ROUTE', '/hr_timeoff_assistant/chat/send'))
    args = ap.parse_args(argv)

    if args.import_grades:
        print(json.dumps(import_grades(args.import_grades), ensure_ascii=False, indent=2))
        return 0

    suites = list(DATASETS) if args.suite == 'all' else [args.suite]
    os.makedirs(args.out_dir, exist_ok=True)
    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    budget = {'calls': 0, 'cost': 0.0}
    exit_code = 0
    for suite in suites:
        if args.backend == 'odoo':
            need = ('ODOO_URL', 'ODOO_DB', 'ODOO_LOGIN', 'ODOO_PASSWORD')
            miss = [k for k in need if not os.environ.get(k)]
            if miss or not args.model_name:
                sys.exit(f'Thiếu biến môi trường {miss} hoặc --model-name (bắt buộc để ghi vào kết quả)')
            backend = OdooBackend(os.environ['ODOO_URL'], os.environ['ODOO_DB'], os.environ['ODOO_LOGIN'],
                                  os.environ['ODOO_PASSWORD'], args.route, args.model_name)
        else:
            backend = MockBackend(suite, load(suite))
        results = run_suite(suite, backend, args, budget)
        summary = scoring.summarize(suite, results)
        out = {'suite': suite, 'model': backend.model or args.model_name, 'backend': args.backend,
               'date': dt.date.today().isoformat(), 'run_at': stamp, 'summary': summary, 'results': results,
               'note': 'Kết quả mock chỉ để kiểm script, không dùng làm bằng chứng chất lượng.'
               if args.backend == 'mock' else ''}
        name = f'eval_{suite}_{(backend.model or "unknown").replace("/", "-")}_{stamp}.json'
        with open(os.path.join(args.out_dir, name), 'w', encoding='utf-8') as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        if suite == 'golden':
            print('Bộ câu vàng:', export_grades(suite, results, args.out_dir, stamp))
        flag = 'ĐẠT' if summary['meets_threshold'] else 'CHƯA ĐẠT'
        print(f"{suite:8s} {summary['passed']}/{summary['total']} ({summary['rate']:.0%}) "
              f"ngưỡng {summary['threshold']} -> {flag}  [{name}]")
        exit_code |= 0 if summary['meets_threshold'] else 1
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
