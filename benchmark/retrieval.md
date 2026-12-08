# Качество поиска

20 примеров. Версия: pilot-v1, корпус от 2 декабря 2026 года. Эталоны и источники скрываются от оцениваемого ассистента.

## RET-001

**Вопрос:** Найди в спецификациях BMW 120 F70 июня 2024 года строку о вместимости топливного бака.

**Ожидаемое поведение:** `answer`.

**Эталон:** Приблизительно 49 л.

**Подтверждения:**

- [The new BMW 1 Series - Specifications, PDF стр. 1](../data/raw/official/bmw_1_2024_01.pdf#page=1) — `bmw_1_2024_01:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/5dfe7882-8783-4193-9798-4ca321a4f7c0/20260723090015765-780.pdf).

**Критерии:** Приблизительно 49 л.

## RET-002

**Вопрос:** Где в спецификации BMW 120 F70 июня 2024 года указаны мощность и момент электромотора мягкого гибрида?

**Ожидаемое поведение:** `answer`.

**Эталон:** 15 кВт / 20 hp и 55 Нм.

**Подтверждения:**

- [The new BMW 1 Series - Specifications, PDF стр. 1](../data/raw/official/bmw_1_2024_01.pdf#page=1) — `bmw_1_2024_01:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/5dfe7882-8783-4193-9798-4ca321a4f7c0/20260723090015765-780.pdf).

**Критерии:** 15 кВт / 20 hp и 55 Нм.

## RET-003

**Вопрос:** Найди подтверждение, что Adaptive M Suspension для BMW 120 F70 в спецификации июня 2024 года относится к опциям.

**Ожидаемое поведение:** `answer`.

**Эталон:** В разделе Driving stability systems указано optional: Adaptive M Suspension.

**Подтверждения:**

- [The new BMW 1 Series - Specifications, PDF стр. 1](../data/raw/official/bmw_1_2024_01.pdf#page=1) — `bmw_1_2024_01:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/5dfe7882-8783-4193-9798-4ca321a4f7c0/20260723090015765-780.pdf).

**Критерии:** В разделе Driving stability systems указано optional: Adaptive M Suspension.

## RET-004

**Вопрос:** Найди в стартовом пресс-ките 2 Series Coupé июля 2021 года сведения о 48-вольтовой системе BMW 220d для Германии.

**Ожидаемое поведение:** `answer`.

**Эталон:** 48-вольтовый мягкий гибрид; электрическая поддержка 8 кВт / 11 hp.

**Подтверждения:**

- [The all-new BMW 2 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_2_coupe_2021_01.pdf#page=2) — `bmw_2_coupe_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/885fd2a3-9d0b-4089-9ebc-36bc789d5d38/20260722141204119-411.pdf).

**Критерии:** 48-вольтовый мягкий гибрид; электрическая поддержка 8 кВт / 11 hp.

## RET-005

**Вопрос:** Найди подтверждение стандартного электропривода двери багажника Active Tourer U06 в материале октября 2021 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** Automatic tailgate operation указана как стандартное оснащение.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 2](../data/raw/generated/bmw_2_active_2021.pdf#page=2) — `bmw_2_active_2021_html:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).

**Критерии:** Automatic tailgate operation указана как стандартное оснащение.

## RET-006

**Вопрос:** Где указаны диагонали двух экранов Curved Display у Active Tourer U06 в материале октября 2021 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** Информационный дисплей 10,25 дюйма, центральный экран 10,7 дюйма.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 3](../data/raw/generated/bmw_2_active_2021.pdf#page=3) — `bmw_2_active_2021_html:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).

**Критерии:** Информационный дисплей 10,25 дюйма, центральный экран 10,7 дюйма.

## RET-007

**Вопрос:** Найди подтверждение стандартного салона без кожи у нового 2 Series Gran Coupé в материале октября 2024 года для Германии.

**Ожидаемое поведение:** `answer`.

**Эталон:** Салон entirely leather-free as standard; это утверждение о стандартной отделке.

**Подтверждения:**

- [The new BMW 2 Series Gran Coupé., PDF стр. 1](../data/raw/generated/bmw_2_gran_2024.pdf#page=1) — `bmw_2_gran_2024_html:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-2-series-gran-coupe_20260723095252064/).

**Критерии:** Салон entirely leather-free as standard; это утверждение о стандартной отделке.

## RET-008

**Вопрос:** Где описано занижение с Adaptive M Suspension у нового 2 Series Gran Coupé в материале октября 2024 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** Занижение до 8 мм.

**Подтверждения:**

- [The new BMW 2 Series Gran Coupé., PDF стр. 2](../data/raw/generated/bmw_2_gran_2024.pdf#page=2) — `bmw_2_gran_2024_html:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-2-series-gran-coupe_20260723095252064/).

**Критерии:** Занижение до 8 мм.

## RET-009

**Вопрос:** Найди описание предельной длины траектории Reversing Assistant у 3 Series Sedan в пресс-ките октября 2018 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** Система может повторить траекторию задним ходом на расстоянии до 50 м.

**Подтверждения:**

- [The all-new BMW 3 Series Sedan - Long Version, PDF стр. 28](../data/raw/official/bmw_3_2018_01.pdf#page=28) — `bmw_3_2018_01:p28`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/6aa6b5e3-ec74-4f19-b831-804cc2ac8f79/20260722124008488-221.pdf).

**Критерии:** Система может повторить траекторию задним ходом на расстоянии до 50 м.

## RET-010

**Вопрос:** Найди страницу с размерами экранов Curved Display обновлённой 3-й серии в пресс-ките мая 2022 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** 12,3 дюйма для приборного дисплея и 14,9 дюйма для центрального.

**Подтверждения:**

- [The new BMW 3 Series Sedan and the new BMW 3 Series Touring - Long version, PDF стр. 23](../data/raw/official/bmw_3_2022_01.pdf#page=23) — `bmw_3_2022_01:p23`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/fa7c2b7f-ed4e-425f-940b-e1e423ee5627/20260723065913063-588.pdf).

**Критерии:** 12,3 дюйма для приборного дисплея и 14,9 дюйма для центрального.

## RET-011

**Вопрос:** Где в обновлении 3-й серии мая 2024 года указана полезная ёмкость новой батареи подключаемых гибридов?

**Ожидаемое поведение:** `answer`.

**Эталон:** 19,5 кВт·ч полезной энергии.

**Подтверждения:**

- [The new BMW 3 Series Sedan and the new BMW 3 Series Touring - Long Version, PDF стр. 17](../data/raw/official/bmw_3_2024_01.pdf#page=17) — `bmw_3_2024_01:p17`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/336df5b3-5627-40e1-a7d2-38c1747d88e1/20260723090209976-479.pdf).

**Критерии:** 19,5 кВт·ч полезной энергии.

## RET-012

**Вопрос:** Найди описание QuickSelect обновлённой 3-й серии мая 2024 года: требуется ли заходить в подменю для выбора функции с главного экрана?

**Ожидаемое поведение:** `answer`.

**Эталон:** QuickSelect позволяет выбирать функции непосредственно с главного экрана без входа в подменю.

**Подтверждения:**

- [The new BMW 3 Series Sedan and the new BMW 3 Series Touring - Long Version, PDF стр. 21](../data/raw/official/bmw_3_2024_01.pdf#page=21) — `bmw_3_2024_01:p21`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/336df5b3-5627-40e1-a7d2-38c1747d88e1/20260723090209976-479.pdf).

**Критерии:** QuickSelect позволяет выбирать функции непосредственно с главного экрана без входа в подменю.

## RET-013

**Вопрос:** Найди объём багажника 4 Series Coupé при поднятой спинке по пресс-киту июня 2020 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** 440 литров.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 40](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=40) — `bmw_4_coupe_2020_02:p40`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).

**Критерии:** 440 литров.

## RET-014

**Вопрос:** Где в пресс-ките 4 Series Gran Coupé июня 2021 года указаны обычный и максимальный объёмы багажника?

**Ожидаемое поведение:** `answer`.

**Эталон:** 470 и 1290 литров.

**Подтверждения:**

- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 5](../data/raw/official/bmw_4_gran_2021_01.pdf#page=5) — `bmw_4_gran_2021_01:p5`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** 470 и 1290 литров.

## RET-015

**Вопрос:** Найди подтверждение, что задние фонари Laserlight у обновлённой 4-й серии в материале января 2024 года доступны опционально.

**Ожидаемое поведение:** `answer`.

**Эталон:** Они описаны как optionally available; нельзя считать их стандартом всех версий.

**Подтверждения:**

- [The new BMW 4 Series Coupé, the new BMW 4 Series Convertible., PDF стр. 1](../data/raw/generated/bmw_4_2024.pdf#page=1) — `bmw_4_2024_html:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-4-series-coupe-the-new-bmw-4-series-convertible/).

**Критерии:** Они описаны как optionally available; нельзя считать их стандартом всех версий.

## RET-016

**Вопрос:** Найди в пресс-ките 5 Series Sedan мая 2023 года указание, является ли BMW Interaction Bar опцией.

**Ожидаемое поведение:** `answer`.

**Эталон:** BMW Interaction Bar описана как опция.

**Подтверждения:**

- [The new BMW 5 Series - Long Version, PDF стр. 12](../data/raw/official/bmw_5_2023_01.pdf#page=12) — `bmw_5_2023_01:p12`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/4e06e8c7-a978-47ef-8851-a2e8152c9182/20260723065903659-257.pdf).

**Критерии:** BMW Interaction Bar описана как опция.

## RET-017

**Вопрос:** Где в пресс-ките 5 Series Sedan мая 2023 года сказано о полностью веганском стандартном салоне?

**Ожидаемое поведение:** `answer`.

**Эталон:** Полностью веганский интерьер указан как часть стандартного оснащения.

**Подтверждения:**

- [The new BMW 5 Series - Long Version, PDF стр. 14](../data/raw/official/bmw_5_2023_01.pdf#page=14) — `bmw_5_2023_01:p14`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/4e06e8c7-a978-47ef-8851-a2e8152c9182/20260723065903659-257.pdf).

**Критерии:** Полностью веганский интерьер указан как часть стандартного оснащения.

## RET-018

**Вопрос:** Найди схему деления спинки заднего сиденья 5 Series Touring в пресс-ките февраля 2024 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** Стандартное деление 40:20:40.

**Подтверждения:**

- [The new BMW 5 Series Touring - Long Version, PDF стр. 9](../data/raw/official/bmw_5_touring_2024_01.pdf#page=9) — `bmw_5_touring_2024_01:p9`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/e8caff37-9417-4f0d-9425-063caadfc6d0/20260723090057098-327.pdf).

**Критерии:** Стандартное деление 40:20:40.

## RET-019

**Вопрос:** Найди подтверждение одинакового объёма багажника 5 Series Touring G61 для ДВС, PHEV и электрических версий в материале февраля 2024 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** Источник указывает отсутствие различий в вместимости между этими типами привода.

**Подтверждения:**

- [The new BMW 5 Series Touring - Long Version, PDF стр. 9](../data/raw/official/bmw_5_touring_2024_01.pdf#page=9) — `bmw_5_touring_2024_01:p9`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/e8caff37-9417-4f0d-9425-063caadfc6d0/20260723090057098-327.pdf).

**Критерии:** Источник указывает отсутствие различий в вместимости между этими типами привода.

## RET-020

**Вопрос:** Где в материале 2 Series Gran Coupé октября 2024 года описана BMW Operating System 9?

**Ожидаемое поведение:** `answer`.

**Эталон:** В разделе BMW iDrive with QuickSelect and BMW Digital Premium указана OS 9.

**Подтверждения:**

- [The new BMW 2 Series Gran Coupé., PDF стр. 3](../data/raw/generated/bmw_2_gran_2024.pdf#page=3) — `bmw_2_gran_2024_html:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-2-series-gran-coupe_20260723095252064/).

**Критерии:** В разделе BMW iDrive with QuickSelect and BMW Digital Premium указана OS 9.

