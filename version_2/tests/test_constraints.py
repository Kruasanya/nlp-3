import unittest
from gigachat_qa.constraints import calculate_selection,needs_clarification,apply_policy


class ConstraintTests(unittest.TestCase):
    def test_strict_boundary_and_body_conflicts(self):
        def source(body, model, hp, seconds):
            return {'text':f'BMW {model} {body}:\nEngine,\nBMW xDrive.\nCapacity: 1998 cc, output: 100 kW/{hp} hp.\nAcceleration [0 – 100 km/h]: {seconds} seconds.'}
        context=[source('Coupé','130i',180,4.0),source('Coupé','230i',180,3.9),source('Gran Coupé','130i',180,3.5)]
        q='Среди 130i Coupé (2020) и 230i Coupé (2021): мощность более 150 hp и строго быстрее 4,0 с.'
        result=calculate_selection(q,context)
        self.assertEqual([x['selected'] for x in result],[False,True])
        self.assertEqual(result[0]['acceleration_seconds'],4.0)
        self.assertEqual(calculate_selection(q,context[:1]),[])
        context.append(source('Coupé','130i',180,3.6))
        self.assertEqual(calculate_selection(q,context),[])

    def test_family_scope_is_distinct_from_specific_model(self):
        self.assertTrue(needs_clarification('Какой привод у BMW 2-й серии?'))
        self.assertFalse(needs_clarification('Какой привод у BMW 220i Coupé 2021 года?'))
        self.assertFalse(needs_clarification('Какие варианты привода есть у BMW 2-й серии?'))

    def test_scoped_refusal_does_not_repeat_unverified_global_claim(self):
        answer={'action':'abstain','answer':'Производитель никогда не публикует эти данные.',
                'citation_ids':[],'evidence':[]}
        output=apply_policy(answer,{'clarification_required':False,'computed_selection':[]},[])
        self.assertIn('В предоставленных источниках',output['answer'])
        self.assertNotIn('никогда',output['answer'])
        self.assertIn('никогда',output['model_draft'])

    def test_verified_selection_explains_all_candidates_from_source(self):
        context=[{'page_id':'doc:p1','text':'BMW 130i Coupé:\nEngine.\nCapacity: 1998 cc, output: 100 kW/180 hp.\nAcceleration [0–100 km/h]: 4.0 seconds.'},
                 {'page_id':'doc:p2','text':'BMW 230i Coupé:\nEngine.\nCapacity: 1998 cc, output: 100 kW/180 hp.\nAcceleration [0–100 km/h]: 3.9 seconds.'}]
        facts=calculate_selection('130i Coupé (2020), 230i Coupé (2021), более 150 hp и строго быстрее 4,0 с',context)
        result=apply_policy({'action':'answer','answer':'draft','citation_ids':[],'evidence':[]},
             {'clarification_required':False,'computed_selection':facts},context)
        self.assertIn('Подходит: BMW 230i',result['answer'])
        self.assertIn('BMW 130i',result['answer'])
        self.assertEqual(len(result['evidence']),2)


if __name__=='__main__':unittest.main()
