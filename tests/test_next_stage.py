"""Offline safety/continuation checks; no API or embedding inference."""
import importlib.util
import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]

def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/(name+'.py'))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
baseline=module('evaluate_baselines');judge=module('judge_answers_v2');pipeline=module('run_next_stage')
review=module('build_dev_review')


def raw(obj,model='fake:1'):
    return {'model':model,'usage':{'total_tokens':4},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}]}


def candidate():
    return {'candidate_answer':{'answer':'У BMW 120 бак 49 л.'},'closed_book':False,
        'reference_rubric':{'criteria':[{'id':'C1','text':'49 л'}]},
        'source_evidence':{'known_gold_pages':[{'page_id':'doc:p1','text':'BMW 120 Fuel tank capacity 49 l'}]}}


def verdict():
    return {'content_score':2,'evidence_score':2,'behavior_correct':True,'uncertain':False,'reason':'supported',
        'criteria':[{'criterion_id':'C1','status':'met','answer_quote':'У BMW 120 бак 49 л.','reason':'49 л stated'}],
        'facts':[{'answer_quote':'У BMW 120 бак 49 л.','verdict':'supported','source_page_id':'doc:p1',
                  'source_quote':'BMW 120 Fuel tank capacity 49 l','reason':'model and value match'}]}


def reference_verdict():
    value=verdict()
    value['criteria']=[{'criterion_id':'C1','status':'met','answer_id':'A0','reason':'value stated'}]
    value['facts']=[{'answer_id':'A0','verdict':'supported','source_id':'E1','reason':'model and value match'}]
    return value


