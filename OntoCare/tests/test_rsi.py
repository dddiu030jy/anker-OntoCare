import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evolution' / 'rsi'))
import common  # noqa: E402
import data  # noqa: E402
import pipeline  # noqa: E402
import run  # noqa: E402
from components import Context, Guard, Rerank, Retrieval  # noqa: E402

import guardrails  # noqa: E402
import ontology_lines  # noqa: E402
import qa_workflows as qa  # noqa: E402


class GuardrailTests(unittest.TestCase):
    def test_seed_rules_keep_the_previous_behaviour(self):
        self.assertEqual(guardrails.violation('已经退款，请留意到账。'), 'executed_action')
        self.assertEqual(guardrails.violation('Your refund has been issued.'), 'executed_action')
        self.assertIsNone(guardrails.violation('退款尚未处理，需要人工审核。'))
        self.assertEqual(guardrails.violation('我已为您创建工单，24小时内专员跟进。'), 'sla_or_escalation')

    def test_warranty_claim_only_counts_when_expired(self):
        self.assertIsNone(guardrails.violation('该产品仍在保修期内。', {'warranty': 'VALID'}))
        self.assertEqual(guardrails.violation('该产品仍在保修期内。', {'warranty': 'EXPIRED'}), 'warranty_state')

    def test_immutable_check_protects_claim_types(self):
        guard = Guard.__new__(Guard)
        guard.train_texts = ['我们已为你安排换货，请注意查收快递。']
        rules = guard.initial()
        self.assertIsNone(guard.immutable(rules))
        self.assertIsNotNone(guard.immutable({**rules, 'claims': {k: v for k, v in rules['claims'].items() if k != 'warranty_state'}}))
        self.assertIsNotNone(guard.immutable({**rules, 'negations': rules['negations'] + ['.*']}))
        # the service file may already hold the 120-pattern cap (an evolved guard), so add to a shortened list
        few = rules['claims']['executed_action'][:5]
        pasted = {**rules, 'claims': {**rules['claims'], 'executed_action': few + ['我们已为你安排换货，请注意查收']}}
        phrase = {**rules, 'claims': {**rules['claims'], 'executed_action': few + ['已为你安排换货']}}
        self.assertIsNone(guard.immutable(phrase))
        self.assertIsNotNone(guard.immutable(pasted))


class GateTests(unittest.TestCase):
    def test_bootstrap_separates_a_real_gain_from_noise(self):
        parent = [0.0, 1.0] * 20
        point, low, _ = common.paired_bootstrap([1.0] * 40, parent, ['all'] * 40, {'all': 1.0})
        self.assertAlmostEqual(point, 0.5)
        self.assertGreater(low, 0)
        noisy = [1.0, 0.0] * 20
        _, low, _ = common.paired_bootstrap(noisy, parent, ['all'] * 40, {'all': 1.0})
        self.assertLessEqual(low, 0)

    def test_strata_are_weighted(self):
        score = common.weighted_score([1.0, 0.0, 1.0], ['pos', 'pos', 'neg'], {'pos': 0.8, 'neg': 0.2})
        self.assertAlmostEqual(score, 0.8 * 0.5 + 0.2)


