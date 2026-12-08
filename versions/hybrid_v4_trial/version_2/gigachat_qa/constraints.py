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
                    observations.append((float(hp[1].replace(',','.')),float(seconds[1].replace(',','.')),f'S{n+1}'))
        # Conflicting versions, absent values or incomplete evidence: leave the task to the model.
        if not observations or len({o[:2] for o in observations})!=1:
            return []
        hp,seconds,source=observations[0]
        results.append({'candidate':model,'power_hp':hp,'acceleration_seconds':seconds,'source_id':source,
                        'power_greater_than':power_limit,'time_strictly_less_than':time_limit,
                        'selected':hp>power_limit and seconds<time_limit})
    return results
