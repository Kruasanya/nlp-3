"""Conservative query checks and arithmetic over explicitly retrieved launch specifications."""
import re


def needs_clarification(question):
    family = re.search(r'\b[1-5][-–]?(?:й|я|ой|ая)?\s*сери|\b[1-5]\s*series',question.lower())
    specific = re.search(r'\b(?:m\s*)?\d{3}[ide]\b',question.lower())
    property_query = re.search(r'какой\s+привод|какая\s+мощност',question.lower())
    return bool(family and property_query and not specific)


def calculate_selection(question, context):
    power = re.search(r'(?:мощност\w*\s+)?более\s+(\d+(?:[.,]\d+)?)\s*(?:hp|л\.?\s*с)',question,re.I)
    acceleration = re.search(r'строго\s+быстрее\s+(\d+(?:[.,]\d+)?)\s*с',question,re.I)
    models = list(dict.fromkeys(m.upper().replace(' ','') for m in re.findall(r'\b(?:m\s*)?\d{3}[ide]\b',question,re.I)))
    if not power or not acceleration or len(models)<2:
        return []
    power_limit=float(power[1].replace(',','.')); time_limit=float(acceleration[1].replace(',','.'))
    results=[]
    for model in models:
        observations=[]
        pattern=r'BMW\s+('+re.escape(model)+r'\b[^\n:]*):\s*(.*?)(?=\n\s*BMW\s+(?:M\s*)?\d{3}[ide]\b|\Z)'
        for n,row in enumerate(context):
            for header,block in re.findall(pattern,row['text'],flags=re.I|re.S):
                requested=re.search(re.escape(model)+r'\b([^\(,;]*)',question,re.I)[1].lower()
                if 'coup' in requested and ('coup' not in header.lower() or ('gran' in header.lower()) != ('gran' in requested)):
                    continue
                if 'touring' in requested and 'touring' not in header.lower():
                    continue
                hp=re.search(r'output:\s*[\d.,]+\s*kW\s*/\s*([\d.,]+)\s*hp',block,re.I)
                seconds=re.search(r'Acceleration[^\n]*:\s*([\d.,]+)\s*seconds',block,re.I)
                if hp and seconds:
                    observations.append((float(hp[1].replace(',','.')),float(seconds[1].replace(',','.')),f'S{n+1}',header))
        # Conflicting versions, absent values or incomplete evidence: leave the task to the model.
        if not observations or len({o[:2] for o in observations})!=1:
            return []
        hp,seconds,source,label=observations[0]
        results.append({'candidate':model,'power_hp':hp,'acceleration_seconds':seconds,'source_id':source,'label':'BMW '+' '.join(label.split()),
                        'source_header':' '.join(label.split()),
                        'power_greater_than':power_limit,'time_strictly_less_than':time_limit,
                        'selected':hp>power_limit and seconds<time_limit})
    return results


def apply_policy(answer, intent, context):
    """Keep refusal scope local and render fully observed numeric decisions deterministically."""
    from .structured import source_lines
    draft = answer['answer']
    if answer['action']=='abstain':
        answer.update(answer='В предоставленных источниках недостаточно сведений, чтобы подтвердить запрошенные данные. Давать точное значение или гарантию на их основе нельзя.',
                      citation_ids=[],evidence=[],answer_origin='scoped_refusal_policy')
    elif intent['clarification_required'] and answer['action']=='clarify':
        answer.update(answer='Уточните, пожалуйста, кузов, год или поколение и модификацию автомобиля: от этих параметров зависит ответ.',
                      citation_ids=[],evidence=[],answer_origin='clarification_policy')
    elif intent['computed_selection'] and answer['action']=='answer':
        facts=intent['computed_selection']
        selected=[f['label'] for f in facts if f['selected']]
        text=['Подходит: '+', '.join(selected)+'.' if selected else 'Среди указанных кандидатов подходящих нет.']
        evidence=[];ids=[]
        for fact in facts:
            text.append(f"{fact['label']}: {fact['power_hp']:g} hp, 0–100 км/ч за {fact['acceleration_seconds']:g} с — "+
                        ('соответствует обоим условиям.' if fact['selected'] else 'не проходит заданные условия.'))
            row=context[int(fact['source_id'][1:])-1]
            lines=source_lines(row['text'])
            start=next(i for i,line in enumerate(lines) if line.startswith('BMW '+fact['source_header']+':'))
            end=next(i for i in range(start,len(lines)) if lines[i].lower().startswith('acceleration'))
            numbers=list(range(start+1,end+2))
            ids.append(row['page_id'])
            evidence.append({'page_id':row['page_id'],'line_ids':numbers,'quote':'\n'.join(lines[i-1] for i in numbers)})
        answer.update(answer='\n'.join(text),citation_ids=list(dict.fromkeys(ids)),evidence=evidence,
                      verified_selection=facts,answer_origin='source_verified_calculation')
    if answer['answer']!=draft:
        answer['model_draft']=draft
    return answer
