"""Offline checks for resumable generation and automatic judge isolation."""
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('check_three_rag',ROOT/'scripts/check_three_rag.py')
check=importlib.util.module_from_spec(spec);spec.loader.exec_module(check)


def response(verdict):
    return {'model':'fake-judge','usage':{'total_tokens':10},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(verdict)}}]}


class CheckThreeRagTests(unittest.TestCase):
    def test_judge_rejects_contradictory_scores(self):
        verdict={'score':2,'behavior_correct':True,'has_unsupported_claims':False,
                 'citations_supported':True,'uncertain':False,'reason':'supported'}
        self.assertEqual(check.validate_judgment(response(verdict)),verdict)
        with self.assertRaises(ValueError):
            check.validate_judgment(response({**verdict,'has_unsupported_claims':True}))
        with self.assertRaises(ValueError):
            check.validate_judgment(response({**verdict,'citations_supported':False}))

    def test_judge_resume_and_source_change_do_not_reuse_stale_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);record_path=root/'record.json';target=root/'reviews'/'X.json'
            row={'id':'X','question':'q','gold_page_ids':[],'reference_answer':'reference'}
            record={'status':'ok','result':{'context_page_ids':['p1'],'action':'answer','answer':'answer','citation_ids':['p1'],'evidence':[]},
                    'trace':{'retrieval':[{'chunk':{'page_id':'p1','title':'BMW','publication_date':'2024','text':'public evidence'}}]}}
            check.save(record_path,record)
            class FakeClient:
                calls=0
                def chat(self,*args,**kwargs):
                    self.calls+=1
                    return response({'score':1,'behavior_correct':True,'has_unsupported_claims':False,
                                     'citations_supported':False,'uncertain':False,'reason':'incomplete citation'})
            client=FakeClient()
            check.judge_one(client,row,record_path,{},target,'fake','fingerprint',False)
            _,fresh=check.judge_one(client,row,record_path,{},target,'fake','fingerprint',False)
            self.assertFalse(fresh);self.assertEqual(client.calls,1)
            record['result']['answer']='new answer';check.save(record_path,record)
            _,fresh=check.judge_one(client,row,record_path,{},target,'fake','fingerprint',False)
            self.assertTrue(fresh);self.assertEqual(client.calls,2)
            self.assertEqual(len(list((target.parent/'attempts'/'X').glob('*.json'))),1)

    def test_quota_and_repeated_api_errors_stop_run(self):
        self.assertTrue(check.api_should_stop('GigaChat HTTP 402',1))
        self.assertTrue(check.api_should_stop('connection failed',3))
        self.assertFalse(check.api_should_stop('connection failed',2))

    def test_end_to_end_offline_and_resume_without_regeneration(self):
        # Real dev inputs/index hashes, fake generation and judge; no neural inference or network.
        base=ROOT/'results/three_rag_auto';base.mkdir(parents=True,exist_ok=True)
        output=Path(tempfile.mkdtemp(prefix='_offline_test_',dir=base))
        generation_calls=[];judge_calls=[]
        cfg=check.config('dense')
        class FakeAssistant:
            def __init__(self,*args):pass
            def reset_trace(self):pass
            def ask(self,question):
                generation_calls.append(question)
                self.result={'action':'answer','answer':'fake answer','citation_ids':[], 'evidence':[],
                    'context_page_ids':[],'answer_model_digest':cfg['generation_model_version_tested'],
                    'embedding_model_digest':cfg['embedding_files_sha256']['model.onnx']}
                return self.result
            def trace(self):return {'retrieval':[],'context_chunk_ids':[],'generation_calls':[]}
        class FakeClient:
            def chat(self,*args,**kwargs):
                judge_calls.append(args[1])
                return response({'score':0,'behavior_correct':False,'has_unsupported_claims':True,
                                 'citations_supported':False,'uncertain':False,'reason':'fake answer unsupported'})
        argv=['check_three_rag.py','--profiles','dense','--limit','1','--output',str(output)]
        try:
            with patch.object(sys,'argv',argv),patch.object(check,'Assistant',FakeAssistant),patch.object(check,'Client',FakeClient):
                self.assertEqual(check.main(),0)
                self.assertEqual(check.main(),0)
            self.assertEqual(len(generation_calls),1);self.assertEqual(len(judge_calls),1)
            self.assertNotIn('reference_answer',generation_calls[0])
            payload=json.loads(judge_calls[0][1]['content'])
            self.assertIn('reference_answer',payload['rubric'])
            summary=json.loads((output/'summary.json').read_text())
            self.assertEqual(summary['systems']['dense']['datasets']['all']['failed_provisional'],1)
            self.assertTrue((output/'answers.csv').exists())
            self.assertTrue((output/'REPORT.md').exists())
            # Missing judge data must not be reported as a completed quality evaluation.
            for path in (output/'dense/auto_reviews').glob('*.json'):path.unlink()
            check.make_report(output,*[check.load_rows(ROOT,'dev','balanced_expanded_v1')[0][:1],['dense']])
            summary=json.loads((output/'summary.json').read_text())
            self.assertIsNone(summary['systems']['dense']['datasets']['all']['fully_correct_provisional'])
        finally:
            shutil.rmtree(output)


if __name__=='__main__':unittest.main()
