# Data Dictionary — Analytics Cup 2.0

**Project:** Collective counter-pressing patterns in football
**Author:** [ваше имя]
**Last updated:** [дата]

## Обзор

Проект использует три датасета SkillCorner по австралийской A-League 2024/25:

| Датасет | Объём | Роль в проекте |
|---|---|---|
| XY Tracking Data | 20 матчей | Ядро: коллективные траектории, LSI, компактность |
| Game Intelligence Dynamic Events | 10 матчей | Ядро: детекция эпизодов, тип давления, outcome, контекст |
| Season Physical Data | 175 матчей | Поддержка: проверка репрезентативности на длинной дистанции |

**Единица анализа:** эпизод потери мяча (turnover episode) — окно 2–3 секунды после смены владения, внутри которого могут быть несколько On-Ball Engagement (OBE).

**Ключевые ID для слияния:** `match_id`, `player_id`, `team_id`, `frame`.

## Условные обозначения

- **Источник:** TRK = XY Tracking, EVT = Dynamic Events, PHY = Season Physical
- **Тип:** int / float / str / bool / timestamp
- **Обяз. для анализа:** да / нет

---

## 1. Идентификаторы и временные метки

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `match_id` | TRK, EVT, PHY | int | да | Уникальный ID матча. Ключ для слияния датасетов |
| `frame` | TRK | int | да | Номер кадра в SkillCorner tracking. Частота 10 fps (10 кадров = 1 сек) |
| `timestamp` | TRK | float | да | Время от начала периода в секундах |
| `period` | TRK, EVT | int | да | 1 = первый тайм, 2 = второй тайм |
| `event_id` | EVT | str | да | ID события, формат `{match_id}_{index}` (например, `9_70`) |
| `frame_start` | EVT | int | да | Первый кадр события в tracking |
| `frame_end` | EVT | int | да | Последний кадр события |
| `frame_physical_start` | EVT | int | нет | Для OBE: кадр, когда защитник начал бежать >15 км/ч. Критично для recovery_press |
| `duration` | EVT | float | нет | Длительность события в секундах |
| `minute_start`, `second_start` | EVT | int | нет | Игровое время на момент события |

---

## 2. Игроки и команды

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `player_id` | TRK, EVT | int | да | ID игрока. В TRK — тот, чья позиция зафиксирована; в EVT — тот, кто выполняет действие |
| `team_id` | TRK, EVT | int | да | ID команды |
| `player_in_possession_id` | EVT | int | да | ID игрока, владеющего мячом в момент OBE (кого прессингуют) |
| `player_targeted_id` | EVT | int | нет | ID игрока, на которого направлено действие (для OBE = player_in_possession_id) |
| `player_position_id` | EVT | int | нет | Позиция: 1=GK, 2=LB, 3=LWB, 4=LCB, 5=CB, 6=RCB, 7=RWB, 8=RB, 9=LDM, 10=DM, 11=RDM, 12=LM, 13=CM, 14=RM, 15=AM, 16=LW, 17=RW, 18=LF, 19=CF, 20=RF |
| `player_position` | EVT | str | нет | Строковый код позиции (GK, LB, CB, ...) |
| `is_detected` | TRK | bool | да | TRUE если игрок реально виден камерой, FALSE если позиция предсказана экстраполяцией |
| `attacking_side` | EVT | str | нет | `left_to_right` или `right_to_left` — направление атаки команды игрока |

---

## 3. Пространственные координаты (tracking)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `x` | TRK | float | да | X-координата в метрах. Центр поля = (0,0). Направление атаки слева направо |
| `y` | TRK | float | да | Y-координата в метрах |
| `possession` | TRK | int | да | `team_id` команды, владеющей мячом в данном кадре. Меняется → turnover |
| `ball_x`, `ball_y` | TRK | float | да | Координаты мяча (из отдельного поля кадра, если присутствует) |

---

