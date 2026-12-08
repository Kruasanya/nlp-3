import json
import unittest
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
