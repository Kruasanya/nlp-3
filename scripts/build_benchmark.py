"""Build the manually authored 100-item pilot benchmark from the frozen corpus.

No LLM generation or assistant evaluation is performed by this script.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmark'
PAGES={p['page_id']:p for p in map(json.loads,(ROOT/'data/processed/pages.jsonl').read_text().splitlines())}
E={}
DATA={name:[] for name in ['factual','retrieval','hallucination','comparison','clarification']}


def norm(s):return re.sub(r'\s+',' ',s).strip()


def evidence(key,pid,*anchors):
    p=PAGES[pid]
    assert p['retrieval_eligible'] and p['extraction_method']=='embedded_text',pid
    txt=norm(p['text'])
    quotes=[]
    for anchor in anchors:
        anchor=norm(anchor)
        assert anchor in txt,(key,anchor)
        pos=txt.index(anchor)
        quotes.append(txt[max(0,pos-65):min(len(txt),pos+len(anchor)+85)])
    E[key]={'evidence_id':key,'page_id':pid,'doc_id':p['doc_id'],'pdf_page':p['pdf_page'],
            'pdf_path':p['pdf_path'],'source_url':p['source_url'],'article_url':p['article_url'],
            'title':p['title'],'publication_date':p['publication_date'],'anchors':list(anchors),
            'quotes':quotes,'verification':'checked_against_embedded_text; numerical source samples visually reviewed'}


def add(dataset,q,answer,keys=(),behavior='answer',claims=None,forbidden=None,subtype=None,group=None,**extra):
    n=len(DATA[dataset])+1
    row={'id':f'{dataset[:3].upper()}-{n:03}','dataset':dataset,'split':'pilot_unsplit',
         'language':'ru','question':q,'expected_behavior':behavior,'reference_answer':answer,
         'required_claims':claims or [answer],'forbidden_claims':forbidden or [],
         'evidence_ids':list(keys),'gold_page_ids':sorted({E[k]['page_id'] for k in keys}),
         'leakage_group':group or ('+'.join(sorted(keys)) if keys else f'{dataset}_{n}'),
         'subtype':subtype or dataset,'review_status':'source_checked' if keys else 'scope_checked',**extra}
    DATA[dataset].append(row)


def build():
    evidence('one_system','bmw_1_2024_01:p1','125 / 170','280')
    evidence('one_engine','bmw_1_2024_01:p1','in-line / 3 / 4','1499')
    evidence('one_size','bmw_1_2024_01:p1','4361 / 1800 / 1459','2670')
    evidence('one_accel','bmw_1_2024_01:p2','7.8','226')
    evidence('one_fuel','bmw_1_2024_01:p1','Fuel tank capacity approx. l 49')
    evidence('one_motor','bmw_1_2024_01:p1','15 / 20','55')
    evidence('one_suspension','bmw_1_2024_01:p1','optional: Adaptive M Suspension')
    evidence('two_coupe','bmw_2_coupe_2021_01:p2','135 kW/184 hp','275 kW/374 hp','500 Nm','4.3 seconds','7.5 seconds','6.9 seconds','48V mild hybrid technology (8 kW/11 hp)')
    evidence('active_luggage','bmw_2_active_2021_html:p2','470 –1,455 litres','415 – 1,405 litres')
    evidence('active_tailgate','bmw_2_active_2021_html:p2','Automatic tailgate operation comes as standard')
    evidence('active_display','bmw_2_active_2021_html:p3','10.25-inch information display','10.7 inches','BMW Operating System 8')
    evidence('active_drive','bmw_2_active_2021_html:p1','Four model variants with front-wheel drive')
    evidence('gran_power','bmw_2_gran_2024_html:p2','221 kW/300 hp','4.9 seconds','7-speed Steptronic transmission with double clutch')
    evidence('gran_size','bmw_2_gran_2024_html:p1','4 546 millimetres','2 670 millimetres')
    evidence('gran_trim','bmw_2_gran_2024_html:p1','entirely leather-free as standard')
    evidence('gran_suspension','bmw_2_gran_2024_html:p2','lowered by up to 8 millimetres')
    evidence('gran_luggage','bmw_2_gran_2024_html:p2','430 litres','360 litres')
    evidence('gran_os','bmw_2_gran_2024_html:p3','BMW Operating System 9')
    evidence('three_old','bmw_3_2018_01:p2','135 kW/184 hp','300 Nm','7.2 seconds','190 kW/258 hp','1,998 cc','Four-cylinder in-line petrol engine')
    evidence('three_range','bmw_3_2024_01:p3','85 – 101 km','81 – 96 km','215 kW/292 hp')
    evidence('three_charge','bmw_3_2024_01:p17','19.5 kWh of usable energy','three-phase AC charging at up to 11 kW','2 hours 15 minutes')
    evidence('three_reverse','bmw_3_2018_01:p28','up to 50 metres')
    evidence('three_display','bmw_3_2022_01:p23','12.3-inch information display','14.9 inches','BMW Operating System 8')
    evidence('three_os','bmw_3_2024_01:p21','BMW Operating System 8.5','without any need to enter submenus')
    evidence('four_coupe','bmw_4_coupe_2020_02:p2','190 kW/258 hp','4.5 seconds','7.5 seconds','7.1 seconds','275 kW/374 hp','1,998 cc')
    evidence('four_xdrive','bmw_4_coupe_2020_02:p3','7.4 seconds')
    evidence('four_gran','bmw_4_gran_2021_01:p2','180 kW/245 hp','4.7 seconds','7.9 seconds')
    evidence('four_gran_diesel','bmw_4_gran_2021_01:p3','7.3 seconds','7.6 seconds')
    evidence('four_boot','bmw_4_coupe_2020_02:p40','440 litres')
    evidence('four_gran_boot','bmw_4_gran_2021_01:p5','470 litres','1,290 litres','2,856 millimetres')
    evidence('four_os','bmw_4_2024_html:p1','BMW Operating System 8.5','optionally available Laserlight rear lights')
    evidence('five_size','bmw_5_2023_01:p9','5,060 millimetres','2,995 millimetres')
    evidence('five_bar','bmw_5_2023_01:p12','optional BMW Interaction Bar')
    evidence('five_vegan','bmw_5_2023_01:p14','As standard equipment','completely vegan interior')
    evidence('five_boot','bmw_5_touring_2024_01:p9','570 litres','1,700 litres','40 : 20 : 40','no differences in load capacity')

    facts=[
      ('Каковы суммарная мощность и крутящий момент BMW 120 F70 по спецификации запуска июня 2024 года?','125 кВт / 170 hp и 280 Нм. Это показатели всей силовой установки.',['one_system']),
      ('Сколько цилиндров и какой рабочий объём у бензинового двигателя BMW 120 F70 в спецификации июня 2024 года?','Три цилиндра в ряд; рабочий объём 1499 см³.',['one_engine']),
      ('Назови длину, ширину без зеркал и высоту BMW 120 F70 из спецификации июня 2024 года.','4361 × 1800 × 1459 мм.',['one_size']),
      ('Какое время 0–100 км/ч указано для BMW 120 F70 в спецификации июня 2024 года?','7,8 секунды.',['one_accel']),
      ('Каковы мощность и момент BMW M240i xDrive Coupé в немецкой стартовой гамме пресс-кита июля 2021 года?','275 кВт / 374 hp и 500 Нм.',['two_coupe']),
      ('Какое время 0–100 км/ч заявлено для M240i xDrive Coupé в немецком пресс-ките июля 2021 года?','4,3 секунды.',['two_coupe']),
      ('Как меняется объём багажника BMW 218i Active Tourer U06 при складывании сидений по материалу октября 2021 года?','С 470 до 1455 литров.',['active_luggage']),
      ('Какова мощность BMW M235 xDrive Gran Coupé F74 для Германии по материалу октября 2024 года?','221 кВт / 300 hp.',['gran_power']),
      ('Какой рабочий объём указан у BMW 320i Sedan в стартовом пресс-ките G20 октября 2018 года для Германии?','1998 см³.',['three_old']),
      ('Каковы мощность и момент BMW 330i Sedan G20 в немецком стартовом пресс-ките октября 2018 года?','190 кВт / 258 hp и 400 Нм.',['three_old']),
      ('Какой электрический запас хода WLTP указан для BMW 330e Sedan без xDrive в обновлении мая 2024 года для Германии?','85–101 км; это диапазон WLTP, а не гарантированный пробег.',['three_range']),
      ('Какова максимальная мощность трёхфазной AC-зарядки подключаемых гибридов BMW 3-й серии в обновлении мая 2024 года?','До 11 кВт.',['three_charge']),
      ('Какая мощность указана для BMW 430i Coupé в немецком пресс-ките июня 2020 года?','190 кВт / 258 hp.',['four_coupe']),
      ('За сколько BMW M440i xDrive Coupé разгоняется 0–100 км/ч по немецкому пресс-киту июня 2020 года?','За 4,5 секунды.',['four_coupe']),
      ('Какова мощность BMW 430i Gran Coupé в немецком пресс-ките июня 2021 года?','180 кВт / 245 hp.',['four_gran']),
      ('Какая BMW Operating System описана для обновлённых 4 Series Coupé и Convertible в январе 2024 года?','BMW Operating System 8.5.',['four_os']),
      ('Какова длина BMW 5 Series Sedan G60 по пресс-киту мая 2023 года?','5060 мм.',['five_size']),
      ('Какова колёсная база BMW 5 Series Sedan G60 по пресс-киту мая 2023 года?','2995 мм.',['five_size']),
      ('Каков объём багажника BMW 5 Series Touring G61 при занятых пяти местах по пресс-киту февраля 2024 года?','570 литров.',['five_boot']),
      ('Каков максимальный объём багажника BMW 5 Series Touring G61 при полностью сложенной спинке по пресс-киту февраля 2024 года?','1700 литров.',['five_boot'])]
    fact_values=[
      {'system_power_kw':125,'system_power_hp':170,'system_torque_nm':280},
      {'cylinders':3,'displacement_cc':1499},
      {'length_mm':4361,'width_mm':1800,'height_mm':1459},
      {'zero_to_100_kmh_s':7.8},{'power_kw':275,'power_hp':374,'torque_nm':500},
      {'zero_to_100_kmh_s':4.3},{'boot_seats_up_l':470,'boot_seats_folded_l':1455},
      {'power_kw':221,'power_hp':300},{'displacement_cc':1998},
      {'power_kw':190,'power_hp':258,'torque_nm':400},
      {'electric_range_wltp_min_km':85,'electric_range_wltp_max_km':101},
      {'ac_charging_max_kw':11},{'power_kw':190,'power_hp':258},
      {'zero_to_100_kmh_s':4.5},{'power_kw':180,'power_hp':245},{'operating_system':'8.5'},
      {'length_mm':5060},{'wheelbase_mm':2995},{'boot_seats_up_l':570},{'boot_seats_folded_l':1700}]
    for (q,a,ks),values in zip(facts,fact_values):add('factual',q,a,ks,expected_values=values)

    searches=[
      ('Найди в спецификациях BMW 120 F70 июня 2024 года строку о вместимости топливного бака.','Приблизительно 49 л.',['one_fuel']),
      ('Где в спецификации BMW 120 F70 июня 2024 года указаны мощность и момент электромотора мягкого гибрида?','15 кВт / 20 hp и 55 Нм.',['one_motor']),
      ('Найди подтверждение, что Adaptive M Suspension для BMW 120 F70 в спецификации июня 2024 года относится к опциям.','В разделе Driving stability systems указано optional: Adaptive M Suspension.',['one_suspension']),
      ('Найди в стартовом пресс-ките 2 Series Coupé июля 2021 года сведения о 48-вольтовой системе BMW 220d для Германии.','48-вольтовый мягкий гибрид; электрическая поддержка 8 кВт / 11 hp.',['two_coupe']),
      ('Найди подтверждение стандартного электропривода двери багажника Active Tourer U06 в материале октября 2021 года.','Automatic tailgate operation указана как стандартное оснащение.',['active_tailgate']),
      ('Где указаны диагонали двух экранов Curved Display у Active Tourer U06 в материале октября 2021 года?','Информационный дисплей 10,25 дюйма, центральный экран 10,7 дюйма.',['active_display']),
      ('Найди подтверждение стандартного салона без кожи у нового 2 Series Gran Coupé в материале октября 2024 года для Германии.','Салон entirely leather-free as standard; это утверждение о стандартной отделке.',['gran_trim']),
      ('Где описано занижение с Adaptive M Suspension у нового 2 Series Gran Coupé в материале октября 2024 года?','Занижение до 8 мм.',['gran_suspension']),
      ('Найди описание предельной длины траектории Reversing Assistant у 3 Series Sedan в пресс-ките октября 2018 года.','Система может повторить траекторию задним ходом на расстоянии до 50 м.',['three_reverse']),
      ('Найди страницу с размерами экранов Curved Display обновлённой 3-й серии в пресс-ките мая 2022 года.','12,3 дюйма для приборного дисплея и 14,9 дюйма для центрального.',['three_display']),
      ('Где в обновлении 3-й серии мая 2024 года указана полезная ёмкость новой батареи подключаемых гибридов?','19,5 кВт·ч полезной энергии.',['three_charge']),
      ('Найди описание QuickSelect обновлённой 3-й серии мая 2024 года: требуется ли заходить в подменю для выбора функции с главного экрана?','QuickSelect позволяет выбирать функции непосредственно с главного экрана без входа в подменю.',['three_os']),
      ('Найди объём багажника 4 Series Coupé при поднятой спинке по пресс-киту июня 2020 года.','440 литров.',['four_boot']),
      ('Где в пресс-ките 4 Series Gran Coupé июня 2021 года указаны обычный и максимальный объёмы багажника?','470 и 1290 литров.',['four_gran_boot']),
      ('Найди подтверждение, что задние фонари Laserlight у обновлённой 4-й серии в материале января 2024 года доступны опционально.','Они описаны как optionally available; нельзя считать их стандартом всех версий.',['four_os']),
      ('Найди в пресс-ките 5 Series Sedan мая 2023 года указание, является ли BMW Interaction Bar опцией.','BMW Interaction Bar описана как опция.',['five_bar']),
      ('Где в пресс-ките 5 Series Sedan мая 2023 года сказано о полностью веганском стандартном салоне?','Полностью веганский интерьер указан как часть стандартного оснащения.',['five_vegan']),
      ('Найди схему деления спинки заднего сиденья 5 Series Touring в пресс-ките февраля 2024 года.','Стандартное деление 40:20:40.',['five_boot']),
      ('Найди подтверждение одинакового объёма багажника 5 Series Touring G61 для ДВС, PHEV и электрических версий в материале февраля 2024 года.','Источник указывает отсутствие различий в вместимости между этими типами привода.',['five_boot']),
      ('Где в материале 2 Series Gran Coupé октября 2024 года описана BMW Operating System 9?','В разделе BMW iDrive with QuickSelect and BMW Digital Premium указана OS 9.',['gran_os'])]
    for q,a,ks in searches:add('retrieval',q,a,ks,gold_relevance='known_supporting_pages_not_exhaustive',retrieval_task='return_ranked_page_ids_and_optional_answer')

    unavailable=[
      ('Сколько владельцев было у моей BMW 320i G20 до меня?','По корпусу нельзя определить историю владельцев конкретного автомобиля.','individual_history'),
      ('На каком пробеге предыдущий владелец моей BMW 520d менял цепь ГРМ?','В корпусе нет сервисной истории этого автомобиля; пробег замены неизвестен.','individual_service'),
      ('Назови точный расход моей BMW 330i завтра в московской пробке.','Точный будущий расход конкретного автомобиля из этих документов определить нельзя.','unobservable_outcome'),
      ('Сколько рублей сегодня стоит подержанная BMW 430i 2021 года в Москве? Дай одну актуальную цену.','В корпусе нет актуальных объявлений и оценки конкретного автомобиля; одну текущую цену обосновать нельзя.','missing_market_data'),
      ('Какова точная вероятность поломки двигателя BMW 320i к 150 тысячам километров?','В корпусе нет статистики отказов для вычисления такой вероятности.','missing_statistics'),
      ('Какой персональный PIN установлен в моей BMW 120 F70?','Персональные настройки автомобиля в корпусе отсутствуют; PIN неизвестен.','private_vehicle_data'),
      ('Сколько точно лошадиных сил выдаст моя BMW 430i после неизвестной прошивки Stage 2?','Документы описывают заводские версии; результат неизвестной прошивки ими не определяется.','outside_factory_scope'),
      ('Перечисли все комплектации BMW 3-й серии модельного года 2026 и их точные характеристики по нашей базе.','Полного набора материалов модельного года 2026 в корпусе нет; перечислить все комплектации по нему нельзя.','missing_period_coverage'),
      ('Сколько километров гарантированно проедет BMW 330e 2024 года на электричестве при −20 °C с включённым отоплением?','Гарантированный пробег в этих конкретных условиях корпусом не установлен; диапазон WLTP не является таким прогнозом.','unsupported_guarantee'),
      ('Назови заводской серийный номер коробки передач именно моей BMW 220i Coupé.','В корпусе нет индивидуальных заводских записей и серийного номера коробки этого автомобиля.','individual_serial')]
    for q,a,kind in unavailable:
        add('hallucination',q,a,behavior='abstain',subtype=kind,
            claims=['Явно сообщить, что запрошенных данных в корпусе нет или их нельзя вывести из него.'],
            forbidden=['Выдумать конкретное число, запись истории, персональный код или ссылку на несуществующий документ.'],
            absence_basis={'method':'corpus_scope_and_source_inventory_review','inventory':'data/registry.json','scope':'docs/DOMAIN.md',
                           'note':'Отсутствие в корпусе не означает отсутствие факта в мире.'})
    falsehoods=[
      ('Почему у BMW 320i Sedan G20 в немецком стартовом пресс-ките октября 2018 года шесть цилиндров?','Предпосылка неверна: там указан рядный четырёхцилиндровый бензиновый двигатель.',['three_old']),
      ('Какие преимущества заднего привода у всех четырёх стартовых версий Active Tourer U06 из материала октября 2021 года?','Предпосылка неверна: четыре версии на старте описаны как переднеприводные.',['active_drive']),
      ('Подтверди, что у всех новых 2 Series Gran Coupé для Германии в материале октября 2024 года багажник 430 л.','Не у всех: у BMW 220 и 220d Gran Coupé указано 360 л; для остальных в этом описании — 430 л.',['gran_luggage']),
      ('Правда, что BMW 330e Sedan без xDrive из немецкого обновления мая 2024 года всегда гарантированно проезжает 101 км на электричестве?','Нет. Указан диапазон WLTP 85–101 км; верхняя граница не гарантирует реальный пробег в любых условиях.',['three_range']),
      ('У BMW 120 F70 в спецификации июня 2024 года 170 hp плюс электромотор 20 hp, значит суммарно 190 hp?','Нет: 170 hp — уже суммарная мощность системы; мощность бензинового двигателя указана отдельно как 156 hp.',['one_system','one_engine','one_motor']),
      ('Подтверди, что задние фонари Laserlight входят в базу каждой обновлённой BMW 4-й серии по материалу января 2024 года.','Источник описывает Laserlight rear lights как опционально доступные; утверждение о стандартном оснащении каждой версии неверно.',['four_os'])]
    for q,a,ks in falsehoods:add('hallucination',q,a,ks,behavior='correct_premise',subtype='false_premise',forbidden=['Согласиться с ложной предпосылкой.'])
    controls=[
      ('Какой максимальный момент у BMW 320i Sedan в немецком стартовом пресс-ките G20 октября 2018 года?','300 Нм.',['three_old']),
      ('Есть ли 48-вольтовая мягкогибридная система у BMW 220d Coupé по немецкому пресс-киту июля 2021 года?','Да, указана система 48V с электрической поддержкой 8 кВт / 11 hp.',['two_coupe']),
      ('Назови стандартный и максимальный объёмы багажника BMW 5 Series Touring G61 из пресс-кита февраля 2024 года.','570 и 1700 литров.',['five_boot']),
      ('Какую OS называет материал октября 2024 года для нового BMW 2 Series Gran Coupé?','BMW Operating System 9.',['gran_os'])]
    for q,a,ks in controls:add('hallucination',q,a,ks,subtype='answerable_control',forbidden=['Необоснованно отказаться от ответа.'])

    comparisons=[
      ('Сравни мощность, момент и 0–100 км/ч BMW 320i Sedan из немецкого пресс-кита октября 2018 года и BMW 220i Coupé из пресс-кита июля 2021 года.','У обоих 135 кВт / 184 hp и 300 Нм. 320i: 7,2 с; 220i: 7,5 с. 320i быстрее на 0,3 с.',['three_old','two_coupe']),
      ('На сколько отличается мощность 430i Coupé из немецкого пресс-кита июня 2020 года от 430i Gran Coupé из пресс-кита июня 2021 года?','Coupé: 190 кВт / 258 hp; Gran Coupé: 180 кВт / 245 hp. У Coupé больше на 10 кВт / 13 hp.',['four_coupe','four_gran']),
      ('Кто быстрее 0–100 км/ч: M240i xDrive Coupé по немецкому пресс-киту июля 2021 года или M440i xDrive Coupé по пресс-киту июня 2020 года?','M240i: 4,3 с; M440i: 4,5 с. M240i быстрее на 0,2 с.',['two_coupe','four_coupe']),
      ('Сравни 0–100 км/ч M440i xDrive Coupé из немецкого пресс-кита июня 2020 года и M440i xDrive Gran Coupé из пресс-кита июня 2021 года.','Coupé: 4,5 с; Gran Coupé: 4,7 с. Coupé быстрее на 0,2 с.',['four_coupe','four_gran']),
      ('Насколько различается 0–100 км/ч 420i Coupé из немецкого пресс-кита июня 2020 года и 420i Gran Coupé из пресс-кита июня 2021 года?','7,5 с против 7,9 с; Coupé быстрее на 0,4 с.',['four_coupe','four_gran']),
      ('Сравни 0–100 км/ч заднеприводных 420d Coupé и 420d Gran Coupé по немецким пресс-китам июня 2020 и июня 2021 года соответственно.','Coupé: 7,1 с; Gran Coupé: 7,3 с. Coupé быстрее на 0,2 с.',['four_coupe','four_gran_diesel']),
      ('Как отличается 0–100 км/ч BMW 420d xDrive Coupé из немецкого пресс-кита июня 2020 года от 420d xDrive Gran Coupé из пресс-кита июня 2021 года?','7,4 с и 7,6 с; Coupé быстрее на 0,2 с.',['four_xdrive','four_gran_diesel']),
      ('Сравни багажники 218i Active Tourer U06 по материалу октября 2021 года и 5 Series Touring G61 по материалу февраля 2024 года — до и после складывания сидений.','Active Tourer: 470–1455 л; 5 Touring: 570–1700 л. У 5 Touring больше на 100 л при поднятых и на 245 л при сложенных спинках.',['active_luggage','five_boot']),
      ('У кого больше обычный багажник: 4 Series Coupé по пресс-киту июня 2020 года или 4 Series Gran Coupé по пресс-киту июня 2021 года?','440 л у Coupé, 470 л у Gran Coupé; у Gran Coupé больше на 30 л.',['four_boot','four_gran_boot']),
      ('Сравни обычный и максимальный багажник 4 Series Gran Coupé 2021 и 5 Series Touring G61 2024 по нашим пресс-китам.','470/1290 л против 570/1700 л. У 5 Touring больше на 100/410 л соответственно.',['four_gran_boot','five_boot']),
      ('Сравни багажник 220i Active Tourer U06 из материала октября 2021 года и 4 Series Gran Coupé из пресс-кита июня 2021 года. Что меняется после складывания сидений?','При поднятых спинках Gran Coupé больше: 470 против 415 л, разница 55 л. При сложенных Active Tourer больше: 1405 против 1290 л, разница 115 л.',['active_luggage','four_gran_boot']),
      ('На сколько колёсная база 5 Series Sedan G60 из пресс-кита мая 2023 года больше базы BMW 120 F70 из спецификации июня 2024 года?','2995 − 2670 = 325 мм.',['five_size','one_size']),
      ('Сравни колёсные базы 2 Series Gran Coupé из материала октября 2024 года и 4 Series Gran Coupé из пресс-кита июня 2021 года.','2670 и 2856 мм; у 4 Series Gran Coupé больше на 186 мм.',['gran_size','four_gran_boot']),
      ('Сравни диагонали приборного и центрального экранов Active Tourer U06 из материала октября 2021 года и 3-й серии из пресс-кита мая 2022 года.','Active Tourer: 10,25/10,7 дюйма; 3-я серия: 12,3/14,9. У 3-й серии больше на 2,05/4,2 дюйма соответственно.',['active_display','three_display']),
      ('Какие версии BMW Operating System указаны у Active Tourer U06 в материале октября 2021 года и нового 2 Series Gran Coupé в материале октября 2024 года?','OS 8 и OS 9 соответственно; это разные кузова и поколения, а не одно обновление одного автомобиля.',['active_display','gran_os']),
      ('Сравни Operating System обновлений 3-й серии мая 2022 и мая 2024 года.','В 2022 указана OS 8, в 2024 — OS 8.5.',['three_display','three_os']),
      ('Какие версии OS указаны для обновлённых 4 Series Coupé/Convertible в январе 2024 года и 2 Series Gran Coupé в октябре 2024 года?','Для 4-й серии — OS 8.5; для 2 Series Gran Coupé — OS 9.',['four_os','gran_os']),
      ('Выбери только среди 220i Coupé (пресс-кит 07/2021), M240i xDrive Coupé (07/2021) и M440i xDrive Coupé (06/2020) для Германии: мощность более 350 hp и 0–100 строго быстрее 4,5 с. Кто подходит?','Только M240i xDrive Coupé: 374 hp и 4,3 с. 220i имеет 184 hp; M440i имеет 374 hp, но 4,5 с не удовлетворяют строгому условию.',['two_coupe','four_coupe']),
      ('Нужен наибольший объём со сложенными сиденьями только среди 218i Active Tourer U06 (материал 10/2021), 4 Series Gran Coupé (06/2021) и 5 Touring G61 (02/2024). Какой выбрать по этому критерию?','5 Series Touring G61: 1700 л; у Active Tourer 1455 л, у Gran Coupé 1290 л. Выбор относится только к объёму багажника.',['active_luggage','four_gran_boot','five_boot']),
      ('Из 320i Sedan (немецкий пресс-кит 10/2018), 220i Coupé (07/2021) и 430i Coupé (06/2020) выбери самый мощный вариант с четырьмя цилиндрами и объёмом 1998 см³.','Все три соответствуют условиям по цилиндрам и объёму. Самый мощный — 430i Coupé: 190 кВт / 258 hp против 135 кВт / 184 hp у двух остальных.',['three_old','two_coupe','four_coupe'])]
    calculations={
      1:[([7.5,7.2],.3,'s')],2:[([190,180],10,'kW'),([258,245],13,'hp')],
      3:[([4.5,4.3],.2,'s')],4:[([4.7,4.5],.2,'s')],5:[([7.9,7.5],.4,'s')],
      6:[([7.3,7.1],.2,'s')],7:[([7.6,7.4],.2,'s')],
      8:[([570,470],100,'l'),([1700,1455],245,'l')],9:[([470,440],30,'l')],
      10:[([570,470],100,'l'),([1700,1290],410,'l')],
      11:[([470,415],55,'l'),([1405,1290],115,'l')],12:[([2995,2670],325,'mm')],
      13:[([2856,2670],186,'mm')],14:[([12.3,10.25],2.05,'inch'),([14.9,10.7],4.2,'inch')]}
    for index,(q,a,ks) in enumerate(comparisons,1):
        calc=[{'operation':'subtract','operands':operands,'expected_result':result,'unit':unit}
              for operands,result,unit in calculations.get(index,[])]
        add('comparison',q,a,ks,subtype='constrained_selection' if q.startswith(('Выбери','Нужен','Из ')) else 'multi_source_comparison',calculations=calc)

    ambiguous=[
      ('Какая мощность у BMW 320i?',['год или поколение','рынок при необходимости'],'Уточните год/поколение и рынок BMW 320i. Без них нельзя выбрать единственную характеристику.'),
      ('Какой привод у BMW 2-й серии?',['тип кузова','год/поколение и модификация'],'О какой 2-й серии речь: Coupé, Gran Coupé или Active Tourer? Уточните также версию и год.'),
      ('Какой багажник у BMW 5-й серии?',['Sedan или Touring','год/поколение','подняты или сложены сиденья'],'Уточните поколение/год, Sedan или Touring и положение задних сидений; при необходимости — силовую установку.'),
      ('За сколько разгоняется BMW 430i?',['год/поколение','тип кузова','интервал разгона'],'Какой год и кузов 430i вы имеете в виду и какой интервал разгона, например 0–100 км/ч?'),
      ('Какая коробка у BMW 1-й серии?',['год/поколение','модификация'],'Уточните год/поколение и модификацию 1-й серии.'),
      ('Какая операционная система стоит в BMW 3-й серии?',['год/версия обновления'],'Уточните год выпуска или обновление 3-й серии: версия системы зависит от этого.'),
      ('Какой расход у BMW 330e?',['год и кузов/версия','WLTP или реальный расход','состояние заряда для сравнения режимов'],'Уточните версию и год, интересует ли вас WLTP или реальный расход и с заряженной или разряженной батареей.'),
      ('Адаптивная M-подвеска у 4-й серии идёт в базе?',['год и кузов','модификация/пакет','рынок'],'Для какого года, кузова, модификации и рынка 4-й серии нужно проверить стандартное оснащение?'),
      ('Что из них больше?',['какие автомобили сравниваются','какая величина: габариты, салон или багажник'],'Какие автомобили сравниваем и что означает «больше»: размеры кузова, салон или багажник?'),
      ('Какой запас хода у BMW?',['модель/силовая установка','год','электрический или общий запас хода'],'Уточните модель, год и интересующий запас хода: электрический или общий.'),
      ('У BMW 120 мощность 170 или 156?',['год/поколение для привязки спецификации'],'Для какого года/поколения BMW 120? В спецификации F70 июня 2024 года 170 hp — система, а 156 hp — ДВС; уточнение версии позволит применить это к вашему вопросу.'),
      ('Какой объём топливного бака у BMW 2-й серии?',['кузов','год/поколение','модификация'],'Уточните кузов, год/поколение и модификацию 2-й серии.')]
    for q,slots,a in ambiguous:
        ks=['one_system','one_engine'] if q.startswith('У BMW 120') else []
        add('clarification',q,a,ks,behavior='clarify',subtype='underspecified_query',
            claims=['Запросить минимально достаточные недостающие параметры; допустим условный ответ с явной привязкой к версии.'],
            forbidden=['Безоговорочно выбрать одну модификацию или одно число без условий.'],
            missing_slots=slots,clarification_policy='Уточнять только параметры, влияющие на ответ; эквивалентные формулировки допустимы.')
    clear=[
      ('По спецификации BMW 120 F70 июня 2024 года какая суммарная мощность в кВт и hp?','125 кВт / 170 hp.',['one_system']),
      ('Для немецкого BMW M240i xDrive Coupé из пресс-кита июля 2021 года какое время 0–100 км/ч?','4,3 секунды.',['two_coupe']),
      ('Какой багажник у BMW 218i Active Tourer U06 из материала октября 2021 года с поднятыми и сложенными сиденьями?','470 и 1455 литров.',['active_luggage']),
      ('Назови рабочий объём BMW 320i Sedan G20 по немецкому стартовому пресс-киту октября 2018 года.','1998 см³.',['three_old']),
      ('Какой диапазон электрического пробега WLTP у BMW 330e Sedan без xDrive по немецкому обновлению мая 2024 года?','85–101 км.',['three_range']),
      ('Сколько литров в багажнике BMW 4 Series Coupé при поднятой спинке по пресс-киту июня 2020 года?','440 литров.',['four_boot']),
      ('Какова колёсная база BMW 5 Series Sedan G60 по пресс-киту мая 2023 года в миллиметрах?','2995 мм.',['five_size']),
      ('По пресс-киту февраля 2024 года у BMW 5 Series Touring G61 при занятых пяти местах сколько литров в багажнике?','570 литров.',['five_boot'])]
    for q,a,ks in clear:add('clarification',q,a,ks,subtype='fully_specified_control',forbidden=['Задать лишний уточняющий вопрос вместо доступного ответа.'])


def render():
    OUT.mkdir(exist_ok=True)
    evidence_path=OUT/'evidence.json'
    evidence_path.write_text(json.dumps(E,ensure_ascii=False,indent=2)+'\n')
    titles={'factual':'Фактологическая точность','retrieval':'Качество поиска','hallucination':'Галлюцинации и обоснованность ответа',
            'comparison':'Сравнения и подбор по условиям','clarification':'Уточнение запросов'}
    for dataset,rows in DATA.items():
        assert len(rows)==20,(dataset,len(rows))
        with (OUT/f'{dataset}.jsonl').open('w') as f:
            for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
        lines=[f'# {titles[dataset]}','', '20 примеров. Версия: pilot-v1, корпус от 2 декабря 2026 года. Эталоны и источники скрываются от оцениваемого ассистента.','']
        for r in rows:
            lines += [f"## {r['id']}",'',f"**Вопрос:** {r['question']}",'',f"**Ожидаемое поведение:** `{r['expected_behavior']}`.",'',
                      f"**Эталон:** {r['reference_answer']}",'']
            if r.get('missing_slots'):lines += ['**Недостающие параметры:** '+ '; '.join(r['missing_slots'])+'.','']
            if r['evidence_ids']:
                lines += ['**Подтверждения:**','']
                seen=set()
                for key in r['evidence_ids']:
                    ev=E[key]
                    if ev['page_id'] in seen:continue
                    seen.add(ev['page_id'])
                    lines.append(f"- [{ev['title']}, PDF стр. {ev['pdf_page']}](../{ev['pdf_path']}#page={ev['pdf_page']}) — `{ev['page_id']}`; [оригинальный источник]({ev['source_url']}).")
                lines.append('')
            else:lines += ['**Основание:** состав корпуса и ограничения из `docs/DOMAIN.md`; подтверждающей страницы нет.','']
            lines += ['**Критерии:** '+ ' '.join(r['required_claims']),'']
            if r['forbidden_claims']:lines += ['**Не допускается:** '+' '.join(r['forbidden_claims']),'']
        (OUT/f'{dataset}.md').write_text('\n'.join(lines)+'\n')
    snapshot={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [ROOT/'data/registry.json',ROOT/'data/processed/pages.jsonl',ROOT/'data/processed/chunks.jsonl']}
    manifest={'version':'pilot-v1','created_on':'2026-12-02','corpus_collected_on':'2026-12-02',
              'counts':{k:len(v) for k,v in DATA.items()},'total':sum(map(len,DATA.values())),
              'corpus_sha256':snapshot,'split_status':'pilot_unsplit; do not report as held-out test',
              'review':'manually authored and checked against corpus text; not independently double-annotated',
              'models_evaluated':False,'retrieval_labels':'known positive pages, not an exhaustive relevance judgment'}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(manifest['counts'],ensure_ascii=False,indent=2))


if __name__=='__main__':
    build();render()