## 4. Позиционные атрибуты событий

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `x_start`, `y_start` | EVT | float | нет | Координаты игрока в начале события |
| `x_end`, `y_end` | EVT | float | нет | Координаты игрока в конце события |
| `channel_start`, `channel_end` | EVT | str | да | `wide_left` / `half_space_left` / `center` / `half_space_right` / `wide_right` |
| `third_start`, `third_end` | EVT | str | да | `defensive_third` / `middle_third` / `attacking_third` |
| `trajectory_angle` | EVT | float | нет | Угол движения игрока относительно направления на ворота соперника (в градусах) |
| `trajectory_direction` | EVT | str | нет | `forward` / `backward` / `sideway left` / `sideway right` |

---

## 5. Классификация события (ядро детекции)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `event_type_id` | EVT | int | да | 1 = off_ball_run, 7 = passing_option, 8 = player_possession, **9 = on_ball_engagement** |
| `event_type` | EVT | str | да | `off_ball_run` / `passing_option` / `player_possession` / `defensive_engagement` |
| `event_subtype_id` | EVT | int | да | 11 = pressing, 12 = pressure, **13 = counter_press**, **14 = recovery_press**, 15 = other |
| `event_subtype` | EVT | str | да | `pressing` / `pressure` / `counter_press` / `recovery_press` / `other` |

**Определения (из SkillCorner spec):**
- **`counter_press`** — давление в течение 3 секунд после потери мяча в открытой игре. Любой тип engagement.
- **`recovery_press`** — защитник бежит назад, чтобы оказать давление на игрока с мячом.
- **`pressing`** — давление внутри pressing chain (коллективное действие, цепочка из 2+ владений в пределах 4 сек).
- **`pressure`** — одиночное давление вне цепочки.
- **`other`** — защитник не оказывает активное давление (jockeying, contested duel, attacker dribbles towards defender).

---

## 6. Индивидуальное качество давления

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `speed_avg` | EVT | float | да | Средняя скорость игрока (км/ч) между `frame_physical_start` и `frame_end`. None если <5 кадров детекции |
| `speed_avg_band` | EVT | str | нет | `jogging` (<15) / `running` (15–20) / `hsr` (20–25) / `sprinting` (>25) |
| `distance_covered` | EVT | float | да | Метры, пройденные игроком за событие (по фактической траектории) |
| `interplayer_distance_start` | EVT | float | да | Дистанция до атакующего в начале события (м) |
| `interplayer_distance_end` | EVT | float | да | Дистанция в конце события (м) |
| `interplayer_distance_min` | EVT | float | да | **Минимальная дистанция за событие** — ключевой индикатор агрессивности давления |
| `interplayer_distance_start_physical` | EVT | float | нет | Дистанция в момент старта физического усилия (`frame_physical_start`) |
| `close_at_player_possession_start` | EVT | bool | нет | TRUE если защитник <1.5 м и goalside в момент получения мяча |
| `goal_side_start`, `goal_side_end` | EVT | bool | нет | TRUE если защитник ближе к своим воротам, чем атакующий |
| `angle_of_engagement` | EVT | float | нет | Угол между векторами скоростей защитника и атакующего. Отличает «встречное» давление от «догоняющего» |

---

## 7. Коллективные метрики обороны (ключ к LSI)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `last_defensive_line_x_start`, `_end` | EVT | float | да | X-координата последнего защитника |
| `last_defensive_line_height_start`, `_end` | EVT | float | да | Расстояние от последнего защитника до своих ворот (м) |
| **`last_defensive_line_height_gain`** | EVT | float | да | **Изменение высоты линии за событие.** Положительное = линия опускается к воротам (откат). Отрицательное = линия поднимается (агрессия) |
| `delta_to_last_defensive_line_start`, `_end` | EVT | float | нет | Расстояние игрока до последней линии по X |
| `delta_to_last_defensive_line_gain` | EVT | float | нет | Изменение этого расстояния за событие |
| `n_teammates_ahead_start`, `_end` | EVT | int | да | **Число партнёров впереди игрока** — прямой ответ на вопрос «кто впереди мяча» |
| `inside_defensive_shape_start`, `_end` | EVT | bool | нет | Был ли игрок внутри выпуклой оболочки своей команды |
| `separation_start`, `separation_end`, `separation_gain` | EVT | float | да | Дистанция до ближайшего соперника и её изменение |
| `organised_defense` | EVT | bool | нет | TRUE если SkillCorner считает оборону организованной (не контратака, не хаос) |
| `defensive_structure` | EVT | str | нет | Динамическая структура: 442, 433, 4231 и т.д. |
| `n_defensive_lines` | EVT | int | нет | Число линий в структуре (2 или 3) |