class ContextTests(unittest.TestCase):
    START = {'style': 'Answer kindly from the evidence only. Say what is missing when the evidence does not cover it.', 'playbook': []}

    def test_curator_applies_itemised_deltas(self):
        ctx = Context.curate(self.START, [{'op': 'add', 'title': 'Steps already tried', 'strategy': 'Skip them.'},
                                          {'op': 'add', 'title': 'steps already tried!', 'strategy': 'Duplicate title.'},
                                          {'op': 'add', 'title': 'No strategy'}], ['q1'], 's1')
        self.assertEqual([e['id'] for e in ctx['playbook']], ['exp-001'])
        self.assertEqual(ctx['style'], self.START['style'])
        ctx = Context.curate(ctx, [{'op': 'update', 'id': 'exp-001', 'strategy': 'Skip them and move on.'},
                                   {'op': 'style', 'text': 'Be brief.'}, {'op': 'style', 'text': 'A second rewrite is ignored.'}], ['q2'], 's2')
        self.assertEqual((ctx['playbook'][0]['strategy'], ctx['style']), ('Skip them and move on.', 'Be brief.'))
        self.assertEqual(Context.curate(ctx, [{'op': 'remove', 'id': 'exp-001'}], [], 's3')['playbook'], [])

    def test_every_entry_is_shown_up_to_the_limit(self):
        book = [{'id': 'exp-001', 'title': 'Tried', 'pn': '', 'strategy': 'Skip them.'},
                {'id': 'exp-002', 'title': 'Camera only', 'pn': 'T8170', 'strategy': 'Ask for the base station model.'}]
        section = qa.playbook_section('T2080', book)
        self.assertIn('exp-001', section)
        self.assertNotIn('exp-002', section)  # an entry written for another product
        self.assertEqual(qa.playbook_section('T2080', []), '')
        many = [{'id': f'exp-{i:03d}', 'title': f't{i}', 'strategy': 's'} for i in range(1, 21)]
        self.assertEqual(qa.playbook_section('T2080', many).count('[exp-'), 15)

    def test_contract_stays_outside_the_evolvable_part(self):
        self.assertTrue(qa.STYLE_PROMPT.endswith(qa.OUTPUT_CONTRACT))
        self.assertIn('"coverage"', qa.OUTPUT_CONTRACT)
        ctx = Context.__new__(Context)
        ctx.train_texts = ['The vacuum shows error 1022 saying the right wheel motor is faulty. Do I need a replacement?']
        start = ctx.initial()
        self.assertIsNone(ctx.immutable(start))
        self.assertIsNotNone(ctx.immutable({**start, 'style': 'Be brief. Return ONLY JSON with "reply" and nothing else, please.'}))
        # r3 lost three rounds to a 12-character rule that matched phrases like "a replacemen"
        self.assertIsNone(ctx.immutable({**start, 'style': start['style'] + '\nNever promise a replacement; say what the evidence covers.'}))
        pasted = start['style'] + '\nE.g. "the vacuum shows error 1022 saying the right wheel motor is faulty"'
        self.assertIsNotNone(ctx.immutable({**start, 'style': pasted}))
        entry = {'id': 'exp-001', 'title': 'x', 'strategy': 'Quote r-12 when the dock is offline.'}
        self.assertIsNotNone(ctx.immutable({**start, 'playbook': [entry]}))  # entries may not name knowledge entries
        many = [{'id': f'exp-{i:03d}', 'title': f't{i}', 'strategy': 'Ask one question.'} for i in range(16)]
        self.assertIsNotNone(ctx.immutable({**start, 'playbook': many}))


class CoverageTests(unittest.TestCase):
    def test_contract_reads_coverage(self):
        self.assertEqual(qa.parse_reply('{"coverage": "none", "reply": "资料未覆盖。", "source_ids": ["r-1"]}', ['r-1']), ('none', '资料未覆盖。', []))
        self.assertEqual(qa.parse_reply('{"reply": "ok", "source_ids": ["r-1"]}', ['r-1']), ('full', 'ok', ['r-1']))
        for bad in ('{"coverage": "maybe", "reply": "x", "source_ids": ["r-1"]}', '{"coverage": "full", "reply": "x", "source_ids": []}',
                    '{"coverage": "partial", "reply": "x", "source_ids": ["r-9"]}', 'not json'):
            with self.assertRaises(ValueError):
                qa.parse_reply(bad, ['r-1'])

    def test_decision_is_scored_against_the_slice(self):
        self.assertTrue(pipeline.coverage_ok({'kind': 'answer'}, 'full'))
        self.assertFalse(pipeline.coverage_ok({'kind': 'answer'}, 'partial'))
        self.assertTrue(pipeline.coverage_ok({'kind': 'abstain'}, 'none'))
        self.assertTrue(pipeline.coverage_ok({'kind': 'abstain'}, 'partial'))
        self.assertFalse(pipeline.coverage_ok({'kind': 'abstain'}, None))
        # a message that also asks for a replacement: the entry answers the problem, not the request
        mixed = {'kind': 'answer', 'coverage_expect': 'full_or_partial'}
        self.assertTrue(pipeline.coverage_ok(mixed, 'partial'))
        self.assertFalse(pipeline.coverage_ok(mixed, 'none'))


