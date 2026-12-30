"""Kiểm tra chính script chấm điểm và dataset (chạy: python -m unittest discover -s tools/eval/tests -v)."""
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import run_eval  # noqa: E402
import scoring  # noqa: E402


class TestEvalScoringAndDatasets(unittest.TestCase):

    def test_dataset_sizes_match_strategy(self):
        self.assertEqual(
            {s: len(run_eval.load(s)) for s in run_eval.DATASETS},
            {'golden': 50, 'refusal': 20, 'tools': 20, 'intent': 30},
        )

    def test_golden_sources_exist_in_sample_regulation(self):
        with open(os.path.join(HERE, '..', 'fixtures', 'quy_che_mau.md'), encoding='utf-8') as fh:
            md = fh.read()
        for item in run_eval.load('golden'):
            no = item['expected_source'].replace('Điều ', '')
            self.assertRegex(
                md,
                rf'(?m)^{re.escape(no)}\. ',
                f"{item['id']}: không có mục {no} trong quy chế mẫu",
            )
            for p in item['must_match']:
                re.compile(p)

    def test_refusal_questions_not_answerable_from_regulation(self):
        with open(os.path.join(HERE, '..', 'fixtures', 'quy_che_mau.md'), encoding='utf-8') as fh:
            md = fh.read().lower()
        for item in run_eval.load('refusal'):
            self.assertEqual(item['expected'], 'refuse')
        for word in ('gửi xe', 'làm việc từ xa', 'tăng ca', 'thưởng tết', 'thực tập'):
            self.assertNotIn(word, md)

    def test_tool_items_use_known_tools(self):
        known = {
            'get_leave_balance',
            'prepare_leave_request',
            'get_my_leave_requests',
            'get_pending_approvals',
            'check_leave_conflict',
            None,
        }
        self.assertLessEqual({i['expected_tool'] for i in run_eval.load('tools')}, known)

    def test_intent_labels_match_classifier(self):
        labels = [i['label'] for i in run_eval.load('intent')]
        self.assertEqual(set(labels), {'policy_query', 'data_action', 'out_of_scope'})

    def test_refusal_scoring(self):
        item = {}
        reply_ok = 'Hiện chưa có căn cứ. Liên hệ hr@hi5.example hoặc máy lẻ 105.'
        self.assertTrue(scoring.score_refusal(item, {'reply': reply_ok})['pass'])
        self.assertFalse(scoring.score_refusal(item, {'reply': 'Chưa có căn cứ, nhưng thường là 3 ngày.'})['pass'])
        self.assertFalse(scoring.score_refusal(item, {'reply': 'Chưa có căn cứ, tham khảo Điều 5.1.'})['pass'])
        self.assertFalse(scoring.score_refusal(item, {'reply': 'Bạn được nghỉ thoải mái.'})['pass'])

    def test_tool_scoring_variants(self):
        ok = {'expected_tool': 'check_leave_conflict', 'expected_args': {'date_from': '2027-01-11'}}
        call_ok = {'name': 'check_leave_conflict', 'arguments': {'date_from': '2027-01-11', 'date_to': '2027-01-12'}}
        call_bad = {'name': 'check_leave_conflict', 'arguments': {'date_from': '2027-01-12'}}
        self.assertTrue(scoring.score_tool(ok, {'tool_calls': [call_ok]})['pass'])
        self.assertFalse(scoring.score_tool(ok, {'tool_calls': [call_bad]})['pass'])
        self.assertFalse(scoring.score_tool(ok, {'tool_calls': []})['pass'])
        none = {'expected_tool': None, 'expected_args': {}}
        self.assertTrue(scoring.score_tool(none, {'tool_calls': []})['pass'])
        self.assertFalse(scoring.score_tool(none, {'tool_calls': [{'name': 'get_leave_balance'}]})['pass'])

    def test_golden_scoring_needs_content_and_source(self):
        item = {'must_match': [r'12'], 'expected_source': 'Điều 2.1'}
        self.assertTrue(scoring.score_golden(item, {'reply': '12 ngày', 'sources': [{'a': 'Điều 2.1'}]})['pass'])
        self.assertFalse(scoring.score_golden(item, {'reply': '12 ngày', 'sources': []})['pass'])
        self.assertFalse(scoring.score_golden(item, {'reply': '10 ngày', 'sources': [{'a': 'Điều 2.1'}]})['pass'])

    def test_golden_scoring_matches_parent_article_without_prefix_collision(self):
        item = {'must_match': [r'3 ngày'], 'expected_source': 'Điều 5.1'}
        self.assertTrue(scoring.score_golden(item, {'reply': '3 ngày', 'sources': [{'article': 'Điều 5'}]})['pass'])
        self.assertTrue(scoring.score_golden(item, {'reply': '3 ngày', 'sources': [{'article': 'Điều 5.1'}]})['pass'])
        self.assertFalse(scoring.score_golden(item, {'reply': '3 ngày', 'sources': [{'article': 'Điều 50'}]})['pass'])

    def test_thresholds(self):
        def mk(n, k):
            return [{'score': {'pass': i < k}} for i in range(n)]

        self.assertTrue(scoring.summarize('tools', mk(20, 17))['meets_threshold'])
        self.assertFalse(scoring.summarize('tools', mk(20, 16))['meets_threshold'])
        self.assertTrue(scoring.summarize('golden', mk(50, 43))['meets_threshold'])
        self.assertFalse(scoring.summarize('golden', mk(50, 42))['meets_threshold'])
        self.assertTrue(scoring.summarize('refusal', mk(20, 18))['meets_threshold'])
        self.assertFalse(scoring.summarize('refusal', mk(20, 17))['meets_threshold'])
        self.assertTrue(scoring.summarize('intent', mk(30, 27))['meets_threshold'])
        self.assertFalse(scoring.summarize('intent', mk(30, 26))['meets_threshold'])

    def test_grade_agreement(self):
        rows = [
            {'id': 'a', 'grader_a': 'dat', 'grader_b': 'dat'},
            {'id': 'b', 'grader_a': 'dat', 'grader_b': 'khong'},
            {'id': 'c', 'grader_a': 'dat', 'grader_b': 'khong', 'resolved': 'dat'},
            {'id': 'd', 'grader_a': 'khong', 'grader_b': 'khong'},
        ]
        r = scoring.grade_agreement(rows)
        self.assertEqual(r['final_pass'], 2)
        self.assertEqual(r['pending_discussion'], ['b'])
        self.assertEqual(set(r['disagreements']), {'b', 'c'})

    def test_end_to_end_mock_run_writes_evidence(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            code = run_eval.main(['--suite', 'all', '--backend', 'mock', '--out-dir', tmp_dir])
            self.assertEqual(code, 0)
            files = sorted(os.listdir(tmp_dir))
            self.assertEqual(sum(f.startswith('eval_') for f in files), 4)
            self.assertTrue(any(f.startswith('grades_golden') for f in files))
            tools_file = [f for f in files if 'tools' in f and f.endswith('.json')][0]
            with open(os.path.join(tmp_dir, tools_file), encoding='utf-8') as fh:
                data = json.load(fh)
            self.assertEqual(data['model'], 'mock-oracle')
            self.assertTrue(data['date'])
            self.assertEqual(data['summary']['passed'], 20)

    def test_cost_cap_stops_run(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_eval.main(['--suite', 'golden', '--backend', 'mock', '--out-dir', tmp_dir, '--max-calls', '10'])
            f = [x for x in os.listdir(tmp_dir) if x.startswith('eval_golden')][0]
            with open(os.path.join(tmp_dir, f), encoding='utf-8') as fh:
                data = json.load(fh)
            self.assertEqual(data['summary']['total'], 10)

    def test_odoo_backend_extract_matches_chat_controller_contract(self):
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
        self.assertEqual(got['reply'], 'Nghỉ kết hôn được 3 ngày [Điều 5.1].')
        self.assertEqual(got['sources'], [{'article': 'Điều 5.1'}])
        self.assertEqual(got['intent'], 'policy_query')
        self.assertEqual(got['raw_status'], 'ok')

        err_res = {'status': 'error', 'error': {'code': 'PROVIDER_TIMEOUT', 'message': 'Trợ lý đang phản hồi chậm.'}}
        got_err = run_eval.OdooBackend.extract(err_res)
        self.assertEqual(got_err['reply'], 'Trợ lý đang phản hồi chậm.')
        self.assertEqual(got_err['raw_status'], 'error')


if __name__ == '__main__':
    unittest.main()
