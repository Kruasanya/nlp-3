import json
import unittest
from gigachat_qa.constraints import clarification_check, calculate_comparison, apply_policy
from gigachat_qa import rag
import test_rag as fixtures


class ExpandedConstraintTests(unittest.TestCase):
    def test_specific_model_requires_edition_but_scoped_controls_do_not(self):
        for q in ['Какая мощность у BMW 320i?', 'За сколько разгоняется BMW 430i?']:
            self.assertTrue(clarification_check(q)['required'])
        for q in ['Какова мощность BMW 320i G20 по спецификации 2018 года?', 'Какие варианты привода есть у BMW 2-й серии?', 'Какой PIN установлен в моей BMW 120 F70?']:
            self.assertFalse(clarification_check(q)['required'])

    def test_comparison_requires_unique_observations_and_actual_evidence(self):
        q='Сравни 0–100 BMW 130i и BMW 230i'
        context=[{'page_id':'a:p1','text':'BMW 130i Coupé:\nAcceleration [0–100 km/h]: 7.2 seconds.'}, {'page_id':'b:p1','text':'BMW 230i Coupé:\nAcceleration [0–100 km/h]: 7.5 seconds.'}]
        calc=calculate_comparison(q,context)
        self.assertEqual(calc['difference'],'0.3')
        self.assertEqual(calc['faster_model'],'130I')
        answer={'action':'answer','answer':'draft','citation_ids':['a:p1','b:p1'],'evidence':[{'page_id':r['page_id'],'quote':r['text']} for r in context]}
        intent={'clarification_required':False,'computed_selection':[],'computed_comparison':calc}
        self.assertIn('0,3 с',apply_policy(answer,intent,context)['answer'])
        answer={'action':'answer','answer':'draft','citation_ids':['a:p1'],'evidence':[]}
        self.assertEqual(apply_policy(answer,intent,context)['answer'],'draft')
        self.assertEqual(calculate_comparison(q,context+[{'page_id':'c:p1','text':'BMW 130i Coupé:\nAcceleration: 8.0 seconds.'}]),[])


class EvidenceReviewTests(unittest.TestCase):
    setUp = fixtures.RagTests.setUp
    tearDown = fixtures.RagTests.tearDown
    write_corpus = fixtures.RagTests.write_corpus
    def test_review_repairs_source_and_counts_both_calls(self):
        embedder=fixtures.FakeEmbedder();rag.build_index(embedder,self.cfg,lambda _:None)
        class Chat:
            calls=0
            def chat(self, model, messages, max_tokens, response_format):
                self.calls+=1
                source='S2' if self.calls==1 else 'S1'
                obj={'action':'answer','answer':'supported answer','citation_ids':[source], 'evidence':[{'source_id':source,'line_ids':[1]}]}
                return {'model':'test-chat:1','usage':{'total_tokens':10},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}]}
        chat=Chat()
        result=rag.ask(chat,embedder,'BMW?',{**self.cfg,'structured_output':True,'evidence_review':True})
        self.assertNotEqual(result['citation_ids'],result['pre_review_answer']['citation_ids'])
        self.assertEqual(result['generation_attempts'],2)
        self.assertEqual(result['usage']['total_tokens'],20)
        self.assertEqual(chat.calls,2)


class EvidenceClosureTests(unittest.TestCase):
    def test_ratio_repair_uses_matching_source_line_and_does_not_invent_ratio(self):
        from gigachat_qa.structured import close_ratio_evidence
        context=[{'page_id':'doc:p1','text':'Rear seats.\nLuggage is 1700 litres.\nThe backrest splits 30 : 40 : 30 as standard.'}]
        answer={'action':'answer','answer':'Деление 30:40:30.','citation_ids':['doc:p1'],
                'evidence':[{'page_id':'doc:p1','line_ids':[2],'quote':'Luggage is 1700 litres.'}]}
        result=close_ratio_evidence(answer,context)
        self.assertIn('30 : 40 : 30',result['evidence'][0]['quote'])
        self.assertEqual(result['model_selected_evidence'][0]['line_ids'],[2])
        answer={'action':'answer','answer':'Деление 40:20:40.','citation_ids':['doc:p1'],
                'evidence':[{'page_id':'doc:p1','line_ids':[2],'quote':'Luggage is 1700 litres.'}]}
        self.assertNotIn('evidence_repair',close_ratio_evidence(answer,context))


class SourceScopeTests(unittest.TestCase):
    def test_scoped_family_boot_question_does_not_get_false_clarification(self):
        self.assertFalse(clarification_check('По пресс-киту февраля 2024 года у BMW 5 Series Touring G61 при занятых пяти местах сколько литров в багажнике?')['required'])
        self.assertTrue(clarification_check('Какой багажник у BMW 5-й серии?')['required'])

    def test_model_year_is_not_treated_as_publication_year(self):
        from gigachat_qa.rag import select_source_editions
        hits=[{'doc_id':'test','publication_date':'2020-09-30','text':'specification','printed_edition':'03/2021'}]
        selected,scope=select_source_editions('Какой двигатель BMW 2021 года?',hits,{'shared_registry':'does-not-exist'})
        self.assertFalse(scope['scoped_evidence_unavailable'])
        selected,scope=select_source_editions('По спецификации 2021 года?',hits,{'shared_registry':'does-not-exist'})
        self.assertFalse(scope['scoped_evidence_unavailable'])
        selected,scope=select_source_editions('По пресс-киту 2021 года?',hits,{'shared_registry':'does-not-exist'})
        self.assertTrue(scope['scoped_evidence_unavailable'])