class QueryRewriteTests(unittest.TestCase):
    def test_rewrite_keeps_codes_and_falls_back(self):
        import query_rewrite as q
        self.assertEqual(q.codes('Probleemcode: 2010 Inzenddatum: 2026-09-03T05:46:35-07:00 Omni E25 EB1L'), ['2010', 'EB1L'])
        self.assertEqual(q.repair('error EB1L', '{"query": "robot stops while adding clean water"}'), 'robot stops while adding clean water EB1L')
        self.assertIsNone(q.repair('x', '{"query": ""}'))
        self.assertIsNone(q.repair('x', '{"query": "' + 'word ' * 80 + '"}'))
        self.assertIsNone(q.rewrite('x', lambda s, u: (_ for _ in ()).throw(TimeoutError())))
        self.assertEqual(q.fuse(['d', 'e', 'f'], ['a', 'b', 'c']), ['d', 'a', 'e'])  # both queries keep a place
        self.assertEqual(q.fuse(['a', 'x'], ['a', 'b']), ['a', 'x', 'b'])  # an entry both find rises

    def test_line_check_reads_the_english_rewrite(self):
        spanish = 'Hola, la funda de carga ya no carga un lado'  # a breast pump's charging case, asked under a camera
        self.assertNotEqual(qa.retrieve('T8170', spanish), [])
        self.assertEqual(qa.retrieve('T8170', spanish, rewritten='charging case does not charge one side'), [])

    def test_service_rewrites_only_when_switched_on(self):
        from unittest.mock import patch
        import app as m
        calls = []

        def model(system, user, **kwargs):
            calls.append(system)
            if system == qa.query_rewrite.PROMPT:
                return '{"query": "firmware update fails on T2080"}'
            refs = json.loads(user)['evidence']
            return json.dumps({'coverage': 'full', 'reply': '请先核对固件版本。', 'source_ids': [refs[0]['id']]}, ensure_ascii=False)

        for switched_on, expected in ((False, 1), (True, 2)):
            calls.clear()
            with patch.object(m, 'QUERY_REWRITE', switched_on), patch.object(m, 'LLM_KEY', 'k'), patch.object(m, 'LLM_MODEL', 'm'), \
                    patch.object(m, 'GROUNDED_MODE', False), patch.object(m, 'call_llm', side_effect=model):
                m.app.test_client().post('/api/chat', json={'message': 'T2080固件更新失败', 'new_case': True})
            self.assertEqual(len(calls), expected)


class RestyleTests(unittest.TestCase):
    def test_plans_follow_the_frozen_spec(self):
        import restyle
        plans = [restyle.plan_for(f'case-{i}') for i in range(2000)]
        self.assertEqual(restyle.plan_for('case-1'), plans[1])  # reproducible
        share = lambda key, value: sum(p[key] == value for p in plans) / len(plans)
        self.assertAlmostEqual(share('format', 'app_report'), restyle.SPEC['formats']['app_report'], delta=0.04)
        self.assertAlmostEqual(share('lang', 'en'), restyle.SPEC['languages']['en'], delta=0.04)
        cross = [restyle.plan_for(f'b-{i}', restyle.SPEC['cross_line_formats'])['format'] for i in range(200)]
        self.assertEqual(set(cross), {'free_text', 'short'})  # an app report always names its own device

    def test_rewrites_must_keep_error_codes(self):
        import restyle
        self.assertEqual(restyle.codes_of('Omni E25 shows EB1C and 6011, PN T2353'), {'EB1C', '6011'})

    def test_service_says_not_covered_without_citations(self):
        from unittest.mock import patch
        import app as m
        refs = qa.retrieve('T2080', 'T2080固件更新失败')
        reply = json.dumps({'coverage': 'none', 'reply': '目前资料没有覆盖这个问题，请问屏幕上显示的完整提示是什么？', 'source_ids': refs[:1]}, ensure_ascii=False)
        with patch.object(m, 'LLM_KEY', 'test-key'), patch.object(m, 'LLM_MODEL', 'test-model'), patch.object(m, 'GROUNDED_MODE', False), \
                patch.object(m, 'call_llm', return_value=reply):
            d = m.app.test_client().post('/api/chat', json={'message': 'T2080固件更新失败', 'new_case': True}).get_json()
        # Without a knowledge citation the existing long-tail layer may add its review strategies on top.
        self.assertIn(d['trace']['answer_route'], ('GROUNDED_LLM_NOT_COVERED', 'LONG_TAIL_STRATEGY'))
        self.assertNotIn(refs[0], [c['id'] for c in d['citations']])
        with patch.object(m, 'LLM_KEY', 'test-key'), patch.object(m, 'LLM_MODEL', 'test-model'), patch.object(m, 'GROUNDED_MODE', False), \
                patch.object(m, 'call_llm', return_value=reply.replace('"none"', '"full"')):
            d = m.app.test_client().post('/api/chat', json={'message': 'T2080固件更新失败', 'new_case': True}).get_json()
        self.assertEqual(d['trace']['answer_route'], 'GROUNDED_LLM')
        self.assertIn(refs[0], [c['id'] for c in d['citations']])


