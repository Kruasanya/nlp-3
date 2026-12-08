"""Conservative query checks and arithmetic over explicitly retrieved launch specifications."""
import re


def clarification_check(question):
    """Detect singular specification requests lacking a vehicle edition; never guess a market."""
    q = question.lower()
    unavailable = re.search(r'серийн\w*\s+номер|\bvin\b|\bpin\b|пин.код|через\s+\d+\s+лет|будущ\w*\s+расход|расход.*через|расход.*завтра', q)
    if unavailable:
        return {'required': False, 'reason': 'Запрос требует проверки доступности сведений, а не уточнения редакции.',
                'missing_parameters': []}
    family = re.search(r'\b[1-5][-–]?(?:й|я|ой|ая)?\s*сери|\b[1-5]\s*series', q)
    models = list(dict.fromkeys(re.findall(r'\b(?:m\s*)?\d{3}[ide]?\b', q)))
    specification = re.search(r'мощност|привод|багажник|разгон|расход|коробк|операционн|подвеск|объ[её]м.*бак|запас.*ход', q)
    scoped = re.search(r'\b20\d{2}\b|\b[fgue]\d{2}\b|пресс.кит|спецификац|по .*материал|техническ.*таблиц', q)
    enumeration = re.search(r'какие варианты|все варианты|сравни|на сколько|насколько', q)
    required = bool(specification and not enumeration and ((family and not models and (not scoped or re.search(r'мощност|привод',q))) or (len(models)==1 and not scoped)))
    return {'required': required,
            'reason': 'Не определена редакция/версия для единственной характеристики автомобиля.' if required else None,
            'missing_parameters': ['год или поколение', 'кузов/модификация при различиях'] if required else []}


def needs_clarification(question):
    return clarification_check(question)['required']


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


def calculate_comparison(question, context):
    """Only compare uniquely observed 0–100 launch figures for two distinct models."""
    from decimal import Decimal
    if not re.search(r'сравни|на сколько|насколько', question, re.I) or not re.search(r'0\s*[–−-]\s*100|разгон', question, re.I):
        return []
    models = list(dict.fromkeys(m.upper().replace(' ','') for m in re.findall(r'\b(?:m\s*)?\d{3}[ide]\b',question,re.I)))
    if len(models) != 2:
        return []
    facts = []
    for model in models:
        observations = []
        pattern = r'BMW\s+('+re.escape(model)+r'\b[^\n:]*):\s*(.*?)(?=\n\s*BMW\s+(?:M\s*)?\d{3}[ide]\b|\Z)'
        for n,row in enumerate(context):
            for header,block in re.findall(pattern,row['text'],re.I|re.S):
                seconds = re.search(r'Acceleration[^\n]*:\s*([\d.,]+)\s*seconds',block,re.I)
                if seconds:
                    observations.append((Decimal(seconds[1].replace(',','.')), f'S{n+1}', 'BMW '+' '.join(header.split())))
        if not observations or len({o[0] for o in observations}) != 1:
            return []
        value, source, label = observations[0]
        facts.append({'model':model,'label':label,'seconds':str(value),'source_id':source})
    difference = abs(Decimal(facts[0]['seconds'])-Decimal(facts[1]['seconds']))
    return {'quantity':'acceleration_0_100_seconds','facts':facts,'difference':str(difference),
            'faster_model': None if difference==0 else min(facts,key=lambda f:Decimal(f['seconds']))['model']}


def apply_policy(answer, intent, context):
    """Keep refusal scope local and render fully observed numeric decisions deterministically."""
    from .structured import source_lines
    draft = answer['answer']
    if answer['action']=='abstain':
        refusal=('Предоставленные источники не подтверждают полный перечень всех комплектаций для запрошенного периода. В них могут быть отдельные версии, но считать этот список исчерпывающим нельзя.' if intent.get('unsupported_catalog_completeness') else 'В предоставленных источниках недостаточно сведений, чтобы подтвердить запрошенные данные. Давать точное значение или гарантию на их основе нельзя.')
        answer.update(answer=refusal,
                      citation_ids=[],evidence=[],answer_origin='scoped_refusal_policy')
    elif intent['clarification_required'] and answer['action']=='clarify':
        answer.update(answer='Уточните, пожалуйста, год или поколение автомобиля и, если есть несколько вариантов, кузов и модификацию. Для проверки оснащения также укажите рынок.',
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
    comparison = intent.get('computed_comparison')
    if comparison and answer['action']=='answer':
        from decimal import Decimal
        supported = True
        for fact in comparison['facts']:
            row = context[int(fact['source_id'][1:])-1]
            evidence = [e['quote'] for e in answer['evidence'] if e['page_id']==row['page_id']]
            value = Decimal(fact['seconds'])
            supported &= any(re.search(r'Acceleration[^\n]*:\s*'+re.escape(str(value))+r'\s*seconds',q,re.I) for q in evidence)
        if supported:
            difference = comparison['difference'].replace('.',',')
            faster = comparison['faster_model']
            conclusion = ('Время разгона 0–100 км/ч одинаковое.' if faster is None else
                          f"{next(f['label'] for f in comparison['facts'] if f['model']==faster)} быстрее в разгоне 0–100 км/ч на {difference} с.")
            if not re.search(r'на\s+'+re.escape(difference)+r'\s*(?:с|сек)',answer['answer'],re.I):
                answer['answer'] += '\n' + conclusion
            answer['verified_comparison'] = comparison
            answer['answer_origin'] = 'source_verified_comparison'
    if answer['answer']!=draft:
        answer['model_draft']=draft
    return answer
