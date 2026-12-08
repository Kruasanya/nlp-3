import json
import unittest
from unittest.mock import patch

from gigachat_qa.client import Client
from gigachat_qa.structured import validate, response_format
from gigachat_qa.retrieval import rank


class StructuredTests(unittest.TestCase):
    def setUp(self):
        self.context=[{'page_id':'docA:p3','text':'BMW engine output: 100 kW.','title':'BMW'},
                      {'page_id':'docB:p3','text':'The acceleration takes 5.0 seconds.','title':'BMW'}]

    def raw(self, **changes):
        obj={'action':'answer','answer':'100 kW','citation_ids':['S1'],
             'evidence':[{'source_id':'S1','line_ids':[1]}]}
        obj.update(changes)
        return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}]}

    def test_aliases_are_unambiguous_and_quotes_are_source_bound(self):
        self.assertEqual(validate(self.raw(),self.context)['citation_ids'],['docA:p3'])
        self.assertEqual(validate(self.raw(),self.context)['evidence'][0]['quote'], self.context[0]['text'])
        for raw in [self.raw(citation_ids=['p3']),self.raw(answer=''),self.raw(answer={'power':100}),
                    self.raw(evidence=[]), self.raw(evidence=[{'source_id':'S1','line_ids':[2]}]),
                    self.raw(evidence=[{'source_id':'S1','line_ids':[True]}])]:
            with self.assertRaises(ValueError):validate(raw,self.context)

    def test_refusal_requires_text_but_no_factual_citation(self):
        r=self.raw(action='abstain',answer='В источниках нет этих данных.',citation_ids=[],evidence=[])
        self.assertEqual(validate(r,self.context)['action'],'abstain')
        self.assertEqual(response_format(self.context)['schema']['properties']['citation_ids']['items']['enum'],['S1','S2'])

    def test_http_request_includes_schema(self):
        client=Client({'GIGACHAT_CREDENTIALS':'test'})
        schema=response_format(self.context)
        with patch.object(client,'_send',return_value={}) as send:
            client.chat('model',[],response_format=schema)
        self.assertEqual(send.call_args.args[1]['response_format'],schema)

    def test_lexical_search_respects_english_series_and_keeps_comparison_sides(self):
        def row(series,year,text):
            return {'title':'BMW '+str(series)+' Series','series':[series],'publication_date':year+'-01-01','text':text}
        rows=[row(3,'2024','rear seat backrest split'),row(5,'2024','Touring rear seat backrest split')]
        order,_=rank(rows,[0.99,0.2],'Найди схему деления спинки 5 Series Touring в пресс-ките 2024 года.')
        self.assertEqual(order,[1])
        rows=[row(2,'2021','M240i power'),row(4,'2020','M440i power')]
        order,_=rank(rows,[0.99,0.2],'Сравни M240i 2021 и M440i 2020')
        self.assertEqual(set(order[:2]),{0,1})


if __name__=='__main__':unittest.main()