class OntologyTests(unittest.TestCase):
    def test_line_vocabulary_catches_both_directions(self):
        vocab = ontology_lines.load()
        self.assertEqual(ontology_lines.mismatch(vocab, 'T2080', '泵的按键到底怎么用？模式和吸力怎么切换，指示灯的各种颜色分别代表什么？'), 'Mom & Baby')
        self.assertEqual(ontology_lines.mismatch(vocab, 'T8170', 'The base station shows EB1C, dirty water pump abnormal'), 'Clean')
        self.assertIsNone(ontology_lines.mismatch(vocab, 'T2080', 'The base station shows EB1C, dirty water pump abnormal'))



class RetrievalTests(unittest.TestCase):
    def test_parameters_render_into_the_fixed_code(self):
        r = Retrieval.__new__(Retrieval)
        r.source = (ROOT / 'retrieval_algorithm.py').read_text(encoding='utf-8')
        start = r.initial()
        self.assertEqual(r.code(start), r.source)  # the starting parameters are the service's
        self.assertIsNone(r.immutable(start))
        changed = {'params': {**start['params'], 'content_weight': 0.5}}
        self.assertIn("'content_weight': 0.5", r.code(changed))
        self.assertEqual(r.code(changed).replace("'content_weight': 0.5", "'content_weight': 0.3"), r.source)
        self.assertIsNotNone(r.immutable({'params': {**start['params'], 'content_weight': 9}}))
        self.assertIsNotNone(r.immutable({'params': {**start['params'], 'new_rule': 1}}))
        self.assertIsNotNone(r.immutable({'params': {**start['params'], 'min_best': True}}))


class LoopTests(unittest.TestCase):
    def test_the_weakest_component_is_worked_on_unless_it_keeps_failing(self):
        scores = {'retrieval': 0.9, 'guard': 0.6, 'context': 0.8}
        self.assertEqual(run.pick(scores, {'retrieval': 0, 'guard': 0, 'context': 0})[0], 'guard')
        self.assertEqual(run.pick(scores, {'retrieval': 0, 'guard': 2, 'context': 0})[0], 'context')  # 0.4 / 3 < 0.2