**Производная метрика проекта (вычисляется в `src/tracking_processor.py`):**

> **LSI (Line Synchronization Index)** = `avg_speed_of_players_ahead_of_ball` − `avg_speed_of_players_behind_ball`
>
> - Положительный LSI → передняя линия активно идёт в прессинг.
> - Отрицательный LSI → задняя линия откатывается, передняя не поддерживает.
> - Около нуля → линии движутся несогласованно.

**LSI-alt (из event-данных):** `-separation_gain - last_defensive_line_height_gain` — прокси LSI, если tracking недоступен.

---

## 8. Outcome — эффективность давления (target)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `beaten_by_possession` | EVT | bool | да | Защитник обыгран на дриблинге → **провал** |
| `beaten_by_movement` | EVT | bool | да | Защитник не успел за движением атакующего → **провал** |
| `stop_possession_danger` | EVT | bool | да | Защитник прервал опасную ситуацию (высокий EPV соперника → возврат мяча) → **успех** |
| `reduce_possession_danger` | EVT | bool | да | Защитник снизил опасность (EPV упал, защитник goalside и близко) → **частичный успех** |
| `force_backward` | EVT | bool | да | Защитник вынудил атакующего отдать назад (+30 п.п. к вероятности регресса) → **частичный успех** |
| `possession_danger` | EVT | bool | нет | TRUE если EPV команды в владении >3% хотя бы в одном кадре события |
| `affected_line_breaking_passing_option_id` | EVT | str | нет | ID линейно-ломающей опции, которую защитник «сломал» давлением |
| `affected_line_break` | EVT | str | нет | `first_line` / `second_last_line` / `last_line` — какая линия затронута |
| `affected_line_breaking_passing_option_attempted` | EVT | bool | нет | Попытался ли атакующий всё равно отдать эту передачу |

**Правило агрегации в проекте:**

```
episode_success = (stop_danger_rate > 0) OR (force_backward_rate > 0) OR (reduce_danger_rate > 0)
episode_failure = (beaten_rate > 0)
episode_neutral = ~success & ~failure
```


---

## 9. Контекст фазы и игры

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `team_in_possession_phase_type` | EVT | str | да | `build_up` / `create` / `finish` / `quick_break` / `transition` / `chaotic` / `direct` / `set_play` |
| `team_out_of_possession_phase_type` | EVT | str | да | `high_block` / `medium_block` / `low_block` / `defending_transition` / `defending_quick_break` / `defending_set_play` / `chaotic` / `defending_direct` / `disruption` |
| `phase_index` | EVT | int | нет | Хронологический индекс фазы в матче |
| `n_player_possessions_in_phase` | EVT | int | нет | Число владений в текущей фазе |
| `first_player_possession_in_team_possession` | EVT | bool | нет | Начало ли это командного владения |
| `team_possession_loss_in_phase` | EVT | bool | нет | Завершилось ли командное владение в этой фазе |
| `game_state` | EVT | str | да | `Winning` / `Losing` / `Drawing` |
| `team_score`, `opponent_team_score` | EVT | int | нет | Счёт на момент события |

---

## 10. Связь событий (для группировки)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `associated_player_possession_event_id` | EVT | str | да | **Ключ для группировки OBE в эпизод.** Все OBE с одним ID = одно владение = один эпизод давления |
| `associated_player_possession_frame_start`, `_end` | EVT | int | нет | Границы связанного владения |
| `associated_player_possession_end_type` | EVT | str | да | `pass` / `shot` / `clearance` / `foul_suffered` / `possession_loss` / `unknown` |
| `start_type` | EVT | str | да | Как игрок получил мяч: `pass_reception` / `pass_interception` / `recovery` / ... |
| `end_type` | EVT | str | да | Как завершилось владение: `pass` / `shot` / `clearance` / `possession_loss` / ... |

