import json
import unittest
from unittest.mock import patch
import numpy as np
from gigachat_qa import rag
from gigachat_qa.retrieval import rank
from gigachat_qa.constraints import clarification_check
from gigachat_qa.approaches import rerank,decompose,merge_searches,parent_sections
from gigachat_qa.rag import UsageClient


class FakePlanner:
    def __init__(self,result):self.result=result;self.calls=[]
    def chat(self,*args,**kwargs):
        self.calls.append((args,kwargs))
        return {'usage':{'total_tokens':7},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(self.result)}}]}


def row(doc,page,text='evidence'):
    return {'doc_id':doc,'page_id':f'{doc}:p{page}','chunk_id':f'{doc}:p{page}:c0','pdf_page':page,
            'title':'BMW','publication_date':'2024','text':text,'score':1.0}


class ApproachTests(unittest.TestCase):
    def test_three_profiles_share_generator_corpus_and_policy(self):
        configs=[rag.config(p) for p in rag.PROFILES]
        varying={'system_id','retrieval_method','parent_seed_count','parent_section_pages'}
        common=[{k:v for k,v in c.items() if k not in varying} for c in configs]
        self.assertEqual(common[0],common[1])
        self.assertEqual(common[0],common[2])
        self.assertEqual(len({c['system_id'] for c in configs}),3)
        with self.assertRaises(ValueError):rag.config('unknown')

    def test_retrieve_expands_hierarchy_but_dense_keeps_ranked_pages(self):
        rows=[row('a',p) for p in range(1,7)]
        with patch.object(rag,'search',return_value=([rows[1]],{'index':'test'})), patch.object(rag,'corpus',return_value=(rows,'hash')):
            dense,_,_=rag.retrieve(None,'q',{'retrieval_method':'dense','top_k':8})
            parent,_,trace=rag.retrieve(None,'q',{'retrieval_method':'hierarchical','top_k':8,'parent_section_pages':2})
        self.assertEqual([r['page_id'] for r in dense],['a:p2'])
        self.assertEqual({r['page_id'] for r in parent},{'a:p1','a:p2'})
        self.assertEqual(trace['seed_page_ids'],['a:p2'])
        with self.assertRaises(ValueError):rag.retrieve(None,'q',{'retrieval_method':'typo'})

    def test_hybrid_preserves_suffixless_models_and_active_tourer(self):
        rows=[{**row('one',1,'BMW 120 power'), 'series':[1]},
              {**row('five',1,'BMW 520i power'), 'series':[5]},
              {**row('two',1,'Active Tourer display'), 'series':[2]},
              {**row('three',1,'3 Series display'), 'series':[3]}]
        order,_=rank(rows,np.array([0.1,0.9,0.2,0.8]),'Сравни BMW 120 и BMW 520i')
        self.assertEqual(set(order),{0,1})
        order,_=rank(rows,np.ones(4),'Сравни Active Tourer и 3-й серии')
        self.assertEqual(set(order),{2,3})

    def test_personal_and_unobservable_requests_do_not_force_edition(self):
        for q in ['Назови точный расход моей BMW 330i завтра в пробке.',
                  'Назови серийный номер коробки моей BMW 220i Coupé.']:
            self.assertFalse(clarification_check(q)['required'])

    def test_rerank_cannot_invent_sources_and_counts_planning_usage(self):
        candidates=[row('a',1),row('b',1),row('c',1)]
        cfg={'generation_model':'test','top_k':2}
        client=UsageClient(FakePlanner({'ranked_ids':['C3','C1']}))
        result,trace=rerank(client,cfg,'question',candidates)
        self.assertEqual([r['page_id'] for r in result],['c:p1','a:p1'])
        self.assertEqual(client.usage['total_tokens'],7)
        self.assertEqual(len(trace['candidate_page_ids']),3)
        with self.assertRaises(ValueError):rerank(FakePlanner({'ranked_ids':['invented']}),cfg,'q',candidates)

    def test_decomposition_bound_and_fusion_keep_unique_pages(self):
        cfg={'generation_model':'test','max_subqueries':3}
        self.assertEqual(decompose(FakePlanner({'queries':['model A','model B']}),cfg,'compare'),['model A','model B'])
        with self.assertRaises(ValueError):decompose(FakePlanner({'queries':['a','b','c','d']}),cfg,'q')
        result=merge_searches([[row('a',1),row('b',1)],[row('c',1),row('a',1)]],3)
        self.assertEqual(result[0]['page_id'],'a:p1')
        self.assertEqual(len({r['page_id'] for r in result}),3)

    def test_parent_section_stays_inside_document_and_preserves_page_citations(self):
        rows=[row('a',p) for p in range(1,7)]+[row('b',1)]
        result=parent_sections([rows[1]],rows,8)
        self.assertEqual({r['page_id'] for r in result},{'a:p1','a:p2','a:p3'})
        self.assertTrue(all(r['parent_section']=='a:section0' for r in result))
        self.assertEqual(len(parent_sections([rows[1]],rows,2)),2)