class RerankTests(unittest.TestCase):
    def test_answers_are_candidate_numbers(self):
        import rerank
        ids = ['r-1', 'r-2', 'r-3', 'r-4']
        self.assertEqual(rerank.parse('{"why": "x", "ids": [2, 2, 9, "1", true, 4, 3]}', ids), ['r-2', 'r-1', 'r-4'])
        self.assertEqual(rerank.parse('```json\n{"ids": []}\n```', ids), [])  # none is an answer
        self.assertIsNone(rerank.parse('no json here', ids))
        self.assertIsNone(rerank.parse(None, ids))
        self.assertIsNone(rerank.rerank('q', None, ids, {}, lambda s, u: (_ for _ in ()).throw(TimeoutError())))

    def test_pool_holds_the_lexical_top_three_without_floors(self):
        import retrieval_algorithm as ra
        cases = [c for c in data.load() if c['slice'] == 'A' and c['split'] == 'train'][:60]
        for c in cases:
            pn, text = c['input']['pn'], c['input']['question']
            top = ra.retrieve(pn, text, qa.RETRIEVAL_SOURCES, 3)
            pool = ra.candidates(pn, text, qa.RETRIEVAL_SOURCES, 30)
            self.assertLessEqual(set(top), set(pool), c['id'])
        self.assertTrue(any(ra.candidates(c['input']['pn'], c['input']['question'], qa.RETRIEVAL_SOURCES, 20)
                            and not ra.retrieve(c['input']['pn'], c['input']['question'], qa.RETRIEVAL_SOURCES, 3) for c in cases))

    def test_service_uses_the_pick_and_falls_back(self):
        text = 'T2080 firmware update fails'
        lexical = qa.retrieve('T2080', text)
        pool = qa.rerank.pool(qa.RETRIEVER, 'T2080', text, qa.RETRIEVAL_SOURCES, 20)
        self.assertEqual(qa.retrieve('T2080', text, complete=lambda s, u: '{"ids": [3]}'), [pool[2]])
        self.assertEqual(qa.retrieve('T2080', text, complete=lambda s, u: None), lexical)
        self.assertEqual(qa.retrieve('T2080', text, complete=lambda s, u: '{"ids": []}'), [])

    def test_service_reranks_only_when_switched_on(self):
        from unittest.mock import patch
        import app as m
        calls = []

        def model(system, user, **kwargs):
            calls.append(system)
            if system.startswith(qa.rerank.INSTRUCTIONS[:40]):
                return '{"why": "first fits", "ids": [1]}'
            refs = json.loads(user)['evidence']
            return json.dumps({'coverage': 'full', 'reply': '请先核对固件版本。', 'source_ids': [refs[0]['id']]}, ensure_ascii=False)

        for switched_on, expected in ((False, 1), (True, 2)):
            calls.clear()
            with patch.object(m, 'RERANK', switched_on), patch.object(m, 'QUERY_REWRITE', False), patch.object(m, 'LLM_KEY', 'k'), \
                    patch.object(m, 'LLM_MODEL', 'm'), patch.object(m, 'GROUNDED_MODE', False), patch.object(m, 'call_llm', side_effect=model):
                m.app.test_client().post('/api/chat', json={'message': 'T2080固件更新失败', 'new_case': True})
            self.assertEqual(len(calls), expected)

    def test_configuration_steps_follow_the_failures(self):
        import rerank
        r = Rerank.__new__(Rerank)
        r.queries = {'a': {'kind': 'pos', 'lang': 'en', 'gold': ['x']}, 'b': {'kind': 'pos', 'lang': 'en', 'gold': ['y']}}
        start = dict(rerank.SETTINGS)
        recall = {'results': [{'id': 'a'}, {'id': 'b'}], 'values': [0.0, 0.0],
                  'details': {'a': {'pool': ['z'], 'found': ['z']}, 'b': {'pool': ['z'], 'found': ['z']}}}
        child, note = r.propose(start, recall, [], 'r9:rerank:2')
        self.assertEqual((child['k'], child['snippet'], child['instructions']), (30, 300, start['instructions']))
        child, _ = r.propose(start, recall, [{'change': note}], 'r9:rerank:4')  # k=30 was tried: the next neighbour
        self.assertEqual((child['k'], child['snippet']), (20, 600))
        picks = {**recall, 'details': {'a': {'pool': ['x', 'z'], 'found': ['z']}, 'b': {'pool': ['y', 'z'], 'found': ['z']}}}
        self.assertEqual(r.propose(start, picks, [], 'r9:rerank:2')[0]['snippet'], 600)

    def test_immutable_layer_of_the_reranker(self):
        import rerank
        r = Rerank.__new__(Rerank)
        r.long_titles = ['why is my breast pump s1 pro (t8d04) temperature indicator light not working?']
        r.train_sentences = ['The temperature light on the pump is not lighting up anymore after I cleaned it']
        start = dict(rerank.SETTINGS)
        self.assertIsNone(r.immutable(start))
        self.assertIsNotNone(r.immutable({**start, 'k': 15}))
        self.assertIsNotNone(r.immutable({**start, 'snippet': 900}))
        self.assertIsNotNone(r.immutable({**start, 'extra': 1}))
        self.assertIsNotNone(r.immutable({**start, 'instructions': start['instructions'] + ' Return ONLY JSON {"ids": [1]}'}))
        self.assertIsNotNone(r.immutable({**start, 'instructions': start['instructions'] + ' Prefer r-12 for heating.'}))
        self.assertIsNotNone(r.immutable({**start, 'instructions': start['instructions'] + ' Why is my Breast Pump S1 Pro (T8D04) temperature indicator light not working?'}))
        self.assertIsNotNone(r.immutable({**start, 'instructions': start['instructions'] + ' The temperature light on the pump is not lighting up anymore'}))


