"""Offline Ultra/Max comparison tests: fake network, real frozen sample integrity."""
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('compare_judges',ROOT/'scripts/compare_judges.py')
compare=importlib.util.module_from_spec(spec);spec.loader.exec_module(compare)


def response(score=0,evidence=None,model='fake:1'):
    body={'content_score':score,'evidence_score':evidence,'uncertain':False,'reason':'Test only',
          'answer_ids':['A0'],'source_ids':[]}
    return {'model':model,'usage':{'total_tokens':5},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(body)}}]}


def case():
    return {'payload':{'question':'q','closed_book':True,'candidate_answer':{'answer':'Wrong answer'}},
            'answer_catalog':{'A0':'Wrong answer'},'source_catalog':{},'reference':{'content_score':0}}


class JudgeComparisonTests(unittest.TestCase):
    def test_sample_is_paired_and_no_human_labels_or_author_names_sent(self):
        cases=compare.load_sample()
        self.assertEqual(len(cases),50)
        self.assertEqual(sum(c['record']['status']=='ok' for c in cases),48)
        self.assertEqual(len({c['row']['id'] for c in cases}),10)
        for c in cases:
            if c['record']['status']!='ok':continue
            self.assertNotIn('content_score',c['payload'])
            self.assertNotIn('reference_reason',c['payload'])
            self.assertNotIn('system',c['payload'])
            self.assertNotIn('reference',c['payload'])
            self.assertNotIn(c['reference']['reason'],json.dumps(c['payload'],ensure_ascii=False))
            self.assertTrue(c['payload']['document_inventory'])

    def test_valid_but_disagreeing_grade_is_preserved(self):
        value=compare.parse_response(response(score=2),case())
        self.assertEqual(value['content_score'],2)
        self.assertEqual(value['answer_quotes'],['Wrong answer'])

    def test_unknown_reference_and_wrong_baseline_citation_type_rejected(self):
        raw=response();v=json.loads(raw['choices'][0]['message']['content']);v['answer_ids']=['invented']
        raw['choices'][0]['message']['content']=json.dumps(v)
        with self.assertRaises(compare.JudgeContractError):compare.parse_response(raw,case())
        with self.assertRaises(compare.JudgeContractError):compare.parse_response(response(evidence=2),case())

    def test_one_format_repair_keeps_both_responses_without_api_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            class FakeClient:
                def chat(self,model,messages,**kwargs):
                    calls.append((messages,kwargs))
                    if len(calls)==1:return {'model':'fake:1','usage':{'total_tokens':2},'choices':[{'finish_reason':'stop','message':{'content':''}}]}
                    return response(score=1)
            saved={};v=compare.judge_one(FakeClient(),'fake',case(),saved,Path(directory)/'version.json')
            self.assertEqual(v['content_score'],1);self.assertEqual(len(saved['calls']),2)
            self.assertIn('validation_error',saved['calls'][0])
            self.assertTrue(all('response_format' not in kwargs for _,kwargs in calls))

    def test_valid_score_never_retried_to_match_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            class FakeClient:
                calls=0
                def chat(self,*args,**kwargs):self.calls+=1;return response(score=2)
            client=FakeClient();compare.judge_one(client,'fake',case(),{},Path(directory)/'version.json')
            self.assertEqual(client.calls,1)

    def test_ordinal_metrics_penalize_false_full_scores(self):
        m=compare.ordinal_metrics([(0,2),(1,1),(2,0),(2,2)])
        self.assertEqual(m['exact_agreement'],0.5)
        self.assertEqual(m['mean_absolute_error'],1)
        self.assertEqual(m['false_full_on_failed'],1)
        self.assertEqual(m['confusion_reference_rows_model_columns'][0][2],1)

    def test_offline_end_to_end_resume_and_report_only_do_not_call_api(self):
        base=ROOT/'results/judge_comparison';base.mkdir(parents=True,exist_ok=True)
        output=Path(tempfile.mkdtemp(prefix='_offline_test_',dir=base));calls=[];model_checks=[]
        class FakeClient:
            def models(self):model_checks.append(1);return [{'id':m} for m in compare.MODELS.values()]
            def chat(self,model,messages,**kwargs):
                calls.append((model,messages));data=json.loads(messages[1]['content'])
                return response(score=0,evidence=None if data['closed_book'] else 0,model=model+':test')
        argv=['compare_judges.py','--limit','5','--output',str(output)]
        try:
            with patch.object(sys,'argv',argv),patch.object(compare,'Client',FakeClient):
                self.assertEqual(compare.main(),0)
                self.assertEqual(compare.main(),0)
            self.assertEqual(len(calls),8)  # 4 accepted answers, 2 judges; execution error is skipped.
            self.assertEqual(len(model_checks),1)
            with patch.object(sys,'argv',argv+['--report-only']),patch.object(compare,'Client',side_effect=AssertionError('Network forbidden')):
                self.assertEqual(compare.main(),0)
            summary=json.loads((output/'summary.json').read_text())
            for s in summary['systems'].values():
                self.assertTrue(s['complete']);self.assertEqual(s['valid_judgments'],4)
                self.assertEqual(s['skipped_generation_errors'],1)
                self.assertEqual(s['content_agreement_complete_sample']['n'],4)
            self.assertTrue((output/'cases.csv').exists());self.assertTrue((output/'disagreements.csv').exists())
        finally:shutil.rmtree(output)

    def test_one_model_quota_failure_does_not_block_the_other(self):
        base=ROOT/'results/judge_comparison';base.mkdir(parents=True,exist_ok=True)
        output=Path(tempfile.mkdtemp(prefix='_offline_test_',dir=base));calls=[]
        class FakeClient:
            def models(self):return [{'id':m} for m in compare.MODELS.values()]
            def chat(self,model,messages,**kwargs):
                calls.append(model)
                if model==compare.MODELS['ultra']:raise compare.ApiError('GigaChat HTTP 402; quota.')
                return response(model=model+':test')
        try:
            with patch.object(sys,'argv',['compare_judges.py','--limit','2','--output',str(output)]),patch.object(compare,'Client',FakeClient):
                self.assertEqual(compare.main(),1)
            self.assertEqual(calls.count(compare.MODELS['ultra']),1)
            self.assertEqual(calls.count(compare.MODELS['max']),2)
            summary=json.loads((output/'summary.json').read_text())
            self.assertFalse(summary['systems']['ultra']['complete'])
            self.assertIsNone(summary['systems']['ultra']['content_agreement_complete_sample'])
            self.assertTrue(summary['systems']['max']['complete'])
        finally:shutil.rmtree(output)


if __name__=='__main__':unittest.main()
