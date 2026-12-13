import os
import re
from datetime import UTC, datetime
from time import perf_counter

import pandas as pd
import streamlit as st
from api_client import ApiClientError, request_prediction

st.set_page_config(page_title="Оценка состояния оборудования")
st.title("Оценка состояния оборудования")
st.caption("Учебная система. Не используется для автоматического управления.")

api_url = os.getenv("API_URL", "http://127.0.0.1:8000")
token = os.getenv("API_TOKEN", "")
st.session_state.setdefault("history", [])

with st.form("telemetry"):
    device_id = st.text_input(
        "Идентификатор оборудования",
        value="DEV_0042",
        help="От 1 до 64 символов: латиница, цифры, _ или -",
    )
    temperature = st.number_input("Температура, °C", min_value=-50.0, max_value=200.0, value=82.0)
    vibration = st.number_input("Вибрация, мм/с", min_value=0.0, max_value=100.0, value=4.8)
    pressure = st.number_input("Давление, бар", min_value=0.0, max_value=50.0, value=6.2)
    current = st.number_input("Ток, А", min_value=0.0, max_value=100.0, value=45.0)
    submitted = st.form_submit_button("Получить оценку")

if submitted:
    device_id = device_id.strip()
    if not device_id or not re.match(r"^[A-Za-z0-9_-]{1,64}$", device_id):
        st.error("Идентификатор должен содержать от 1 до 64 символов (A-Z, a-z, 0-9, _, -)")
    else:
        payload = {
            "device_id": device_id,
            "temperature": temperature,
            "vibration": vibration,
            "pressure": pressure,
            "current": current,
        }
        row = {"requested_at": datetime.now(UTC).isoformat(), **payload}
        started = perf_counter()
        try:
            with st.spinner("Выполняется расчет..."):
                result = request_prediction(api_url, token, payload)
        except ApiClientError as exc:
            st.error(exc.message)
            st.warning("Результат по этому обращению не сформирован.")
            if exc.retry_after:
                st.info(f"Рекомендация Retry-After: {exc.retry_after} сек.")
            row.update(status="error", error_code=exc.code)
        else:
            p, m = result.prediction, result.metadata
            if m.degraded:
                st.warning("Резервный режим (fallback_rule). Нужна дополнительная проверка.")
            elif p.decision == "critical":
                st.error("Модель указывает на критический риск (critical).")
            elif p.decision == "warning":
                st.warning("Модель указывает на повышенный риск (warning).")
            else:
                st.info("Оценка в пределах нормы (safe). Это не гарантия безопасности.")

            if p.failure_probability is not None:
                st.metric("Оценка вероятности отказа", f"{p.failure_probability:.3f}")
            else:
                st.write("Численная оценка не предоставлена (резервный режим).")

            st.write("Решение:", p.decision)
            st.write("Источник:", m.source, "| Версия модели:", m.model_version)
            st.write("ID обращения (trace_id):", str(result.trace_id))
            st.write("Время ответа сервера:", m.timestamp_utc.isoformat())
            st.write("Длительность на сервере, мс:", m.latency_ms)

            row.update(
                status="degraded" if m.degraded else "success",
                score=p.failure_probability,
                decision=p.decision,
                source=m.source,
                model_version=m.model_version,
                trace_id=str(result.trace_id),
                server_ms=m.latency_ms,
            )
        finally:
            row["client_ms"] = round((perf_counter() - started) * 1000, 2)
            st.session_state["history"].append(row)
            st.session_state["history"] = st.session_state["history"][-100:]

st.subheader("История текущего сеанса")
if st.button("Очистить историю"):
    st.session_state["history"] = []

frame = pd.DataFrame(st.session_state["history"])
st.dataframe(frame)

if not frame.empty:
    st.download_button(
        "Скачать CSV",
        data=frame.to_csv(index=False).encode("utf-8-sig"),
        file_name="request_history.csv",
        mime="text/csv",
    )
