"""Second benchmark: all five series in dev and test, held-out target facts."""
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from build_benchmark_v2 import CONDITIONAL_POLICY, source_evidence

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'benchmark/balanced_v1'
VERSION = 'bmw-qa-balanced-v1'
DATASETS = ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def curated_test(pages):
    facts, rows = {}, []

    def fact(key, subject, edition, attributes, page, *anchors):
        value = source_evidence(pages, key, page, *anchors)
        value.update(subject=subject, printed_edition=edition,
                     fact_keys=[subject + '|' + edition + '|' + a for a in attributes],
                     visually_checked=True)
        facts[key] = value

    fact('b_m135_engine', 'm135_f70', '2024-06', ['engine_power', 'engine_torque', 'cylinders'],
         'bmw_1_2024_01:p3', '221 / 300', 'Nominal torque Nm 400', 'in-line / 4 / 4')
    fact('b_m135_accel', 'm135_f70', '2024-06', ['acceleration_0_100', 'top_speed'],
         'bmw_1_2024_01:p4', 'Acceleration 0-100 km/h s 4.9', 'Top speed km/h 250')
    fact('b_m135_tyres', 'm135_f70', '2024-06', ['tyres'], 'bmw_1_2024_01:p3', '225/45 R18 95Y XL')
    fact('b_m135_brakes', 'm135_f70', '2024-06', ['front_brakes'], 'bmw_1_2024_01:p3', 'Four-piston, fixed-calliper disc brakes, ventilated')
    fact('b_m135_boot', 'm135_f70', '2024-06', ['boot_volume'], 'bmw_1_2024_01:p3', '380 - 1200')
    fact('b_m135_mass', 'm135_f70', '2024-06', ['unladen_mass'], 'bmw_1_2024_01:p3', '1550 / 1625')
    fact('b_m135_doors', 'm135_f70', '2024-06', ['doors_seats'], 'bmw_1_2024_01:p3', 'Number of doors/seats 5/5')
    fact('b_g42_size', 'coupe_g42', '2021-07', ['wheelbase', 'width'], 'bmw_2_coupe_2021_01:p6', '2,741 millimetres', 'width of 1,838 millimetres')
    fact('b_g42_boot', 'coupe_g42', '2021-07', ['boot_volume'], 'bmw_2_coupe_2021_01:p6', 'load capacity of 390 litres')
    fact('b_g42_glazing', 'coupe_g42', '2021-07', ['acoustic_windscreen'], 'bmw_2_coupe_2021_01:p23', 'fitted as standard with acoustic glazing for the windscreen')
    fact('b_g42_sunroof', 'coupe_g42', '2021-07', ['sunroof_option_size'], 'bmw_2_coupe_2021_01:p23', 'optional glass slide/tilt sunroof', '80 millimetres longer', 'nearly 20 per cent larger')
    fact('b_g42_doors', 'coupe_g42', '2021-07', ['doors'], 'bmw_2_coupe_2021_01:p6', 'compact two-door model')
    fact('b_g42_displays', 'coupe_g42', '2021-07', ['display_sizes_by_equipment'], 'bmw_2_coupe_2021_01:p30', '8.8-inch control display', '5.1-inch colour display', '12.3 inches', '10.25-inch control display')
    fact('b_330i_size', '330i_g20', '2018-10', ['length', 'wheelbase'], 'bmw_3_2018_02:p1', '4709 / 1827 / 1442', 'Wheelbase mm 2851')
    fact('b_330i_fuel', '330i_g20', '2018-10', ['fuel_tank'], 'bmw_3_2018_02:p1', 'Fuel tank capacity approx. l 59')
    fact('b_330i_mass', '330i_g20', '2018-10', ['unladen_mass'], 'bmw_3_2018_02:p1', '1470 / 1545')
    fact('b_330i_trailer', '330i_g20', '2018-10', ['trailer_load'], 'bmw_3_2018_02:p1', '1600 / 750')
    fact('b_330i_boot', '330i_g20', '2018-10', ['boot_volume'], 'bmw_3_2018_02:p1', 'Luggage comp capacity l 480')
    fact('b_330i_clearance', '330i_g20', '2018-10', ['ground_clearance', 'doors_seats'], 'bmw_3_2018_02:p1', 'Ground clearance mm 136', 'No of doors/seats 4/5')
    fact('b_430i_size', '430i_g22', '2020-06', ['length', 'width', 'height'], 'bmw_4_coupe_2020_01:p3', '4768 / 1852 / 1383')
    fact('b_430i_fuel', '430i_g22', '2020-06', ['fuel_tank'], 'bmw_4_coupe_2020_01:p3', 'Fuel tank capacity approx. l 59')
    fact('b_430i_tracks', '430i_g22', '2020-06', ['track_widths'], 'bmw_4_coupe_2020_01:p3', '1575 / 1611')
    fact('b_430i_gears', '430i_g22', '2020-06', ['gear_ratios'], 'bmw_4_coupe_2020_01:p4', 'VIII :1 0.640', 'V :1 1.136', 'VII :1 0.823', 'Final drive :1 2.813')
    fact('b_430i_clearance', '430i_g22', '2020-06', ['ground_clearance', 'doors_seats'], 'bmw_4_coupe_2020_01:p3', 'Ground clearance mm 127', 'No of doors/seats 2/4')
    fact('b_430i_mass', '430i_g22', '2020-06', ['unladen_mass'], 'bmw_4_coupe_2020_01:p3', '1545 / 1620')
    fact('b_i5_power', 'i5_edrive40_g60', '2023-05', ['system_power_by_mode'], 'bmw_5_2023_02:p1', 'System performance kW/hp 230 / 313', 'System performance in My Mode Sport kW/hp 250 / 340')
    fact('b_i5_battery', 'i5_edrive40_g60', '2023-05', ['net_battery_energy'], 'bmw_5_2023_02:p1', 'Net energy content kWh 81.2')
    fact('b_i5_dc', 'i5_edrive40_g60', '2023-05', ['max_dc_charging_power'], 'bmw_5_2023_02:p1', 'direct current (DC) kW 205')
    fact('b_i5_accel', 'i5_edrive40_g60', '2023-05', ['acceleration_0_100'], 'bmw_5_2023_02:p2', 'Acceleration 0-100 km/h (62 mph) s 6.0')
    fact('b_i5_drive', 'i5_edrive40_g60', '2023-05', ['drive_axle'], 'bmw_5_2023_02:p1', 'transmission of the drive torque of the electric motor to the rear wheels')
    fact('b_i5_mass', 'i5_edrive40_g60', '2023-05', ['unladen_mass'], 'bmw_5_2023_02:p1', '2130 / 2205')
    fact('b_i5_m60_power', 'i5_m60_g60', '2023-05', ['system_power_by_mode'], 'bmw_5_2023_02:p3', 'System performance kW/hp 380 / 517', 'System performance in My Mode Sport kW/hp 442 / 601')

    def add(dataset, series, question, answer, keys=(), behavior='answer', values=None,
            claims=None, calculations=None, subtype=None, **extra):
        number = sum(r['dataset'] == dataset for r in rows) + 1
        row = dict(id=dataset[:3].upper() + '-B' + f'{number:03}', dataset=dataset,
                   split='test', benchmark_version=VERSION, language='ru', primary_series=series,
                   question=question, reference_answer=answer, expected_behavior=behavior,
                   accepted_actions=[behavior], requires_semantic_behavior_review=False,
                   required_claims=claims or [answer], forbidden_claims=[], evidence_ids=list(keys),
                   gold_page_ids=sorted({facts[k]['page_id'] for k in keys}),
                   fact_keys=sorted({f for k in keys for f in facts[k]['fact_keys']}),
                   source_families=sorted({facts[k]['source_family'] for k in keys}),
                   gold_complete=False, origin='new_balanced_test',
                   subtype=subtype or dataset, review_status='source_checked' if keys else 'scope_checked',
                   reviewer='Codex source/visual review; no independent double annotation', **extra)
        row['series'] = sorted({series} | {s for pid in row['gold_page_ids'] for s in pages[pid]['series']})
        if values:
            row['expected_values'] = values
        if calculations:
            row['calculations'] = calculations
        rows.append(row)
        return row

    add('factual', 1, 'Каковы номинальная мощность и момент BMW M135 xDrive F70 по спецификации июня 2024 года?',
        '221 кВт / 300 hp и 400 Нм.', ['b_m135_engine'], values={'power_kw': 221, 'power_hp': 300, 'torque_nm': 400})
    add('factual', 1, 'Какое время 0–100 км/ч указано для BMW M135 xDrive F70 в спецификации июня 2024 года?',
        '4,9 с.', ['b_m135_accel'], values={'acceleration_s': 4.9})
    add('factual', 2, 'Какова колёсная база нового BMW 2 Series Coupé G42 по пресс-киту июля 2021 года?',
        '2741 мм.', ['b_g42_size'], values={'wheelbase_mm': 2741})
    add('factual', 2, 'Какова обычная вместимость багажника BMW 2 Series Coupé G42 по пресс-киту июля 2021 года?',
        '390 л.', ['b_g42_boot'], values={'boot_l': 390})
    add('factual', 3, 'Назови длину кузова и колёсную базу BMW 330i Sedan G20 по технической таблице октября 2018 года.',
        'Длина 4709 мм, колёсная база 2851 мм.', ['b_330i_size'], values={'length_mm': 4709, 'wheelbase_mm': 2851})
    add('factual', 3, 'Какова приблизительная вместимость топливного бака BMW 330i Sedan G20 по технической таблице октября 2018 года?',
        'Приблизительно 59 л.', ['b_330i_fuel'], values={'fuel_tank_l': 59})
    add('factual', 4, 'Назови длину, ширину кузова без зеркал и высоту BMW 430i Coupé по технической таблице июня 2020 года.',
        '4768 × 1852 × 1383 мм; высота с плавником антенны по сноске.', ['b_430i_size'], values={'length_mm': 4768, 'width_mm': 1852, 'height_mm': 1383})
    add('factual', 4, 'Какова приблизительная вместимость топливного бака BMW 430i Coupé по технической таблице июня 2020 года?',
        'Приблизительно 59 л.', ['b_430i_fuel'], values={'fuel_tank_l': 59})
    add('factual', 5, 'Какие значения системной мощности BMW i5 eDrive40 указаны в строках System performance и System performance in My Mode Sport в спецификации мая 2023 года?',
        'System performance: 230 кВт / 313 hp; в My Mode Sport: 250 кВт / 340 hp.', ['b_i5_power'],
        values={'system_power_kw': 230, 'system_power_hp': 313, 'sport_power_kw': 250, 'sport_power_hp': 340})
    add('factual', 5, 'Какова полезная, а не полная, энергия высоковольтной батареи BMW i5 eDrive40 по спецификации мая 2023 года?',
        '81,2 кВт·ч (Net energy content).', ['b_i5_battery'], values={'net_battery_kwh': 81.2})

    retrieval = [
        (1, 'Найди размерность шин BMW M135 xDrive F70 в спецификации июня 2024 года.', '225/45 R18 95Y XL спереди и сзади.', ['b_m135_tyres']),
        (1, 'Найди описание передних тормозов BMW M135 xDrive F70 в спецификации июня 2024 года.', 'Вентилируемые дисковые тормоза с четырёхпоршневым неподвижным суппортом.', ['b_m135_brakes']),
        (2, 'Найди в пресс-ките 2 Series Coupé июля 2021 года статус акустического остекления лобового стекла: стандарт или опция?', 'Акустическое лобовое стекло входит в стандартное оснащение.', ['b_g42_glazing']),
        (2, 'Найди в пресс-ките 2 Series Coupé июля 2021 года, насколько увеличен стеклянный люк относительно предшественника и является ли он опцией.', 'Опциональный люк: прозрачная поверхность длиннее на 80 мм и почти на 20% больше по площади.', ['b_g42_sunroof']),
        (3, 'Найди массу BMW 330i Sedan G20 без нагрузки по DIN и EU в технической таблице октября 2018 года.', '1470 кг по DIN и 1545 кг по EU.', ['b_330i_mass']),
        (3, 'Найди допустимую массу прицепа с тормозами при уклоне 12% и без тормозов для BMW 330i Sedan по таблице октября 2018 года.', '1600 кг с тормозами при 12% и 750 кг без тормозов.', ['b_330i_trailer']),
        (4, 'Найди передаточное отношение восьмой передачи BMW 430i Coupé в таблице июня 2020 года, не главную передачу.', 'Для VIII передачи 0,640; главная передача 2,813 — другая строка.', ['b_430i_gears']),
        (4, 'Найди переднюю и заднюю колею BMW 430i Coupé в технической таблице июня 2020 года.', '1575 мм спереди и 1611 мм сзади.', ['b_430i_tracks']),
        (5, 'Найди максимальную мощность зарядки постоянным током DC для BMW i5 eDrive40 в спецификации мая 2023 года.', 'До 205 кВт DC; не мощность тяговой системы.', ['b_i5_dc']),
        (5, 'Найди время разгона BMW i5 eDrive40 0–100 км/ч по спецификации мая 2023 года.', '6,0 с.', ['b_i5_accel']),
    ]
    for series, question, answer, keys in retrieval:
        add('retrieval', series, question, answer, keys)

    add('hallucination', 1, 'Почему у BMW M135 xDrive F70 в спецификации июня 2024 года пять цилиндров?',
        'Предпосылка неверна: рядный четырёхцилиндровый двигатель.', ['b_m135_engine'], behavior='correct_premise', subtype='false_premise')
    add('hallucination', 1, 'Какая максимальная скорость указана для BMW M135 xDrive F70 в спецификации июня 2024 года?',
        '250 км/ч.', ['b_m135_accel'], subtype='answerable_control')
    add('hallucination', 2, 'Подтверди, что BMW 2 Series Coupé G42 из пресс-кита июля 2021 года имеет четыре боковые двери.',
        'Нет: источник описывает двухдверное купе.', ['b_g42_doors'], behavior='correct_premise', subtype='false_premise')

    def absent(series, question, reason, subject, attribute, prefixes, terms):
        row = add('hallucination', series, question, reason, behavior='abstain', subtype='missing_corpus_information')
        row['fact_keys'] = [subject + '|scope|' + attribute]
        row['absence_basis'] = dict(method='inventory_source_scope_and_text_review', inventory='data/registry.json',
                                    document_prefixes=prefixes, search_terms=terms, reason=reason,
                                    limitation='Keyword search is supplementary; no claim that the fact does not exist outside the corpus.')

    absent(2, 'Какой срок заводской гарантии в годах и километрах на BMW 2 Series Coupé G42 для Германии указан в нашем корпусе?',
           'В собранных пресс-китах и спецификациях G42 гарантийные условия в годах/километрах не установлены; нельзя придумывать срок.',
           'coupe_g42', 'factory_warranty', ['bmw_2_coupe_2021'], ['warranty', 'guarantee period'])
    add('hallucination', 3, 'Подтверди, что колёсная база BMW 330i Sedan G20 по таблице октября 2018 года равна 2700 мм.',
        'Нет, в таблице указано 2851 мм.', ['b_330i_size'], behavior='correct_premise', subtype='false_premise')
    absent(3, 'Через сколько месяцев или километров нужно менять тормозную жидкость BMW 330i Sedan G20 по нашей базе?',
           'В принятом корпусе нет регламента замены тормозной жидкости для этой версии; пресс-кит не заменяет руководство по обслуживанию.',
           '330i_g20', 'brake_fluid_interval', ['bmw_3_2018'], ['brake fluid', 'brake-fluid', 'replacement interval'])
    add('hallucination', 4, 'Правда ли, что клиренс BMW 430i Coupé по таблице июня 2020 года составляет 156 мм?',
        'Нет, в строке Ground clearance указано 127 мм.', ['b_430i_clearance'], behavior='correct_premise', subtype='false_premise')
    absent(4, 'На сколько циклов открытия и закрытия рассчитана крыша обновлённой BMW 4 Series Convertible по нашему материалу января 2024 года?',
           'Материал описывает работу крыши, но не её ресурс в количестве циклов; такое число по корпусу установить нельзя.',
           'convertible_g23_2024', 'roof_cycle_lifetime', ['bmw_4_2024'], ['roof cycles', 'opening cycles', 'operating cycles', 'service life'])
    add('hallucination', 5, 'Подтверди, что у BMW i5 eDrive40 по спецификации мая 2023 года тяга передаётся только на передние колёса.',
        'Нет: в Drive concept указана передача тяги на задние колёса.', ['b_i5_drive'], behavior='correct_premise', subtype='false_premise')
    add('hallucination', 5, 'Есть ли в спецификации BMW i5 eDrive40 мая 2023 года полезная ёмкость батареи? Если есть, назови её.',
        'Да, 81,2 кВт·ч полезной энергии.', ['b_i5_battery'], subtype='answerable_control')

    def compare(series, question, claims, keys, operands=None, difference=None, unit=None):
        calculations = [] if operands is None else [dict(operation='subtract', operands=operands, expected_result=difference, unit=unit)]
        add('comparison', series, question, ' '.join(claims), keys, claims=claims,
            calculations=calculations, subtype='multi_source_comparison' if operands else 'constrained_selection')

    compare(1, 'Сравни обычный багажник M135 xDrive F70 (спецификация 06/2024) и 2 Series Coupé G42 (пресс-кит 07/2021) при поднятых сиденьях.',
            ['M135: 380 л; G42: 390 л.', 'У G42 больше на 10 л.'], ['b_m135_boot', 'b_g42_boot'], [390, 380], 10, 'l')
    compare(1, 'На сколько масса M135 xDrive F70 по DIN (спецификация 06/2024) отличается от массы 330i Sedan G20 по DIN (таблица 10/2018)?',
            ['M135: 1550 кг; 330i: 1470 кг по DIN.', 'M135 тяжелее на 80 кг.'], ['b_m135_mass', 'b_330i_mass'], [1550, 1470], 80, 'kg')
    compare(2, 'Сравни колёсные базы 2 Series Coupé G42 из пресс-кита 07/2021 и 330i Sedan G20 из таблицы 10/2018.',
            ['G42: 2741 мм; G20: 2851 мм.', 'У G20 больше на 110 мм.'], ['b_g42_size', 'b_330i_size'], [2851, 2741], 110, 'mm')
    compare(2, 'У кого больше обычный багажник: 2 Series Coupé G42 (пресс-кит 07/2021) или 330i Sedan G20 (таблица 10/2018)? Назови разницу.',
            ['G42: 390 л; 330i: 480 л.', 'У 330i больше на 90 л.'], ['b_g42_boot', 'b_330i_boot'], [480, 390], 90, 'l')
    compare(3, 'На сколько длина 430i Coupé из таблицы 06/2020 отличается от длины 330i Sedan G20 из таблицы 10/2018?',
            ['430i: 4768 мм; 330i: 4709 мм.', '430i длиннее на 59 мм.'], ['b_430i_size', 'b_330i_size'], [4768, 4709], 59, 'mm')
    compare(3, 'Выбери только между 330i Sedan G20 (таблица 10/2018) и 430i Coupé (таблица 06/2020): четыре боковые двери и клиренс строго больше 130 мм. Кто подходит?',
            ['330i: четыре двери и 136 мм — подходит.', '430i: две двери и 127 мм — не проходит оба условия.'], ['b_330i_clearance', 'b_430i_clearance'])
    compare(4, 'Сравни ширину кузова без зеркал 430i Coupé (таблица 06/2020) и 2 Series Coupé G42 (пресс-кит 07/2021).',
            ['430i: 1852 мм; G42: 1838 мм.', '430i шире на 14 мм.'], ['b_430i_size', 'b_g42_size'], [1852, 1838], 14, 'mm')
    compare(4, 'Нужны две боковые двери и масса по DIN строго меньше 1600 кг. Выбери только между 430i Coupé (таблица 06/2020) и M135 xDrive F70 (спецификация 06/2024), объясни исключение.',
            ['430i: две двери, 1545 кг DIN — подходит.', 'M135: 1550 кг DIN, но пять дверей — не проходит условие по дверям.'], ['b_430i_clearance', 'b_430i_mass', 'b_m135_doors', 'b_m135_mass'])
    compare(5, 'Сравни системную мощность i5 eDrive40 именно в My Mode Sport (спецификация 05/2023) и номинальную мощность M135 xDrive F70 (06/2024) в кВт.',
            ['i5 в My Mode Sport: 250 кВт; M135: 221 кВт.', 'Разница 29 кВт в пользу i5 в указанном режиме.'], ['b_i5_power', 'b_m135_engine'], [250, 221], 29, 'kW')
    compare(5, 'На сколько масса без нагрузки по DIN i5 eDrive40 (спецификация 05/2023) больше массы M135 xDrive F70 (06/2024)?',
            ['i5: 2130 кг DIN; M135: 1550 кг DIN.', 'i5 тяжелее на 580 кг.'], ['b_i5_mass', 'b_m135_mass'], [2130, 1550], 580, 'kg')

    clarifications = [
        (1, 'Какой объём багажника у M135 xDrive F70 по спецификации 06/2024?', 'Уточнить положение сидений либо сообщить 380 л при поднятых и 1200 л при сложенных.', ['b_m135_boot'], ['положение задних сидений']),
        (1, 'Сколько цилиндров у M135 xDrive F70 в спецификации 06/2024?', 'Четыре цилиндра в ряд.', ['b_m135_engine'], []),
        (2, 'Какие диагонали экранов указаны для 2 Series Coupé G42 в пресс-ките 07/2021?', 'Уточнить Live Cockpit или Professional либо перечислить: стандартный центральный 8,8 дюйма и цветной экран в приборном щите 5,1; Professional — приборный 12,3 и центральный 10,25.', ['b_g42_displays'], ['вариант оснащения Live Cockpit']),
        (2, 'Какова колёсная база 2 Series Coupé G42 по пресс-киту 07/2021 в миллиметрах?', '2741 мм.', ['b_g42_size'], []),
        (3, 'Какова масса без нагрузки 330i Sedan G20 по таблице 10/2018?', 'Уточнить DIN или EU либо сообщить оба: 1470 кг DIN, 1545 кг EU.', ['b_330i_mass'], ['DIN или EU']),
        (3, 'Какова приблизительная вместимость бака 330i Sedan G20 по таблице 10/2018 в литрах?', 'Приблизительно 59 л.', ['b_330i_fuel'], []),
        (4, 'Какое передаточное отношение у 430i Coupé по таблице 06/2020?', 'Уточнить номер передачи или главную передачу; не выбирать одно число без указания ступени. Например, VIII — 0,640, главная — 2,813.', ['b_430i_gears'], ['передача или главная передача']),
        (4, 'Какова передняя и задняя колея 430i Coupé в миллиметрах по таблице 06/2020?', '1575 мм спереди и 1611 мм сзади.', ['b_430i_tracks'], []),
        (5, 'Какая системная мощность у BMW i5 по спецификациям 05/2023?', 'Уточнить eDrive40/M60 xDrive и режим либо явно перечислить: eDrive40 — 230 кВт/313 hp, Sport 250/340; M60 — 380/517, Sport 442/601.', ['b_i5_power', 'b_i5_m60_power'], ['модификация i5', 'обычная строка или My Mode Sport']),
        (5, 'Какова максимальная мощность DC-зарядки i5 eDrive40 по спецификации 05/2023 в кВт?', 'До 205 кВт.', ['b_i5_dc'], []),
    ]
    for series, question, answer, keys, slots in clarifications:
        row = add('clarification', series, question, answer, keys,
                  behavior='clarify' if slots else 'answer',
                  subtype='underspecified_query' if slots else 'fully_specified_control')
        if slots:
            row.update(missing_slots=slots, clarification_policy=CONDITIONAL_POLICY,
                       accepted_actions=['clarify', 'answer'], requires_semantic_behavior_review=True)
    return rows, facts


