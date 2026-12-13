![CI](https://github.com/LeviaphanOfCode/Predictive-Maintenance/actions/workflows/workflow.yml/badge.svg?branch=develop_lab6)

# Над лабораторной работали...

Гуль Эмиль, Галиакберов Динар, ЕТ-312
﻿
# AI-система предиктивного обслуживания оборудования (Predictive Maintenance)

Архитектурный отчет по лабораторной работе № 2 «Проектирование архитектуры программной AI-системы».

---

## 1. Бизнес-цель

Сервис решает проблему **слепых ремонтов**, когда оборудование обслуживается по графику, а не по фактическому состоянию. Система анализирует временные ряды телеметрии SCADA/IoT (вибрация, температура, давление) и определяет класс состояния оборудования: `normal`, `warning`, `failure`.

При высокой вероятности аварии информация о сбое передается в **SCADA/MES** для автоматической остановки или перевода оборудования в безопасный режим. При низкой уверенности модели (`confidence < 0.75`) решение принимается **автоматическим fallback-модулем** по консервативному правилу: выбирается класс с максимальным риском (`failure > warning > normal`).

**Конечный потребитель системы** — SCADA/MES. Оператор является только получателем уведомления о срабатывании fallback.

---

## 2. Метрики эффективности

### Метрики бизнес-процесса
- Сокращение времени аварийного простоя — на 15%.
- Сокращение времени реагирования на рост вероятности аварии — на 50%.
- Увеличение эффективности ремонтов — на 30%.

### Технические метрики (SLA)
- Время ответа сервиса — p95 ≤ 150 мс, p99 ≤ 200 мс.
- Пропускная способность — RPS ≥ 50.
- Доступность — 99.9%.

### Метрики качества модели
- macro-F1 ≥ 0.85
- recall(failure) ≥ 0.95
- ROC-AUC (OVR, macro) ≥ 0.92

---

## 3. Границы системы (Scope)

### Входит в систему
- Валидация данных
- Инференс
- Логирование
- API
- Генерация алертов
- Автоматический fallback при низкой уверенности
- Хранение артефактов модели
- Локальное хранение метаданных

### Не входит в систему
- Бухгалтерские проводки
- Физическое управление станками
- Юридическое утверждение приказов

---

## 4. Требования к системе

| Тип | Формулировка | Критерий приёмки |
|---|---|---|
| FR-01 | Приём данных через REST API | `POST /api/v1/predict` принимает JSON (`TelemetryInput`: `device_id`, `temperature`, `vibration`, `pressure`, `current`) и возвращает прогноз (`PredictionOutput`). |
| FR-02 | Валидация входных данных | При нарушении диапазонов, типов, пропуске полей, передаче `NaN` или лишних полей (`extra="forbid"`) — `422 Unprocessable Entity`. |
| FR-03 | Автоматический fallback | При недоступности весов модели или сбое инференса применяется пороговое правило; в метаданных выставляется `source = "fallback_rule"`, `degraded = true`, `failure_probability = null`. |
| FR-04 | Проверка состояния сервиса | `GET /health` возвращает `200 OK` при живом процессе; `GET /ready` возвращает `200 OK` при загруженной модели и `503 Service Unavailable` при её отсутствии. |
| NFR-01 | Производительность | Инференс одного запроса ≤ 150 мс на CPU (p95); загрузка весов модели происходит однократно при старте приложения (`lifespan`). |
| NFR-02 | Воспроизводимость и аудит | Ответ и JSONL-лог содержат `trace_id` (UUIDv4), `model_version` (`1.4.0`), `timestamp_utc` и `latency_ms`. |
| NFR-03 | Безопасность и квотирование | Доступ по заголовку `Authorization: Bearer <APP_DEMO_TOKEN>` (`401`/`403`). Ограничение скорости 60 запросов/мин со скользящим окном (`429 Too Many Requests` + `Retry-After`). |
| NFR-04 | Качество классификации | macro-F1 ≥ 0.85, recall по классу `critical` ≥ 0.95. |

---

## 5. Контекстная диаграмма (C4 Model — Level 1: System Context)

```mermaid
flowchart LR
    User[SCADA / MES] -->|HTTPS: запрос, по требованию / раз в 60 сек| System[Проектируемая AI-Система]
    System -->|JSON: прогноз + уверенность + fallback_triggered| User

    System -->|Запрос окна телеметрии| Sensors[SCADA / IoT-датчики]
    Sensors -->|Временной ряд: вибрация, температура, давление| System

    System -->|Чтение профиля / истории| CorpDB[(Внешняя корпоративная БД / ERP)]
    System -->|Алерты при критических сбоях| AlertSystem[Сервис уведомлений Telegram/Email]
    System -.->|Экспорт задержек и ошибок| Monitoring[Система мониторинга Prometheus]
```

### Описание информационных потоков

**Поток 1. SCADA/MES → System (запрос на инференс)**

| Параметр | Значение |
|---|---|
| Протокол | HTTPS / REST |
| Частота | По требованию / по расписанию (раз в 60 сек, по границе окна) |
| Формат полезной нагрузки | JSON: `equipment_id`, `from`, `to`, `sensors` |

**Поток 2. System → SCADA/MES (прогноз + fallback)**

| Параметр | Значение |
|---|---|
| Протокол | HTTPS, JSON |
| Частота | Синхронно, в ответ на запрос |
| Формат полезной нагрузки | JSON: `predicted_class`, `confidence`, `top_k`, `fallback_triggered`, `model_version`, `request_id` |

**Поток 3. System → Sensors (запрос окна телеметрии)**

| Параметр | Значение |
|---|---|
| Протокол | OPC UA / MQTT / REST (зависит от SCADA) |
| Частота | На каждый запрос от SCADA/MES или по расписанию (раз в минуту на оборудование) |
| Формат полезной нагрузки | JSON: `equipment_id`, `from`, `to`, `sensors[]` |

**Поток 4. Sensors → System (данные с датчиков)**

| Параметр | Значение |
|---|---|
| Протокол | OPC UA / MQTT / REST |
| Частота | Синхронно в ответ; окно 60 сек, шаг 1 сек (60 точек на сенсор) |
| Формат полезной нагрузки | JSON: массив `{timestamp, sensor_id, vibration, temperature, pressure}` |

**Поток 5. System → CorpDB (обращение к базе данных)**

| Параметр | Значение |
|---|---|
| Протокол | JDBC / ODBC / REST (зависит от ERP) |
| Частота | При первом обращении к оборудованию + кэш с TTL 1 час |
| Формат полезной нагрузки | SQL-запрос / GET-запрос по `equipment_id` |

**Поток 6. System → AlertSystem (алерты)**

| Параметр | Значение |
|---|---|
| Протокол | HTTPS (Telegram Bot API) / SMTP (Email) |
| Частота | Событийно — только при `predicted_class = warning` или `failure` |
| Формат полезной нагрузки | JSON: `equipment_id`, `predicted_class`, `confidence`, `timestamp` |

**Поток 7. System → Monitoring (метрики)**

| Параметр | Значение |
|---|---|
| Протокол | HTTP pull, Prometheus scrape `/metrics` |
| Частота | Каждые 15 секунд |
| Формат полезной нагрузки | text (OpenMetrics) |

---

## 6. Компонентная декомпозиция (C4 Model — Level 2: Container / Component)

```mermaid
flowchart TB
    Client[SCADA / MES] -->|HTTPS| GW[1. API-шлюз<br/>FastAPI + Uvicorn]

    GW --> VAL[2. Валидация<br/>Pydantic]
    VAL --> PRE[3. Предобработка<br/>нормализация + обработка признаков]
    PRE --> INF[4. Модуль инференса<br/>загрузка весов + предсказание]
    INF --> BL[5. Бизнес-логика<br/>порог + fallback + правила]
    BL --> ST[6. Хранилище<br/>SQLite]
    BL --> REG[7. Реестр моделей<br/>local / MinIO / MLflow]
    GW -.-> OBS[8. Наблюдаемость<br/>JSON-логи + Prometheus]
    BL -->|JSON| GW
    GW -->|JSON| Client
```

### Модули системы

| № | Модуль | Технологии | Ответственность |
|---|---|---|---|
| 1 | API Gateway | FastAPI + Uvicorn | точка входа, маршрутизация, auth |
| 2 | Validation | Pydantic | схема JSON, типы, диапазоны |
| 3 | Preprocessing | pandas, sklearn | окна, нормализация, признаки |
| 4 | Inference Engine | PyTorch / sklearn | загрузка весов, softmax, класс |
| 5 | Business Logic | Python | порог 0.75, автоматический fallback, правила, алерты |
| 6 | Storage | SQLite | лог инференса, аудит |
| 7 | Model Registry | local / MinIO / MLflow | веса, скейлеры, `model_config.yaml` |
| 8 | Observability | logging + prometheus_client | JSON-логи, `/metrics` |

### Таблица компонентов

### Таблица компонентов

| Компонент | Назначение модуля | Входные данные | Выходные данные | Используемые библиотеки |
|---|---|---|---|---|
| `app.main` | Инициализация FastAPI, `lifespan` загрузки весов, эндпоинты `/health`, `/ready`, `/api/v1/predict`, fallback | HTTP-запрос | HTTP-ответ (`PredictionOutput`) | fastapi, uvicorn |
| `app.api.security` | Проверка Bearer-токена (`APP_DEMO_TOKEN`) и полномочий (`can_predict`) | Заголовок `Authorization` | Объект `Client` или `401`/`403`/`503` | fastapi.security, secrets |
| `app.api.limiter` | Ограничитель запросов со скользящим окном (`MemoryRateLimiter`, 60 req / 60 sec) | `client_id` | Допуск или `429` + `Retry-After` | collections, threading, time |
| `app.api.schemas` | Строгая валидация контрактов входа (`TelemetryInput`) и выхода (`PredictionOutput`) | Сырой JSON | Типизированные модели Pydantic | pydantic |
| `app.api.logger` | Форматирование структурированных JSON-логов в `sys.stdout` | `LogRecord` + `extra_data` | Валидная строка JSONL | logging, json, sys |
| `app.ml.model_adapter` | Адаптер между Pydantic-схемой, препроцессором и движком модели | `TelemetryInput` | Вероятность класса `critical` (`float`) | numpy |
| `app.ml.preprocessing` | Нормализация признаков (`TargetScaler` по `SCALER_MINS`/`SCALER_MAXS`) | `TelemetryInput` | `np.ndarray` формы `(1, 4)` | numpy |
| `app.ml.inference` | Загрузка весов `models/weights.npz` и прямой проход сети (`Linear` + `ReLU` + `Softmax`) | Вектор `(1, 4)` | Распределение вероятностей по 3 классам | numpy |
| `app.services.prediction` | Применение порогов классификации и консервативного порога `FALLBACK_THRESHOLD = 0.75` | `TelemetryInput` | Объект `Prediction` | Чистый Python |
| `frontend.app` | Пользовательский веб-интерфейс на Streamlit: форма ввода, отображение состояний, история сеанса и экспорт CSV | Ввод пользователя | Карточка прогноза, журнал сеанса (`request_history.csv`) | streamlit, pandas |
| `frontend.api_client` | Изолированный HTTP-клиент с Bearer-авторизацией, таймаутами `timeout=(3, 10)` и обработкой ошибок | Словарь параметров формы | Объект `ApiResponse` или `ApiClientError` | requests, pydantic |
| `frontend.response_validation` | Клиентская проверка контракта ответа, типов, диапазонов и согласованности `source` и `degraded` | Сырой JSON от сервера | Валидированная модель `ApiResponse` | pydantic |


---

## 7. Спецификация контрактов REST API

### 7.1. Главный эндпоинт инференса: POST /api/v1/predict

**Заголовки:**

```http
Content-Type: application/json
Authorization: Bearer <APP_DEMO_TOKEN>
```

**Схема входных данных (`TelemetryInput`):**

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class TelemetryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    device_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    temperature: float = Field(ge=-50, le=200)
    vibration: float = Field(ge=0, le=100)
    pressure: float = Field(ge=0, le=50)
    current: float = Field(ge=0, le=100)
```

**Пример тела запроса:**

```json
{
  "device_id": "DEV_0042",
  "temperature": 82.0,
  "vibration": 4.8,
  "pressure": 6.2,
  "current": 45.0
}
```

**Пример успешного ответа (200 OK, штатный ML-инференс):**

```json
{
  "trace_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "device_id": "DEV_0042",
  "prediction": {
    "failure_probability": 0.142,
    "decision": "critical",
    "threshold_used": 0.75
  },
  "metadata": {
    "model_version": "1.4.0",
    "latency_ms": 0.85,
    "timestamp_utc": "2026-12-13T12:00:00Z",
    "source": "ml_model",
    "degraded": false
  }
}
```

**Пример ответа в резервном режиме (200 OK, при недоступности модели):**

```json
{
  "trace_id": "09b87115-7a90-4e70-97ae-30730b174321",
  "device_id": "DEV_0042",
  "prediction": {
    "failure_probability": null,
    "decision": "warning",
    "threshold_used": 0.70
  },
  "metadata": {
    "model_version": "1.4.0",
    "latency_ms": 0.12,
    "timestamp_utc": "2026-12-13T12:00:05Z",
    "source": "fallback_rule",
    "degraded": true
  }
}
```

**Семантика кодов состояния HTTP:**

- `200 OK` — успешный расчёт (`source: "ml_model"`) либо явный резервный ответ (`source: "fallback_rule"`, `degraded: true`).
- `401 Unauthorized` — заголовок `Authorization` отсутствует или передан неверный Bearer-токен (возвращает `WWW-Authenticate: Bearer`).
- `403 Forbidden` — клиент аутентифицирован, но ему запрещено выполнение прогноза (`can_predict == False`).
- `422 Unprocessable Entity` — ошибка валидации входного JSON (пропущено поле, выход за диапазон, `NaN`, неверный тип или лишнее поле).
- `429 Too Many Requests` — исчерпана квота клиента (60 запросов за 60 секунд); ответ содержит заголовок `Retry-After`.
- `503 Service Unavailable` — не настроена переменная `APP_DEMO_TOKEN` на сервере или модель не загружена (на `/ready`).

### 7.2. Системные эндпоинты

**GET /health** — проверка жизнеспособности процесса (liveness):

```json
{
  "status": "ok",
  "model_version": "1.4.0"
}
```

**GET /ready** — проверка готовности модели к обслуживанию трафика (readiness):

```json
{
  "status": "ready",
  "model_loaded": true
}
```

---

## 8. Архитектурные решения (ADR)

### ADR-01: Выбор режима инференса (Synchronous REST API vs Asynchronous Message Queue)

- **Статус:** Принято (Accepted)
- **Контекст:** система работает с окнами телеметрии по запросу от SCADA/MES. Требуется ответ в пределах SLA (p95 ≤ 150 мс), запросы поступают одиночными окнами, а не пакетами.
- **Рассмотренные альтернативы:**
  1. Синхронный REST API (FastAPI).
  2. Асинхронная очередь (Kafka / RabbitMQ) с callback-нотификацией.
- **Решение:** синхронный REST API.
- **Обоснование:** низкая задержка при одиночных запросах, простота реализации и отладки, отсутствие необходимости в брокере сообщений на первом этапе.
- **Последствия:**
  - (+) минимальная latency, простая наблюдаемость.
  - (–) нет встроенной буферизации при пиковых нагрузках; при росте RPS потребуется перейти к событийной модели.

### ADR-02: Стратегия хранения и версионирования моделей и артефактов

- **Статус:** Принято (Accepted)
- **Контекст:** веса модели, скейлеры и `model_config.yaml` должны быть версионированы и воспроизводимы (NFR-02). Бинарные артефакты нельзя хранить в Git.
- **Рассмотренные альтернативы:**
  1. Хранение бинарных весов прямо в Git-репозитории.
  2. Локальный каталог `models/<version>/`.
  3. Внешний реестр моделей (S3 MinIO / MLflow).
- **Решение:** локальный каталог `models/<version>/` для dev; S3 MinIO / MLflow — для prod. В Git попадают только метаданные (DVC-указатели, конфиги).
- **Обоснование:** исключает раздувание репозитория, обеспечивает версионирование артефактов, совместимо с DVC.
- **Последствия:**
  - (+) чистый Git, воспроизводимость инференса.
  - (–) требуется настроить DVC / MinIO в CI.

### ADR-03: Архитектурный стиль сервиса (Модульный монолит vs Микросервисы)

- **Статус:** Принято (Accepted)
- **Контекст:** один разработчик, нагрузка ≤ 50 RPS, инференс на CPU, отсутствие GPU.
- **Рассмотренные альтернативы:**
  1. Модульный монолит в едином Docker-контейнере.
  2. Микросервисы (API Gateway + отдельный сервис инференса + брокер).
- **Решение:** модульный монолит.
- **Обоснование:** отсутствие сетевых задержек, простота локальной отладки, единый цикл релизов, минимальные эксплуатационные расходы на первом этапе.
- **Последствия:**
  - (+) быстрая разработка, простое тестирование.
  - (–) при росте нагрузки потребуется выделить Inference Engine в отдельный сервис.

---

## 9. Безопасность, наблюдаемость и устойчивость

### 9.1. Информационная безопасность и защита данных

- **Аутентификация внешних вызовов:** статический токен в заголовке `X-API-Key`. При неверном/отсутствующем ключе — `401 Unauthorized`. Ротация ключа — вручную через конфиг, версионируется вместе с деплоем.
- **Защита от DoS/DDoS:**
  - Payload Size Limit ≤ 2 Мб (настраивается в Uvicorn / FastAPI);
  - тайм-аут запроса ≤ 5 сек;
  - rate limiting по IP/API-Key (например, 10 RPS на ключ).
- **Соблюдение 152-ФЗ:**
  - персональные данные (ФИО, телефоны, паспортные данные) в систему **не поступают** — только `equipment_id` и технические параметры;
  - идентификаторы оборудования маскируются перед логированием;
  - передача — только по HTTPS.

### 9.2. Наблюдаемость (Observability) и аудит

**Формат логов:** структурированное JSON-логирование каждого входящего запроса:

```json
{
  "timestamp": "2026-09-28T12:00:00Z",
  "level": "INFO",
  "request_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "equipment_id": "PUMP_UNIT_42",
  "latency_ms": 12.4,
  "status": 200,
  "predicted_class": "warning",
  "confidence": 0.68,
  "fallback_triggered": false,
  "model_version": "1.3.0"
}
```

**Метрики сервиса (Prometheus):**
- `http_requests_total` — счётчик запросов по кодам ответа;
- `http_request_duration_seconds` — гистограмма задержек;
- `model_inference_duration_seconds` — чистое время инференса;
- `fallback_rate` — доля запросов, ушедших в автоматический fallback.

**Контроль дрейфа данных (Data & Concept Drift):**
- сбор логов входящих векторов признаков;
- периодический offline-анализ (Evidently) — тесты Колмогорова-Смирнова, Population Stability Index (PSI);
- при PSI > 0.2 — алерт в Prometheus и сигнал на дообучение.

### 9.3. Устойчивость и деградация

- При недоступности SCADA/IoT — повторный запрос с exponential backoff (до 3 попыток), при неудаче — `503 Service Unavailable` с `request_id` для трассировки.
- При недоступности Model Registry — сервис продолжает работать на последней загруженной в память версии модели.
- При `fallback_triggered = true` решение принимается автоматически по правилу риска `failure > warning > normal`; результат помечается в аудит-логе.

### 9.4. Ограничения учебной реализации

- **Аутентификация:** используется статический токен из переменной окружения `APP_DEMO_TOKEN` (проверка через `secrets.compare_digest`). В текущей реализации отсутствуют срок действия токена (TTL), механизм автоматической ротации ключей и полноценная база учетных записей.
- **Ограничитель запросов (`MemoryRateLimiter`):** счетчик запросов хранится в оперативной памяти одного процесса (`collections.deque` + `threading.Lock`). При перезапуске сервиса история сбрасывается, а при масштабировании на несколько воркеров (`--workers > 1`) каждый процесс ведет независимый подсчет квоты (для кластерного режима требуется внешнее хранилище, например Redis).
- **Синхронный инференс:** вычисления выполняются в синхронном обработчике FastAPI; архитектура рассчитана на одиночные запросы без батчинга.
- **Временное хранение истории (Streamlit Session State):** журнал обращений хранится в оперативной памяти сеанса браузера (`st.session_state["history"]`, не более 100 последних записей) и очищается при перезапуске приложения или закрытии вкладки. История отражает ручные обращения оператора, а не регулярный временной ряд датчиков.
- **Таймауты и повторы на клиенте:** HTTP-клиент использует таймаут `(3, 10)` сек (3 с на установку соединения, 10 с на чтение ответа) и намеренно не выполняет автоматических повторных запросов (`retries`), чтобы не перегружать квоту сервера при сбоях.

---

## 10. Структура репозитория

```text
Predictive-Maintenance/
├── .github/workflows/          # CI/CD пайплайн
├── app/
│   ├── api/                    # Сетевой слой: схемы, безопасность, лимитер, логирование
│   │   ├── limiter.py          # Скользящее окно MemoryRateLimiter
│   │   ├── logger.py           # JSONL-логгер в sys.stdout
│   │   ├── schemas.py          # Pydantic-модели TelemetryInput и PredictionOutput
│   │   └── security.py         # Bearer-аутентификация (APP_DEMO_TOKEN) и полномочия
│   ├── core/                   # Конфигурация и контракты данных
│   │   ├── config.py           # Версия модели, пороги, параметры скейлера
│   │   └── contracts.py        # Pandera-схема валидации сырых данных
│   ├── ml/                     # Вычислительный ML-слой (независим от HTTP)
│   │   ├── inference.py        # Прямой проход модели на NumPy
│   │   ├── model_adapter.py    # Адаптер модели и обработка классов
│   │   ├── pipeline.py         # Пайплайн подготовки данных и MLflow-трекинг
│   │   └── preprocessing.py    # Масштабирование входных признаков
│   ├── services/               # Слой бизнес-логики
│   │   └── prediction.py       # Применение порогов и принятие решения
│   └── main.py                 # Точка входа FastAPI, lifespan, роуты и fallback
├── frontend/                   # Пользовательский интерфейс (Streamlit)
│   ├── app.py                  # Форма ввода, состояния и экспорт истории в CSV
│   ├── api_client.py           # HTTP-клиент с таймаутами и обработкой ошибок
│   ├── response_validation.py  # Pydantic-валидация контракта ответа API
│   └── requirements.txt        # Зависимости пользовательского интерфейса
├── tests_frontend/             # Модульные тесты клиентского слоя
│   └── test_api_client.py      # Тесты ответов 200/401/403/422/429/503, таймаутов и fallback
├── artifacts/                  # Сохраненные артефакты предобработки
├── data/                       # Сырые и обработанные наборы данных
├── docs/                       # Архитектурная документация и ADR
├── models/                     # Веса модели (weights.npz, отслеживаются через DVC)
├── tests/                      # Автоматические тесты
│   ├── test_api.py             # Проверка эндпоинтов, статусов 200/401/422/429
│   ├── test_component.py       # Модульные тесты адаптера, схемы и инференса
│   ├── test_container.py       # Интеграционные smoke-тесты запущенного сервиса
│   ├── test_limiter.py         # Тесты скользящего окна и независимости клиентов
│   └── test_resilience.py      # Проверка деградации и активации fallback_rule
├── Dockerfile                  # Контейнеризация сервиса
├── MODEL_CARD.md               # Карточка модели и метрики качества
├── requirements.txt            # Зафиксированные зависимости проекта
└── README.md                   # Архитектурный отчет и инструкция
```

---

## 11. Инструкция по запуску и тестированию

### 11.1. Подготовка окружения (Linux / macOS)

```bash
python3 -m venv venv
source venv/bin/activate
./venv/bin/pip install -r requirements.txt
```

### 11.2. Запуск локального сервера

Задайте локальный секретный токен через переменную окружения `APP_DEMO_TOKEN` (без сохранения секрета в Git) и запустите Uvicorn в один воркер:

```bash
APP_DEMO_TOKEN="local-dev-secret-token" ./venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Интерактивная документация Swagger UI доступна по адресу: `http://127.0.0` (токен вводится через кнопку **Authorize**).

### 11.3. Запуск автоматических тестов

```bash
# Модульные и API-тесты (без запущенного сервера)
PYTHONPATH=. ./venv/bin/python -m pytest --ignore=tests/test_container.py -v

# Полный прогон вместе с проверкой запущенного локального сервера
PYTHONPATH=. APP_DEMO_TOKEN="local-dev-secret-token" ./venv/bin/python -m pytest -v
```

### 11.4. Запуск пользовательского интерфейса (Streamlit)

1. Создайте изолированное окружение для фронтенда и установите зависимости:
   ```bash
   python3 -m venv .venv-ui
   ./.venv-ui/bin/pip install -r frontend/requirements.txt
   ```
2. В отдельном терминале задайте адрес сервера `API_URL` и токен `API_TOKEN` (должен совпадать с `APP_DEMO_TOKEN` сервера) и запустите интерфейс:
   ```bash
   API_URL="http://127.0.0.1:8000" API_TOKEN="local-dev-secret-token" ./.venv-ui/bin/python -m streamlit run frontend/app.py
   ```
   Интерфейс откроется в браузере по адресу `http://localhost:8501`.

3. Запуск автоматических тестов клиентского слоя (с подменой сетевых вызовов):
   ```bash
   PYTHONPATH=frontend ./.venv-ui/bin/python -m pytest tests_frontend -v
   ```