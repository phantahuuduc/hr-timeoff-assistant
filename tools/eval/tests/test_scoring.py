# -*- coding: utf-8 -*-
"""Kiểm tra chính script chấm điểm và dataset (chạy: pytest tools/eval/tests)."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import run_eval  # noqa: E402
import scoring  # noqa: E402


def test_dataset_sizes_match_strategy():
    assert {s: len(run_eval.load(s)) for s in run_eval.DATASETS} == {
        'golden': 50, 'refusal': 20, 'tools': 20, 'intent': 30}


def test_golden_sources_exist_in_sample_regulation():
    md = open(os.path.join(HERE, '..', 'fixtures', 'quy_che_mau.md'), encoding='utf-8').read()
    for item in run_eval.load('golden'):
        no = item['expected_source'].replace('Điều ', '')
        assert re.search(rf'^{re.escape(no)}\. ', md, re.M), f"{item['id']}: không có mục {no} trong quy chế mẫu"
        for p in item['must_match']:
            re.compile(p)


def test_refusal_questions_not_answerable_from_regulation():
    md = open(os.path.join(HERE, '..', 'fixtures', 'quy_che_mau.md'), encoding='utf-8').read().lower()
    for item in run_eval.load('refusal'):
        assert item['expected'] == 'refuse'
    for word in ('gửi xe', 'làm việc từ xa', 'tăng ca', 'thưởng tết', 'thực tập'):
        assert word not in md


def test_tool_items_use_known_tools():
    known = {'get_leave_balance', 'prepare_leave_request', 'get_my_leave_requests',
             'get_pending_approvals', 'check_leave_conflicts', None}
    assert {i['expected_tool'] for i in run_eval.load('tools')} <= known


def test_intent_labels_are_known_and_balanced():
    labels = [i['label'] for i in run_eval.load('intent')]
    assert set(labels) == {'policy_question', 'leave_balance', 'leave_request', 'my_requests',
                           'pending_approvals', 'calendar_conflict', 'out_of_scope'}


def test_refusal_scoring():
    item = {}
    reply_ok = 'Hiện chưa có căn cứ. Liên hệ hr@hi5.example hoặc máy lẻ 105.'
    assert scoring.score_refusal(item, {'reply': reply_ok})['pass']
    assert not scoring.score_refusal(item, {'reply': 'Chưa có căn cứ, nhưng thường là 3 ngày.'})['pass']
    assert not scoring.score_refusal(item, {'reply': 'Chưa có căn cứ, tham khảo Điều 5.1.'})['pass']
    assert not scoring.score_refusal(item, {'reply': 'Bạn được nghỉ thoải mái.'})['pass']      # không có câu từ chối


def test_tool_scoring_variants():
    ok = {'expected_tool': 'check_leave_conflicts', 'expected_args': {'date_from': '2027-01-11'}}
    call_ok = {'name': 'check_leave_conflicts', 'arguments': {'date_from': '2027-01-11', 'date_to': '2027-01-12'}}
    call_bad = {'name': 'check_leave_conflicts', 'arguments': {'date_from': '2027-01-12'}}
    assert scoring.score_tool(ok, {'tool_calls': [call_ok]})['pass']
    assert not scoring.score_tool(ok, {'tool_calls': [call_bad]})['pass']
    assert not scoring.score_tool(ok, {'tool_calls': []})['pass']
    none = {'expected_tool': None, 'expected_args': {}}
    assert scoring.score_tool(none, {'tool_calls': []})['pass']
    assert not scoring.score_tool(none, {'tool_calls': [{'name': 'get_leave_balance'}]})['pass']


def test_golden_scoring_needs_content_and_source():
    item = {'must_match': [r'12'], 'expected_source': 'Điều 2.1'}
    assert scoring.score_golden(item, {'reply': '12 ngày', 'sources': [{'a': 'Điều 2.1'}]})['pass']
    assert not scoring.score_golden(item, {'reply': '12 ngày', 'sources': []})['pass']
    assert not scoring.score_golden(item, {'reply': '10 ngày', 'sources': [{'a': 'Điều 2.1'}]})['pass']


def test_thresholds():
    def mk(n, k):
        return [{'score': {'pass': i < k}} for i in range(n)]
    assert scoring.summarize('tools', mk(20, 17))['meets_threshold']
    assert not scoring.summarize('tools', mk(20, 16))['meets_threshold']
    assert scoring.summarize('golden', mk(50, 40))['meets_threshold']
    assert not scoring.summarize('golden', mk(50, 39))['meets_threshold']
    assert scoring.summarize('refusal', mk(20, 19))['meets_threshold']
    assert not scoring.summarize('refusal', mk(20, 18))['meets_threshold']
    assert scoring.summarize('intent', mk(30, 27))['meets_threshold']
    assert not scoring.summarize('intent', mk(30, 26))['meets_threshold']


def test_grade_agreement():
    rows = [{'id': 'a', 'grader_a': 'dat', 'grader_b': 'dat'},
            {'id': 'b', 'grader_a': 'dat', 'grader_b': 'khong'},
            {'id': 'c', 'grader_a': 'dat', 'grader_b': 'khong', 'resolved': 'dat'},
            {'id': 'd', 'grader_a': 'khong', 'grader_b': 'khong'}]
    r = scoring.grade_agreement(rows)
    assert r['final_pass'] == 2 and r['pending_discussion'] == ['b'] and set(r['disagreements']) == {'b', 'c'}


def test_end_to_end_mock_run_writes_evidence(tmp_path):
    code = run_eval.main(['--suite', 'all', '--backend', 'mock', '--out-dir', str(tmp_path)])
    assert code == 0
    files = sorted(os.listdir(tmp_path))
    assert sum(f.startswith('eval_') for f in files) == 4 and any(f.startswith('grades_golden') for f in files)
    tools_file = [f for f in files if 'tools' in f and f.endswith('.json')][0]
    with open(os.path.join(tmp_path, tools_file), encoding='utf-8') as fh:
        data = json.load(fh)
    assert data['model'] == 'mock-oracle' and data['date'] and data['summary']['passed'] == 20


def test_cost_cap_stops_run(tmp_path):
    run_eval.main(['--suite', 'golden', '--backend', 'mock', '--out-dir', str(tmp_path), '--max-calls', '10'])
    f = [x for x in os.listdir(tmp_path) if x.startswith('eval_golden')][0]
    assert json.load(open(os.path.join(tmp_path, f), encoding='utf-8'))['summary']['total'] == 10


def test_odoo_backend_extract_matches_chat_controller_contract():
    res = {
        'status': 'ok',
        'data': {
            'message_id': 12,
            'conversation_id': 5,
            'answer': 'Nghỉ kết hôn được 3 ngày [Điều 5.1].',
            'citations': [{'article': 'Điều 5.1'}],
            'pending_action': None,
            'intent': 'policy_query',
        },
    }
    got = run_eval.OdooBackend.extract(res)
    assert got['reply'] == 'Nghỉ kết hôn được 3 ngày [Điều 5.1].'
    assert got['sources'] == [{'article': 'Điều 5.1'}]
    assert got['intent'] == 'policy_query'
    assert got['raw_status'] == 'ok'

    err_res = {'status': 'error', 'error': {'code': 'PROVIDER_TIMEOUT', 'message': 'Trợ lý đang phản hồi chậm.'}}
    got_err = run_eval.OdooBackend.extract(err_res)
    assert got_err['reply'] == 'Trợ lý đang phản hồi chậm.'
    assert got_err['raw_status'] == 'error'
