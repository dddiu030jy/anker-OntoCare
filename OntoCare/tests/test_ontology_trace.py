import unittest

import ontology_trace


PRODUCTS = [{'id': 'T2080', 'name': 'S1 Pro 扫地机'}, {'id': 'T8D04', 'name': 'S1 Pro 吸奶器'}]


def ids(trace):
    return {node['id'] for node in trace['nodes']}


class OntologyTraceTests(unittest.TestCase):
    def test_ambiguous_name_maps_to_alias_and_both_candidates(self):
        case = {'product_state': 'CONFLICTED', 'warranty': 'UNKNOWN', 'dealer': 'UNKNOWN', 'troubleshooting': 'NOT_STARTED'}
        trace = ontology_trace.project(case, 'S1 Pro 不吸了', {'status': 'NOT_PROVIDED'}, [], ['ask_product'], ['direct_refund'], 'PRODUCT_CLARIFICATION', products=PRODUCTS)
        self.assertTrue({'alias:S1 Pro', 'pn:T2080', 'pn:T8D04', 'action:direct_refund', 'action:ask_product'} <= ids(trace))
        self.assertIn({'text': 'S1 Pro', 'node': 'alias:S1 Pro'}, trace['mentions'])

    def test_order_lines_are_separate_nodes_and_link_to_the_product(self):
        order = {'status': 'FOUND', 'order': {'order_id': 'Anker002', 'items': [
            {'SKU': 'T2080GA1', '原文行号': 3, '质保结束日期': '2027-09-13', '物流单号': 'Anker1', '物流状态': 'Delivered'},
            {'SKU': 'T29C2001', '原文行号': 4, '质保结束日期': '2026-10-13', '物流单号': 'Anker2', '物流状态': 'Delivered'}]}}
        case = {'product': {'id': 'T2080', 'name': 'S1 Pro', 'aliases': ['扫地机']}, 'service_intent': 'shipping', 'warranty': 'UNKNOWN', 'dealer': 'UNKNOWN'}
        trace = ontology_trace.project(case, '订单 Anker002 只收到配件，扫地机还没到', order, [], [], [], 'WORKFLOW', products=PRODUCTS)
        self.assertTrue({'order:Anker002', 'line:Anker002:T2080GA1', 'line:Anker002:T29C2001'} <= ids(trace))
        links = {(edge['from'], edge['to']) for edge in trace['edges']}
        self.assertIn(('line:Anker002:T2080GA1', 'pn:T2080'), links)
        self.assertNotIn(('line:Anker002:T29C2001', 'pn:T2080'), links)
        self.assertEqual({m['text'] for m in trace['mentions']} >= {'Anker002', '扫地机'}, True)

    def test_error_code_reaches_knowledge_and_evidence_but_not_model_names(self):
        case = {'product': {'id': 'T2353', 'name': 'Omni E25', 'aliases': ['e25']}, 'warranty': 'UNKNOWN', 'dealer': 'UNKNOWN'}
        citation = {'id': 'r-148', 'kind': 'knowledge', 'title': 'has 3212 Error', 'label': 'row 148', 'url': '/api/sources/r-148'}
        trace = ontology_trace.project(case, 'E25 报 3212', {'status': 'NOT_PROVIDED'}, [citation], [], [], 'ERROR_CODE_SOURCE', products=PRODUCTS)
        self.assertTrue({'code:3212', 'kb:r-148', 'ev:r-148'} <= ids(trace))
        self.assertNotIn('code:E25', ids(trace))
        links = {(edge['from'], edge['to']) for edge in trace['edges']}
        self.assertIn(('code:3212', 'kb:r-148'), links)
        self.assertIn(('ev:r-148', 'reply:1'), links)

    def test_every_edge_points_at_existing_nodes_and_nothing_mutates_the_case(self):
        case = {'product': {'id': 'T2080', 'name': 'S1 Pro', 'aliases': []}, 'warranty': 'EXPIRED', 'dealer': 'AUTHORIZED', 'troubleshooting': 'USER_REPORTED_FAILED'}
        before = repr(case)
        trace = ontology_trace.project(case, '还是不行', {'status': 'NOT_PROVIDED'}, [], ['propose_paid_repair'], ['direct_refund'], 'HUMAN_REVIEW', products=PRODUCTS)
        self.assertEqual(repr(case), before)
        for edge in trace['edges']:
            self.assertIn(edge['from'], ids(trace))
            self.assertIn(edge['to'], ids(trace))
        self.assertIn('state:warranty:EXPIRED', ids(trace))


if __name__ == '__main__':
    unittest.main()