class NextStageTests(unittest.TestCase):
    def test_baseline_plain_chat_omits_api_schema_and_records_empty_output(self):
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            class FakeClient:
                def chat(self,model,messages,**kwargs):
                    calls.append(kwargs)
                    return {'model':'fake:1','choices':[{'finish_reason':'stop','message':{'content':''}}]}
            assistant=baseline.Baseline(FakeClient(),'fake',Path(directory))
            with self.assertRaises(baseline.EmptyAnswerError):assistant.ask('q')
            self.assertEqual(len(calls),2)
            self.assertTrue(all('response_format' not in call for call in calls))
            self.assertTrue(all('response_format' not in call for call in assistant.calls))

    def test_three_empty_records_stop_but_other_failures_reset_counter(self):
        record={'error_type':'EmptyAnswerError','error':'Model returned empty content.'}
        api=empty=0
        for expected in [False,False,True]:
            api,empty,stop=baseline.repeated_failure(record,api,empty)
            self.assertEqual(stop,expected)
        api,empty,stop=baseline.repeated_failure({'error_type':'ValueError','error':'Bad JSON'},api,empty)
        self.assertEqual(empty,0);self.assertFalse(stop)

    def test_reference_ids_copy_only_real_answer_and_source_text(self):
        data=candidate();answers,sources=judge.catalogs(data)
        result=judge.validate_references(raw(reference_verdict()),data,answers,sources)
        self.assertEqual(result['criteria'][0]['answer_quote'],data['candidate_answer']['answer'])
        self.assertEqual(result['facts'][0]['source_quote'],sources['E1']['text'])
        value=reference_verdict();value['criteria'][0]['answer_id']='reference_answer'
        with self.assertRaisesRegex(ValueError,'Unknown answer_id'):
            judge.validate_references(raw(value),data,answers,sources)
        value=reference_verdict();value['facts'][0]['source_id']='calculated'
        with self.assertRaisesRegex(ValueError,'Unknown source_id'):
            judge.validate_references(raw(value),data,answers,sources)

    def test_judge_repairs_contract_once_and_preserves_both_responses(self):
        invalid=reference_verdict();invalid['facts'][0]['source_id']='invented'
        calls=[]
        class FakeClient:
            def chat(self,model,messages,**kwargs):
                calls.append(messages)
                return raw(invalid if len(calls)==1 else reference_verdict())
        trace={};result=judge.request_judgment(FakeClient(),candidate(),'fake',trace)
        self.assertEqual(result['overall_score'],2)
        self.assertEqual(len(trace['calls']),2)
        self.assertIn('validation_error',trace['calls'][0])
        self.assertEqual(trace['calls'][0]['response'],raw(invalid))
        self.assertIn('Исправь нарушение',calls[1][-1]['content'])

    def test_valid_score_is_never_retried_to_fit_calibration(self):
        v=reference_verdict();v['content_score']=0;v['criteria'][0]['status']='missing'
        class FakeClient:
            calls=0
            def chat(self,*args,**kwargs):self.calls+=1;return raw(v)
        client=FakeClient();result=judge.request_judgment(client,candidate(),'fake',{})
        self.assertEqual(result['content_score'],0);self.assertEqual(client.calls,1)

    def test_saved_wrong_vehicle_citation_has_zero_evidence_even_with_right_number(self):
        path=ROOT/'results/judge_v2/calibration_v1/hierarchical/COM-T005.json'
        if not path.exists():self.skipTest('Saved diagnostic fixture unavailable')
        saved=json.loads(path.read_text());data=json.loads(saved['request']['messages'][1]['content'])
        record=json.loads((ROOT/'results/three_rag_auto/dev131_v9/hierarchical/records/COM-T005.json').read_text())
        conflicts=judge.citation_conflicts(record['result'])
        self.assertEqual(conflicts[0]['header_models'],['530I'])
        data['citation_applicability_conflicts']=conflicts
        response=copy.deepcopy(saved['response'])
        body=json.loads(response['choices'][0]['message']['content'])
        body['facts']=[f for f in body['facts'] if f['source_page_id']!='calculated']
        response['choices'][0]['message']['content']=json.dumps(body)
        result=judge.validate(response,data)
        self.assertEqual(result['content_score'],2)
        self.assertEqual(result['model_evidence_score'],2)
        self.assertEqual(result['evidence_score'],0)
        self.assertEqual(result['overall_score'],0)

    def test_citation_header_guard_skips_family_questions_and_matching_models(self):
        self.assertEqual(judge.citation_conflicts({'answer':'Бак BMW 520i — 68 л.',
            'sources':[{'page_id':'p','text':'BMW 520i Sedan\nFuel tank 68 l'}]}),[])
        self.assertEqual(judge.citation_conflicts({'answer':'Багажник 5-й серии — 570 л.',
            'sources':[{'page_id':'p','text':'BMW 530i Sedan\nLuggage 570 l'}]}),[])

    def test_judge_cannot_quote_reference_as_if_it_were_answer(self):
        data=candidate();v=verdict()
        self.assertEqual(judge.validate(raw(v),data)['overall_score'],2)
        data['candidate_answer']['answer']='В предоставленных источниках нет данных.'
        with self.assertRaisesRegex(ValueError,'invented an answer quote'):judge.validate(raw(v),data)

    def test_invented_source_and_missing_criteria_are_rejected(self):
        data=candidate();v=verdict();v['facts'][0]['source_quote']='BMW 520i Fuel tank 68 l'
        with self.assertRaisesRegex(ValueError,'invented a source'):judge.validate(raw(v),data)
        v=verdict();v['criteria'][0]['status']='missing'
        with self.assertRaisesRegex(ValueError,'Incomplete criteria'):judge.validate(raw(v),data)

    def test_content_and_citations_are_separate_and_baseline_citations_inapplicable(self):
        data=candidate();v=verdict();v['evidence_score']=0
        self.assertEqual(judge.validate(raw(v),data)['overall_score'],0)
        data['closed_book']=True;v['evidence_score']=None
        self.assertEqual(judge.validate(raw(v),data)['overall_score'],2)
        v['evidence_score']=2
        with self.assertRaises(ValueError):judge.validate(raw(v),data)

    def test_baseline_never_receives_gold_corpus_or_other_questions(self):
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            class FakeClient:
                def chat(self,model,messages,**kwargs):
                    calls.append(messages)
                    return raw({'action':'answer','answer':'49 л'})
            assistant=baseline.Baseline(FakeClient(),'fake',Path(directory))
            result=assistant.ask('Какой бак?')
            self.assertEqual(calls[0],[{'role':'system','content':baseline.SYSTEM},{'role':'user','content':'Какой бак?'}])
            self.assertFalse(result['retrieval_available']);self.assertEqual(assistant.trace()['retrieval'],[])
            class Changed:
                def chat(self,*args,**kwargs):return raw({'action':'answer','answer':'49 л'},model='fake:2')
            with self.assertRaisesRegex(baseline.ApiError,'version changed'):
                baseline.Baseline(Changed(),'fake',Path(directory)).ask('q')

    def test_baseline_can_repair_empty_choices_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            class FakeClient:
                calls=0
                def chat(self,*args,**kwargs):
                    self.calls+=1
                    return {'model':'fake:1','choices':[]} if self.calls==1 else raw({'action':'abstain','answer':'Не знаю'})
            client=FakeClient();result=baseline.Baseline(client,'fake',Path(directory)).ask('q')
            self.assertEqual(client.calls,2);self.assertEqual(result['action'],'abstain')

    def test_failed_calibration_does_not_block_independent_baselines(self):
        with patch.object(sys,'argv',['run_next_stage.py']),patch.object(pipeline.subprocess,'run') as run:
            run.return_value.returncode=0
            self.assertEqual(pipeline.main(),0);self.assertEqual(run.call_count,2)
            self.assertIn('scripts/evaluate_baselines.py',run.call_args_list[0].args[0])
            self.assertIn('scripts/build_dev_review.py',run.call_args_list[1].args[0])

    def test_automatic_judge_stays_blocked_after_failed_calibration(self):
        with patch.object(sys,'argv',['run_next_stage.py','--judge']),patch.object(pipeline.subprocess,'run') as run,patch.object(pipeline,'calibration_valid',return_value=False):
            run.return_value.returncode=0
            self.assertEqual(pipeline.main(),2);self.assertEqual(run.call_count,2)
            self.assertTrue(all('scripts/judge_answers_v2.py' not in call.args[0] for call in run.call_args_list))

    def test_technical_report_withholds_unreliable_quality(self):
        rows=review.load_rows(ROOT,'dev','balanced_expanded_v1')[0]
        systems,queue=review.collect(rows)
        self.assertEqual(systems['dense']['executed'],131)
        self.assertIsNone(systems['dense']['mean_content_score'])
        self.assertEqual(systems['lite']['quality_status'],'pending_reliable_review')
        self.assertIsNone(systems['lite']['retrieval_25'])
        self.assertTrue(all(row['content_score']=='' for row in queue))

    def test_judge_end_to_end_resume_uses_saved_generation(self):
        base=ROOT/'results/judge_v2';base.mkdir(parents=True,exist_ok=True)
        output=Path(tempfile.mkdtemp(prefix='_offline_test_',dir=base));calls=[]
        class FakeClient:
            def chat(self,model,messages,**kwargs):
                calls.append(messages);data=json.loads(messages[1]['content'])
                return raw({'content_score':1,'evidence_score':1,'behavior_correct':True,'uncertain':False,'reason':'partial',
                    'criteria':[{'criterion_id':c['id'],'status':'partial','answer_id':'A0','reason':'partial'} for c in data['reference_rubric']['criteria']],
                    'facts':[]})
        try:
            argv=['judge_answers_v2.py','--systems','dense','--limit','1','--output',str(output)]
            with patch.object(sys,'argv',argv),patch.object(judge,'Client',FakeClient):
                self.assertEqual(judge.main(),0);self.assertEqual(judge.main(),0)
            self.assertEqual(len(calls),1)
            report=json.loads((output/'summary.json').read_text())
            self.assertTrue(report['systems']['dense']['datasets']['all']['scoring_complete'])
        finally:shutil.rmtree(output)


if __name__=='__main__':unittest.main()