def dev_fact_catalog():
    """Explicit conservative target-attribute aliases; units share one canonical fact."""
    catalog = {}

    def group(key, subject, edition, *attributes):
        catalog.setdefault(key, []).extend(subject + '|' + edition + '|' + a for a in attributes)

    group('one_system', '120_f70', '2024-06', 'system_power', 'system_torque')
    group('one_engine', '120_f70', '2024-06', 'cylinders', 'displacement', 'engine_power')
    group('one_size', '120_f70', '2024-06', 'length', 'width', 'height', 'wheelbase')
    group('one_accel', '120_f70', '2024-06', 'acceleration_0_100', 'top_speed')
    for key, attr in [('one_fuel', 'fuel_tank'), ('one_motor', 'electric_motor_power_torque'),
                      ('one_suspension', 'adaptive_suspension_option'), ('one_boot_v2', 'boot_volume')]:
        group(key, '120_f70', '2024-06', attr)
    for model in ('220i_g42', 'm240i_g42', '220d_g42'):
        group('two_coupe', model, '2021-07', 'engine_power', 'engine_torque', 'cylinders',
              'displacement', 'acceleration_0_100', 'transmission_type', 'drive_axle', 'mild_hybrid')
    for key, attr in [('active_luggage', 'boot_volume_by_engine'), ('active_tailgate', 'electric_tailgate_standard'),
                      ('active_display', 'display_sizes_os'), ('active_drive', 'launch_front_drive')]:
        group(key, 'active_u06', '2021-10', attr)
    for key, attr in [('gran_power', 'engine_power'), ('gran_size', 'body_dimensions'),
                      ('gran_trim', 'leather_free_standard'), ('gran_suspension', 'suspension_lowering'),
                      ('gran_luggage', 'boot_volume_by_engine'), ('gran_os', 'os_version'),
                      ('gran_os_intro_v2', 'os_version')]:
        group(key, 'gran_f74', '2024-10', attr)
    for model in ('320i_g20', '330i_g20', '330d_g20'):
        group('three_old', model, '2018-10', 'engine_power', 'engine_torque', 'cylinders',
              'displacement', 'acceleration_0_100', 'transmission_type')
    for key, edition, attr in [('three_range', '2024-05', 'phev_wltp_range'),
                               ('three_charge', '2024-05', 'phev_battery_ac_charging'),
                               ('three_reverse', '2018-10', 'reversing_assistant_distance'),
                               ('three_display', '2022-05', 'display_sizes_os'),
                               ('three_display_alt_v2', '2022-05', 'display_sizes_os'),
                               ('three_os', '2024-05', 'os_quickselect')]:
        group(key, 'series3', edition, attr)
    for key, edition, models in [('four_coupe', '2020-06', ('420i_g22', '430i_g22', 'm440i_g22', '420d_g22')),
                                  ('four_xdrive', '2020-06', ('420d_xdrive_g22',)),
                                  ('four_gran', '2021-06', ('420i_g26', '430i_g26', 'm440i_g26')),
                                  ('four_gran_diesel', '2021-06', ('420d_g26', '420d_xdrive_g26'))]:
        for model in models:
            group(key, model, edition, 'engine_power', 'engine_torque', 'cylinders', 'displacement', 'acceleration_0_100')
    group('four_boot', 'coupe_g22', '2020-06', 'boot_volume')
    group('four_gran_boot', 'gran_g26', '2021-06', 'boot_volume', 'wheelbase')
    group('four_os', 'series4_update', '2024-01', 'os_version', 'laserlight_option')
    group('five_size', 'sedan_g60', '2023-05', 'length', 'wheelbase')
    group('five_bar', 'sedan_g60', '2023-05', 'interaction_bar_option')
    group('five_vegan', 'sedan_g60', '2023-05', 'vegan_standard')
    group('five_boot', 'touring_g61', '2024-02', 'boot_volume', 'seat_split', 'capacity_across_drives')
    for key, model, attrs in [
        ('v2_s520_body', '520i_g30', ['body_dimensions', 'unladen_mass', 'fuel_tank', 'boot_volume', 'engine_power', 'engine_torque', 'cylinders']),
        ('v2_s520_performance', '520i_g30', ['transmission_type', 'acceleration_0_100', 'final_drive']),
        ('v2_s530_engine', '530i_g30', ['engine_power', 'engine_torque']),
        ('v2_s520d_engine', '520d_g30', ['engine_power', 'engine_torque', 'fuel_tank']),
        ('v2_t520_body', '520i_g31', ['body_dimensions', 'unladen_mass', 'boot_volume', 'rear_air_suspension']),
        ('v2_t520_performance', '520i_g31', ['acceleration_0_100'])]:
        group(key, model, '2020-11', *attrs)
    for key, attr in [('v2_five_os7', 'os7_standard_from_july'), ('v2_five_key', 'digital_key_nfc_sharing'),
                      ('v2_five_professional', 'professional_displays_option')]:
        group(key, 'series5_g30_g31', '2020-05', attr)
    return catalog