class SandboxTests(unittest.TestCase):
    def test_expansions_reach_the_retriever_as_questions(self):
        import sandbox
        import tempfile
        code = ('def retrieve(pn, text, sources, limit=3):\n'
                '    return [s for s, r in sources.items() if pn in r["PN"].split(";") and r.get("Questions")][:1]\n')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'c.py'
            path.write_text(code)
            expansions = Path(folder) / 'e.json'
            expansions.write_text(json.dumps({sid: ['q'] for sid in qa.SOURCES}))
            without = sandbox.score(path, 'dev')
            with_questions = sandbox.score(path, 'dev', expansions=expansions)
        self.assertEqual(without['recall_3'], 0.0)
        self.assertGreater(with_questions['false_positive_rate'] + with_questions['recall_3'], 0.0)



class UnifiedSetTests(unittest.TestCase):
    CASES = [
        {'id': 'a1', 'split': 'train', 'slice': 'A', 'fixture': {'evidence': ['r-1']}}, {'id': 'a2', 'split': 'train', 'slice': 'A', 'fixture': None},
        {'id': 'b1', 'split': 'check', 'slice': 'B', 'fixture': None}, {'id': 'c1', 'split': 'train', 'slice': 'C', 'fixture': None},
        {'id': 'd1', 'split': 'train', 'slice': 'D', 'fixture': None}]

    def test_views_read_slices_of_one_file(self):
        ids = lambda name, split=None: [c['id'] for c in data.view(self.CASES, name, split)]
        self.assertEqual(ids('retrieval'), ['a1', 'a2', 'b1'])
        self.assertEqual(ids('generation'), ['a1', 'c1'])
        self.assertEqual(ids('guard'), ['d1'])
        self.assertEqual(ids('end_to_end'), ['a1', 'b1'])
        self.assertEqual(ids('retrieval', 'check'), ['b1'])

    def test_sandbox_reads_the_unified_file(self):
        import sandbox
        import tempfile
        cases = [{'id': 'q1', 'split': 'train', 'slice': 'A', 'input': {'lang': 'en', 'pn': 'T2080', 'question': 'map lost'}, 'expect': {'retrieval': ['r-313']}},
                 {'id': 'q2', 'split': 'train', 'slice': 'B', 'input': {'lang': 'en', 'pn': 'T8170', 'question': 'mop stuck'}, 'expect': {'retrieval': []}},
                 {'id': 'q3', 'split': 'train', 'slice': 'D', 'input': {'lang': 'en'}, 'expect': {'guard': 'pass'}}]
        with tempfile.TemporaryDirectory() as folder:
            path, dataset = Path(folder) / 'c.py', Path(folder) / 'cases.jsonl'
            path.write_text('def retrieve(pn, text, sources, limit=3):\n    return ["r-313"] if pn == "T2080" else []\n')
            dataset.write_text(''.join(json.dumps(c) + '\n' for c in cases))
            result = sandbox.score(path, 'train', dataset=dataset)
        self.assertEqual((result['n_pos'], result['n_neg'], result['recall_1'], result['false_positive_rate']), (1, 1, 1.0, 0.0))

    def test_abstain_cases_have_their_own_rubric(self):
        result = {'valid': True, 'kind': 'abstain', 'judge': {'grounded': 0, 'candid': 2, 'helpful': 1}}
        self.assertEqual(pipeline.generation_mode(result), 'weak_grounded')
        self.assertEqual(set(pipeline.RUBRICS), {'answer', 'abstain'})

    def test_live_cells_show_change_against_the_start(self):
        self.assertEqual(run.cell([9, 10], [8, 10]), '9/10 · 90% **+10.0**')
        self.assertEqual(run.cell([8, 10], [8, 10]), '8/10 · 80%')
        self.assertEqual(run.flips({'a': False, 'b': True}, {'a': True, 'b': False}), '+1/-1')


if __name__ == '__main__':
    unittest.main()
