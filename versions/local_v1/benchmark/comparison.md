# Сравнения и подбор по условиям

20 примеров. Версия: pilot-v1, корпус от 2 декабря 2026 года. Эталоны и источники скрываются от оцениваемого ассистента.

## COM-001

**Вопрос:** Сравни мощность, момент и 0–100 км/ч BMW 320i Sedan из немецкого пресс-кита октября 2018 года и BMW 220i Coupé из пресс-кита июля 2021 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** У обоих 135 кВт / 184 hp и 300 Нм. 320i: 7,2 с; 220i: 7,5 с. 320i быстрее на 0,3 с.

**Подтверждения:**

- [The all-new BMW 3 Series Sedan - Long Version, PDF стр. 2](../data/raw/official/bmw_3_2018_01.pdf#page=2) — `bmw_3_2018_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/6aa6b5e3-ec74-4f19-b831-804cc2ac8f79/20260722124008488-221.pdf).
- [The all-new BMW 2 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_2_coupe_2021_01.pdf#page=2) — `bmw_2_coupe_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/885fd2a3-9d0b-4089-9ebc-36bc789d5d38/20260722141204119-411.pdf).

**Критерии:** У обоих 135 кВт / 184 hp и 300 Нм. 320i: 7,2 с; 220i: 7,5 с. 320i быстрее на 0,3 с.

## COM-002

**Вопрос:** На сколько отличается мощность 430i Coupé из немецкого пресс-кита июня 2020 года от 430i Gran Coupé из пресс-кита июня 2021 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** Coupé: 190 кВт / 258 hp; Gran Coupé: 180 кВт / 245 hp. У Coupé больше на 10 кВт / 13 hp.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_gran_2021_01.pdf#page=2) — `bmw_4_gran_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** Coupé: 190 кВт / 258 hp; Gran Coupé: 180 кВт / 245 hp. У Coupé больше на 10 кВт / 13 hp.

## COM-003

**Вопрос:** Кто быстрее 0–100 км/ч: M240i xDrive Coupé по немецкому пресс-киту июля 2021 года или M440i xDrive Coupé по пресс-киту июня 2020 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** M240i: 4,3 с; M440i: 4,5 с. M240i быстрее на 0,2 с.

**Подтверждения:**

- [The all-new BMW 2 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_2_coupe_2021_01.pdf#page=2) — `bmw_2_coupe_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/885fd2a3-9d0b-4089-9ebc-36bc789d5d38/20260722141204119-411.pdf).
- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).

**Критерии:** M240i: 4,3 с; M440i: 4,5 с. M240i быстрее на 0,2 с.

## COM-004

**Вопрос:** Сравни 0–100 км/ч M440i xDrive Coupé из немецкого пресс-кита июня 2020 года и M440i xDrive Gran Coupé из пресс-кита июня 2021 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** Coupé: 4,5 с; Gran Coupé: 4,7 с. Coupé быстрее на 0,2 с.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_gran_2021_01.pdf#page=2) — `bmw_4_gran_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** Coupé: 4,5 с; Gran Coupé: 4,7 с. Coupé быстрее на 0,2 с.

## COM-005

**Вопрос:** Насколько различается 0–100 км/ч 420i Coupé из немецкого пресс-кита июня 2020 года и 420i Gran Coupé из пресс-кита июня 2021 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** 7,5 с против 7,9 с; Coupé быстрее на 0,4 с.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_gran_2021_01.pdf#page=2) — `bmw_4_gran_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** 7,5 с против 7,9 с; Coupé быстрее на 0,4 с.

## COM-006

**Вопрос:** Сравни 0–100 км/ч заднеприводных 420d Coupé и 420d Gran Coupé по немецким пресс-китам июня 2020 и июня 2021 года соответственно.

**Ожидаемое поведение:** `answer`.

**Эталон:** Coupé: 7,1 с; Gran Coupé: 7,3 с. Coupé быстрее на 0,2 с.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 3](../data/raw/official/bmw_4_gran_2021_01.pdf#page=3) — `bmw_4_gran_2021_01:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** Coupé: 7,1 с; Gran Coupé: 7,3 с. Coupé быстрее на 0,2 с.

## COM-007

**Вопрос:** Как отличается 0–100 км/ч BMW 420d xDrive Coupé из немецкого пресс-кита июня 2020 года от 420d xDrive Gran Coupé из пресс-кита июня 2021 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** 7,4 с и 7,6 с; Coupé быстрее на 0,2 с.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 3](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=3) — `bmw_4_coupe_2020_02:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 3](../data/raw/official/bmw_4_gran_2021_01.pdf#page=3) — `bmw_4_gran_2021_01:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** 7,4 с и 7,6 с; Coupé быстрее на 0,2 с.

## COM-008

**Вопрос:** Сравни багажники 218i Active Tourer U06 по материалу октября 2021 года и 5 Series Touring G61 по материалу февраля 2024 года — до и после складывания сидений.

**Ожидаемое поведение:** `answer`.

**Эталон:** Active Tourer: 470–1455 л; 5 Touring: 570–1700 л. У 5 Touring больше на 100 л при поднятых и на 245 л при сложенных спинках.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 2](../data/raw/generated/bmw_2_active_2021.pdf#page=2) — `bmw_2_active_2021_html:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).
- [The new BMW 5 Series Touring - Long Version, PDF стр. 9](../data/raw/official/bmw_5_touring_2024_01.pdf#page=9) — `bmw_5_touring_2024_01:p9`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/e8caff37-9417-4f0d-9425-063caadfc6d0/20260723090057098-327.pdf).

**Критерии:** Active Tourer: 470–1455 л; 5 Touring: 570–1700 л. У 5 Touring больше на 100 л при поднятых и на 245 л при сложенных спинках.

## COM-009

**Вопрос:** У кого больше обычный багажник: 4 Series Coupé по пресс-киту июня 2020 года или 4 Series Gran Coupé по пресс-киту июня 2021 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** 440 л у Coupé, 470 л у Gran Coupé; у Gran Coupé больше на 30 л.

**Подтверждения:**

- [The new BMW 4 Series Coupé - Long Version, PDF стр. 40](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=40) — `bmw_4_coupe_2020_02:p40`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 5](../data/raw/official/bmw_4_gran_2021_01.pdf#page=5) — `bmw_4_gran_2021_01:p5`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** 440 л у Coupé, 470 л у Gran Coupé; у Gran Coupé больше на 30 л.

## COM-010

**Вопрос:** Сравни обычный и максимальный багажник 4 Series Gran Coupé 2021 и 5 Series Touring G61 2024 по нашим пресс-китам.

**Ожидаемое поведение:** `answer`.

**Эталон:** 470/1290 л против 570/1700 л. У 5 Touring больше на 100/410 л соответственно.

**Подтверждения:**

- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 5](../data/raw/official/bmw_4_gran_2021_01.pdf#page=5) — `bmw_4_gran_2021_01:p5`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).
- [The new BMW 5 Series Touring - Long Version, PDF стр. 9](../data/raw/official/bmw_5_touring_2024_01.pdf#page=9) — `bmw_5_touring_2024_01:p9`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/e8caff37-9417-4f0d-9425-063caadfc6d0/20260723090057098-327.pdf).

**Критерии:** 470/1290 л против 570/1700 л. У 5 Touring больше на 100/410 л соответственно.

## COM-011

**Вопрос:** Сравни багажник 220i Active Tourer U06 из материала октября 2021 года и 4 Series Gran Coupé из пресс-кита июня 2021 года. Что меняется после складывания сидений?

**Ожидаемое поведение:** `answer`.

**Эталон:** При поднятых спинках Gran Coupé больше: 470 против 415 л, разница 55 л. При сложенных Active Tourer больше: 1405 против 1290 л, разница 115 л.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 2](../data/raw/generated/bmw_2_active_2021.pdf#page=2) — `bmw_2_active_2021_html:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 5](../data/raw/official/bmw_4_gran_2021_01.pdf#page=5) — `bmw_4_gran_2021_01:p5`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** При поднятых спинках Gran Coupé больше: 470 против 415 л, разница 55 л. При сложенных Active Tourer больше: 1405 против 1290 л, разница 115 л.

## COM-012

**Вопрос:** На сколько колёсная база 5 Series Sedan G60 из пресс-кита мая 2023 года больше базы BMW 120 F70 из спецификации июня 2024 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** 2995 − 2670 = 325 мм.

**Подтверждения:**

- [The new BMW 5 Series - Long Version, PDF стр. 9](../data/raw/official/bmw_5_2023_01.pdf#page=9) — `bmw_5_2023_01:p9`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/4e06e8c7-a978-47ef-8851-a2e8152c9182/20260723065903659-257.pdf).
- [The new BMW 1 Series - Specifications, PDF стр. 1](../data/raw/official/bmw_1_2024_01.pdf#page=1) — `bmw_1_2024_01:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/5dfe7882-8783-4193-9798-4ca321a4f7c0/20260723090015765-780.pdf).

**Критерии:** 2995 − 2670 = 325 мм.

## COM-013

**Вопрос:** Сравни колёсные базы 2 Series Gran Coupé из материала октября 2024 года и 4 Series Gran Coupé из пресс-кита июня 2021 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** 2670 и 2856 мм; у 4 Series Gran Coupé больше на 186 мм.

**Подтверждения:**

- [The new BMW 2 Series Gran Coupé., PDF стр. 1](../data/raw/generated/bmw_2_gran_2024.pdf#page=1) — `bmw_2_gran_2024_html:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-2-series-gran-coupe_20260723095252064/).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 5](../data/raw/official/bmw_4_gran_2021_01.pdf#page=5) — `bmw_4_gran_2021_01:p5`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).

**Критерии:** 2670 и 2856 мм; у 4 Series Gran Coupé больше на 186 мм.

## COM-014

**Вопрос:** Сравни диагонали приборного и центрального экранов Active Tourer U06 из материала октября 2021 года и 3-й серии из пресс-кита мая 2022 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** Active Tourer: 10,25/10,7 дюйма; 3-я серия: 12,3/14,9. У 3-й серии больше на 2,05/4,2 дюйма соответственно.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 3](../data/raw/generated/bmw_2_active_2021.pdf#page=3) — `bmw_2_active_2021_html:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).
- [The new BMW 3 Series Sedan and the new BMW 3 Series Touring - Long version, PDF стр. 23](../data/raw/official/bmw_3_2022_01.pdf#page=23) — `bmw_3_2022_01:p23`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/fa7c2b7f-ed4e-425f-940b-e1e423ee5627/20260723065913063-588.pdf).

**Критерии:** Active Tourer: 10,25/10,7 дюйма; 3-я серия: 12,3/14,9. У 3-й серии больше на 2,05/4,2 дюйма соответственно.

## COM-015

**Вопрос:** Какие версии BMW Operating System указаны у Active Tourer U06 в материале октября 2021 года и нового 2 Series Gran Coupé в материале октября 2024 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** OS 8 и OS 9 соответственно; это разные кузова и поколения, а не одно обновление одного автомобиля.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 3](../data/raw/generated/bmw_2_active_2021.pdf#page=3) — `bmw_2_active_2021_html:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).
- [The new BMW 2 Series Gran Coupé., PDF стр. 3](../data/raw/generated/bmw_2_gran_2024.pdf#page=3) — `bmw_2_gran_2024_html:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-2-series-gran-coupe_20260723095252064/).

**Критерии:** OS 8 и OS 9 соответственно; это разные кузова и поколения, а не одно обновление одного автомобиля.

## COM-016

**Вопрос:** Сравни Operating System обновлений 3-й серии мая 2022 и мая 2024 года.

**Ожидаемое поведение:** `answer`.

**Эталон:** В 2022 указана OS 8, в 2024 — OS 8.5.

**Подтверждения:**

- [The new BMW 3 Series Sedan and the new BMW 3 Series Touring - Long version, PDF стр. 23](../data/raw/official/bmw_3_2022_01.pdf#page=23) — `bmw_3_2022_01:p23`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/fa7c2b7f-ed4e-425f-940b-e1e423ee5627/20260723065913063-588.pdf).
- [The new BMW 3 Series Sedan and the new BMW 3 Series Touring - Long Version, PDF стр. 21](../data/raw/official/bmw_3_2024_01.pdf#page=21) — `bmw_3_2024_01:p21`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/336df5b3-5627-40e1-a7d2-38c1747d88e1/20260723090209976-479.pdf).

**Критерии:** В 2022 указана OS 8, в 2024 — OS 8.5.

## COM-017

**Вопрос:** Какие версии OS указаны для обновлённых 4 Series Coupé/Convertible в январе 2024 года и 2 Series Gran Coupé в октябре 2024 года?

**Ожидаемое поведение:** `answer`.

**Эталон:** Для 4-й серии — OS 8.5; для 2 Series Gran Coupé — OS 9.

**Подтверждения:**

- [The new BMW 4 Series Coupé, the new BMW 4 Series Convertible., PDF стр. 1](../data/raw/generated/bmw_4_2024.pdf#page=1) — `bmw_4_2024_html:p1`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-4-series-coupe-the-new-bmw-4-series-convertible/).
- [The new BMW 2 Series Gran Coupé., PDF стр. 3](../data/raw/generated/bmw_2_gran_2024.pdf#page=3) — `bmw_2_gran_2024_html:p3`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-new-bmw-2-series-gran-coupe_20260723095252064/).

**Критерии:** Для 4-й серии — OS 8.5; для 2 Series Gran Coupé — OS 9.

## COM-018

**Вопрос:** Выбери только среди 220i Coupé (пресс-кит 07/2021), M240i xDrive Coupé (07/2021) и M440i xDrive Coupé (06/2020) для Германии: мощность более 350 hp и 0–100 строго быстрее 4,5 с. Кто подходит?

**Ожидаемое поведение:** `answer`.

**Эталон:** Только M240i xDrive Coupé: 374 hp и 4,3 с. 220i имеет 184 hp; M440i имеет 374 hp, но 4,5 с не удовлетворяют строгому условию.

**Подтверждения:**

- [The all-new BMW 2 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_2_coupe_2021_01.pdf#page=2) — `bmw_2_coupe_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/885fd2a3-9d0b-4089-9ebc-36bc789d5d38/20260722141204119-411.pdf).
- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).

**Критерии:** Только M240i xDrive Coupé: 374 hp и 4,3 с. 220i имеет 184 hp; M440i имеет 374 hp, но 4,5 с не удовлетворяют строгому условию.

## COM-019

**Вопрос:** Нужен наибольший объём со сложенными сиденьями только среди 218i Active Tourer U06 (материал 10/2021), 4 Series Gran Coupé (06/2021) и 5 Touring G61 (02/2024). Какой выбрать по этому критерию?

**Ожидаемое поведение:** `answer`.

**Эталон:** 5 Series Touring G61: 1700 л; у Active Tourer 1455 л, у Gran Coupé 1290 л. Выбор относится только к объёму багажника.

**Подтверждения:**

- [The all-new BMW 2 Series Active Tourer., PDF стр. 2](../data/raw/generated/bmw_2_active_2021.pdf#page=2) — `bmw_2_active_2021_html:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/the-all-new-bmw-2-series-active-tourer/).
- [The all-new BMW 4 Series Gran Coupé - Long Version, PDF стр. 5](../data/raw/official/bmw_4_gran_2021_01.pdf#page=5) — `bmw_4_gran_2021_01:p5`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/382838fd-d69d-4c1d-a7f2-04bd1a20dec0/20260722141115930-837.pdf).
- [The new BMW 5 Series Touring - Long Version, PDF стр. 9](../data/raw/official/bmw_5_touring_2024_01.pdf#page=9) — `bmw_5_touring_2024_01:p9`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/e8caff37-9417-4f0d-9425-063caadfc6d0/20260723090057098-327.pdf).

**Критерии:** 5 Series Touring G61: 1700 л; у Active Tourer 1455 л, у Gran Coupé 1290 л. Выбор относится только к объёму багажника.

## COM-020

**Вопрос:** Из 320i Sedan (немецкий пресс-кит 10/2018), 220i Coupé (07/2021) и 430i Coupé (06/2020) выбери самый мощный вариант с четырьмя цилиндрами и объёмом 1998 см³.

**Ожидаемое поведение:** `answer`.

**Эталон:** Все три соответствуют условиям по цилиндрам и объёму. Самый мощный — 430i Coupé: 190 кВт / 258 hp против 135 кВт / 184 hp у двух остальных.

**Подтверждения:**

- [The all-new BMW 3 Series Sedan - Long Version, PDF стр. 2](../data/raw/official/bmw_3_2018_01.pdf#page=2) — `bmw_3_2018_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/6aa6b5e3-ec74-4f19-b831-804cc2ac8f79/20260722124008488-221.pdf).
- [The all-new BMW 2 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_2_coupe_2021_01.pdf#page=2) — `bmw_2_coupe_2021_01:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/885fd2a3-9d0b-4089-9ebc-36bc789d5d38/20260722141204119-411.pdf).
- [The new BMW 4 Series Coupé - Long Version, PDF стр. 2](../data/raw/official/bmw_4_coupe_2020_02.pdf#page=2) — `bmw_4_coupe_2020_02:p2`; [оригинальный источник](https://newsroom.bmwgroup.com/global/download/f3fc93a0-0a2b-40c4-be11-61cde8ff4dbd/20260722141113360-439.pdf).

**Критерии:** Все три соответствуют условиям по цилиндрам и объёму. Самый мощный — 430i Coupé: 190 кВт / 258 hp против 135 кВт / 184 hp у двух остальных.