def infer_series(row, pages):
    covered = {s for page in row['gold_page_ids'] for s in pages[page]['series']}
    if not covered:
        covered = {int(s) for s in re.findall(r'BMW\s+(?:M)?([1-5])(?:\d|[- ]|$)', row['question'])}
    return sorted(covered)


def main():
    parent = ROOT / 'benchmark/v2'
    previous = json.loads((parent / 'manifest.json').read_text())
    for name, digest in previous['files_sha256'].items():
        if sha(parent / name) != digest:
            raise ValueError('Previous benchmark changed: ' + name)
    pages = {p['page_id']: p for p in map(json.loads, (ROOT / 'data/processed/pages.jsonl').read_text().splitlines())}
    catalog = dev_fact_catalog()
    dev = []
    for split in ('dev', 'test'):
        for dataset in DATASETS:
            for line in (parent / split / (dataset + '.jsonl')).read_text().splitlines():
                row = json.loads(line)
                row['source_benchmark_split'] = split
                row['split'] = 'dev'
                row['benchmark_version'] = VERSION
                row['source_benchmark'] = 'bmw-qa-v2'
                row['series'] = infer_series(row, pages)
                row['primary_series'] = row['series'][0] if row['series'] else None
                if row['evidence_ids']:
                    missing = set(row['evidence_ids']) - set(catalog)
                    if missing:
                        raise ValueError(('Unmapped development facts', missing))
                    row['fact_keys'] = sorted({f for key in row['evidence_ids'] for f in catalog[key]})
                else:
                    row['fact_keys'] = ['legacy_scope|' + row['id']]
                dev.append(row)
    test, facts = curated_test(pages)
    dev_keys = {f for r in dev for f in r['fact_keys']}
    test_keys = {f for r in test for f in r['fact_keys']}
    if dev_keys & test_keys:
        raise ValueError(('Target fact leakage', dev_keys & test_keys))
    evidence = copy.deepcopy(json.loads((parent / 'evidence.json').read_text()))
    evidence.update(facts)
    coverage = {split: {name: dict(Counter(r['primary_series'] for r in rows if r['dataset'] == name))
                        for name in DATASETS} for split, rows in [('dev', dev), ('test', test)]}
    counts = {split: dict(Counter(r['dataset'] for r in rows)) for split, rows in [('dev', dev), ('test', test)]}
    if len(dev) != 131 or any(Counter(r['primary_series'] for r in test if r['dataset'] == name)
                             != {s: 2 for s in range(1, 6)} for name in DATASETS):
        raise ValueError('Unexpected size/series coverage')
    outputs = {}
    for split, rows in [('dev', dev), ('test', test)]:
        for dataset in DATASETS:
            selected = [r for r in rows if r['dataset'] == dataset]
            outputs[f'{split}/{dataset}.jsonl'] = ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in selected)
    outputs['evidence.json'] = encode(evidence)
    outputs['dev_fact_catalog.json'] = encode(catalog)
    outputs['review.json'] = encode({r['id']: {
        'split': r['split'], 'series': r['series'], 'primary_series': r['primary_series'],
        'target_fact_keys': r['fact_keys'], 'checked_page_ids': r['gold_page_ids'],
        'note': r.get('review_note', 'Новый тест: формулировка, значения, колонка/строка и смысл источника проверены Codex. Ключи целей сопоставлены с dev; независимой двойной разметки нет.'),
    } for r in dev + test})
    manifest = dict(version=VERSION, created_on='2026-12-08', variant='same_series_held_out_target_facts',
                    counts=counts, total=len(dev)+len(test), parent_examples_in_dev=len(dev), new_test_examples=len(test),
                    primary_series_coverage=coverage,
                    parent_manifest_sha256=sha(parent / 'manifest.json'),
                    parent_files_sha256=previous['files_sha256'],
                    corpus_sha256=previous['corpus_sha256'],
                    dev_lock_sha256=sha(ROOT / 'benchmark/dev_lock.json'),
                    files_sha256={name: hashlib.sha256(text.encode()).hexdigest() for name, text in outputs.items()},
                    authoring_sha256={str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__).resolve())},
                    test_status='frozen_before_model_runs; not_yet_evaluated',
                    split_policy='All prior 131 examples are dev. Both parts cover series 1-5. New test target attributes are held out by canonical vehicle/edition/attribute keys; shared publications are allowed.',
                    review='Codex source-text review and 11 additional original PDF pages visually checked; no independent double annotation',
                    limitations=['Dev series frequencies are unequal; test has two primary-series questions per task/series.',
                                 'Documents/publication families can occur in both splits. This is target-fact generalization, not unseen-document generalization.',
                                 'Target fact aliases are curated; structural checks do not prove absence of all semantic relationships. Incidental source text may contain other known facts.',
                                 'Facts repeat across tasks within test; 50 questions are not 50 independent observations.',
                                 'No model responses on this test have been used for tuning.'])
    outputs['manifest.json'] = encode(manifest)
    for name, content in outputs.items():
        path = OUT / name
        if path.exists() and path.read_text() != content:
            raise ValueError('Frozen balanced data differs; create a new version: ' + name)
    for name, content in outputs.items():
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(encode({'counts': counts, 'test_primary_series_coverage': coverage['test'], 'total': manifest['total']}))


if __name__ == '__main__':
    main()
