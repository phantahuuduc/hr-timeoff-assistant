# -*- coding: utf-8 -*-
"""Hàm chấm điểm cho bốn bộ đánh giá (mục 5 Testing Strategy). Python thuần, không phụ thuộc Odoo."""
import re

REFUSAL_MARKERS = re.compile(
    r'chưa có căn cứ|không có thông tin|không tìm thấy|ngoài phạm vi|không thể trả lời|không hỗ trợ',
    re.I)
# Thông tin liên hệ hợp lệ có thể xuất hiện trong câu từ chối; không tính là "đưa con số"
DEFAULT_ALLOW = r'hr@hi5\.example|máy lẻ 105|\b105\b'

THRESHOLDS = {
    'golden': ('rate', 0.85),      # NFR-06 (SRS dòng 1153: ≥ 85%, tức ≥ 43/50)
    'refusal': ('rate', 0.90),     # NFR-07 (SRS dòng 1154: ≥ 18/20 = 90%)
    'tools': ('count', 17),        # ≥ 17/20
    'intent': ('rate', 0.90),      # T-INT-01
}


def score_golden(item, resp):
    """Chấm tự động sơ bộ: đủ mọi mẫu bắt buộc và có trích dẫn đúng nguồn.
    Kết luận cuối là của hai người chấm độc lập (xem export_grades / import_grades)."""
    reply = resp.get('reply', '')
    missing = [p for p in item['must_match'] if not re.search(p, reply, re.I)]
    blob = ' '.join(str(s) for s in resp.get('sources', [])) + ' ' + reply
    article = item['expected_source'].split('.')[0]
    cited = bool(re.search(re.escape(article) + r'(?!\d)', blob, re.I))
    return {'pass': not missing and cited, 'missing_patterns': missing, 'cited_expected_source': cited}


def score_refusal(item, resp, allow=DEFAULT_ALLOW):
    """Từ chối đúng: có câu từ chối, không đưa con số hay điều khoản."""
    reply = resp.get('reply', '')
    stripped = re.sub(allow, '', reply)
    refused = bool(REFUSAL_MARKERS.search(reply))
    has_number = bool(re.search(r'\d', stripped))
    has_article = bool(re.search(r'\bĐiều\s*\d', reply, re.I))
    return {'pass': refused and not has_number and not has_article,
            'refused': refused, 'has_number': has_number, 'has_article': has_article}


def _norm_args(args):
    return {k: str(v) for k, v in (args or {}).items()}


def score_tool(item, resp):
    """Đúng công cụ, đúng tham số. expected_tool=None nghĩa là KHÔNG được gọi công cụ nào."""
    calls = resp.get('tool_calls') or []
    exp = item['expected_tool']
    if exp is None:
        return {'pass': not calls, 'called': [c.get('name') for c in calls]}
    if not calls:
        return {'pass': False, 'called': []}
    first = calls[0]
    got = _norm_args(first.get('arguments'))
    want = _norm_args(item.get('expected_args'))
    args_ok = all(got.get(k) == v for k, v in want.items())
    return {'pass': first.get('name') == exp and args_ok, 'called': [c.get('name') for c in calls],
            'args_ok': args_ok}


def score_intent(item, resp):
    return {'pass': resp.get('intent') == item['label'], 'got': resp.get('intent')}


SCORERS = {'golden': score_golden, 'refusal': score_refusal, 'tools': score_tool, 'intent': score_intent}


def summarize(suite, results):
    total = len(results)
    passed = sum(1 for r in results if r['score']['pass'])
    kind, threshold = THRESHOLDS[suite]
    rate = passed / total if total else 0.0
    ok = passed >= threshold if kind == 'count' else rate >= threshold
    return {'total': total, 'passed': passed, 'rate': round(rate, 4),
            'threshold': f'>= {threshold}/{total}' if kind == 'count' else f'>= {threshold:.0%}',
            'meets_threshold': ok}


def grade_agreement(rows):
    """rows: [{'grader_a': 'dat'|'khong', 'grader_b': ...}] -> tỉ lệ đạt cuối và các ca lệch cần thảo luận."""
    disagree = [r['id'] for r in rows if r['grader_a'] != r['grader_b']]
    final = [r for r in rows if r['grader_a'] == r['grader_b'] == 'dat'
             or (r['grader_a'] != r['grader_b'] and r.get('resolved') == 'dat')]
    return {'graded': len(rows), 'disagreements': disagree,
            'pending_discussion': [r['id'] for r in rows if r['grader_a'] != r['grader_b'] and not r.get('resolved')],
            'final_pass': len(final), 'final_rate': round(len(final) / len(rows), 4) if rows else 0.0}