---

## 11. Прогностические метрики (контекст угрозы)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `xloss_player_possession_start`, `_end`, `_max` | EVT | float | нет | Вероятность потери мяча в текущем владении |
| `xshot_player_possession_start`, `_end`, `_max` | EVT | float | нет | Вероятность удара в текущем владении |
| `lead_to_shot` | EVT | bool | нет | Был ли удар в течение 10 сек после события |
| `lead_to_goal` | EVT | bool | нет | Был ли гол в течение 10 сек после события |

---

## 12. Data Matching (контроль качества)

| Поле | Источник | Тип | Обяз. | Описание |
|---|---|---|---|---|
| `is_player_possession_start_matched` | EVT | bool | да | Удалось ли сопоставить начало владения с tracking |
| `is_player_possession_end_matched` | EVT | bool | да | Удалось ли сопоставить конец владения с tracking |
| `is_previous_pass_matched` | EVT | bool | нет | Для владений, начавшихся с приёма паса — удалось ли сопоставить |
| `is_pass_reception_matched` | EVT | bool | нет | Для владений, закончившихся пасом — удалось ли сопоставить приём |

**Правило фильтрации:** отбрасывать эпизоды, где `is_player_possession_start_matched == False` ИЛИ `is_player_possession_end_matched == False`, так как их качество ниже.

---

## 13. Season Physical Data (для проверки репрезентативности)

| Поле | Тип | Описание |
|---|---|---|
| `match_id` | int | ID матча |
| `player_id`, `team_id` | int | Идентификаторы |
| `total_distance` | float | Общая дистанция за матч (м) |
| `distance_hsr` | float | Дистанция в HSR (20–25 км/ч) |
| `distance_sprinting` | float | Дистанция в спринте (>25 км/ч) |
| `n_sprints` | int | Число спринтов |
| `n_high_intensity_accelerations` | int | Число ускорений высокой интенсивности |

Используется для проверки: команды с высоким `share_counter_press` в 10 играх имеют ли устойчиво высокий `distance_hsr` на 175 играх?

---

## 14. Список полей, используемых в модели

**Итоговые признаки для кластеризации (18 шт.):**

| # | Признак | Источник | Тип |
|---|---|---|---|
| 1 | `lsi` | TRK (производное) | float |
| 2 | `delta_compactness` | TRK (производное) | float |
| 3 | `last_defensive_line_height_gain` | EVT | float |
| 4 | `n_teammates_ahead_end` | EVT | int |
| 5 | `separation_gain_avg` | EVT | float |
| 6 | `share_counter_press` | EVT | float |
| 7 | `share_recovery_press` | EVT | float |
| 8 | `n_pressers` | EVT | int |
| 9 | `speed_avg_mean` | EVT | float |
| 10 | `interplayer_distance_min` | EVT | float |
| 11 | `angle_of_engagement_mean` | EVT | float |
| 12 | `goal_side_share` | EVT | float |
| 13 | `beaten_rate` | EVT | float |
| 14 | `stop_danger_rate` | EVT | float |
| 15 | `force_backward_rate` | EVT | float |
| 16 | `phase_out_encoded` | EVT | categorical → int |
| 17 | `third_encoded` | EVT | categorical → int |
| 18 | `game_state_encoded` | EVT | categorical → int |

---

## 15. Ограничения и известные проблемы

1. **Разные размеры датасетов.** Tracking — 20 игр, Events — 10 игр. Основной анализ — на пересечении.
2. **Возможные NaN.** `speed_avg` может быть пустым, если игрок <5 кадров детекции. Решение: заполнять медианой по типу события или отбрасывать.
3. **Разные системы координат.** Events используют направление атаки слева направо; tracking — аналогично. Проверить перед слиянием.
4. **Один OBE = один защитник.** Коллективный эпизод = группа OBE с одним `associated_player_possession_event_id`.
5. **Качество данных.** SkillCorner предоставляет события только для матчей с quality index >4. Отфильтровать по `is_player_possession_start_matched` и `_end_matched`.

---

**Конец документа.**