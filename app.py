"""Local Streamlit interface for laptop price estimation."""
import logging
import streamlit as st

from currency import AS_OF, RUB_PER_100_INR, SOURCE, inr_to_rub
from examples import CUSTOM, PRESETS
from features import DERIVED, LABELS, normal
from model_io import load_model
from predictor import LaptopPredictor, format_price

st.set_page_config(page_title="Оценка цены ноутбука", page_icon="💻")
st.title("Оценка цены ноутбука")
st.caption("Учебное приложение · Random Forest · не поиск текущих цен в магазинах")

@st.cache_resource
def get_predictor():
    return LaptopPredictor(load_model())

def option_list(values):
    # Avoid presenting visually identical choices caused by extra whitespace.
    return [None, *sorted({normal(v): v for v in values}.values(), key=normal)]

try:
    predictor = get_predictor()
except Exception:
    logging.getLogger(__name__).exception("Could not load bundled model")
    st.error("Модель не загрузилась. Проверьте, что файл laptop_price_model.pkl рядом с app.py и установлены зависимости из requirements.txt.")
    st.stop()

preset = st.selectbox("Режим ввода", [*PRESETS, CUSTOM])
example, source = PRESETS.get(preset, ({}, None))
if source:
    st.caption(f"[Источник характеристик примера]({source})")
st.caption("Комбинации параметров для своей конфигурации задаются вручную; приложение не проверяет совместимость комплектующих.")
st.caption("Для расчёта обязательны процессор, ОЗУ и накопитель. Остальные поля можно оставить пустыми.")
with st.form(f"configuration_{preset}"):
    values = {}
    col_a, col_b = st.columns(2)
    for i, (name, label) in enumerate(LABELS.items()):
        options = option_list(predictor.options[name])
        demo_index = next((j for j, opt in enumerate(options) if opt and
                           normal(opt) == normal(example.get(name, ""))), 0)
        with col_a if i % 2 == 0 else col_b:
            values[name] = st.selectbox(
                label + (" *" if name in {"Generation", "Ram", "SSD"} else ""),
                options, index=demo_index,
                format_func=lambda v: "Не указано" if v is None else v.strip(),
                key=f"{preset}:{name}",
            )
    rating = st.number_input("Оценка характеристик, баллы", min_value=1, max_value=100,
                             value=None, step=1, placeholder="Необязательно",
                             help=f"Не оценка покупателя по пятибалльной шкале. Если поле пустое, модель подставляет медиану ({predictor.rating_median:g}).")
    submitted = st.form_submit_button("Рассчитать стоимость", type="primary")
if submitted:
    try:
        price, features, _ = predictor.predict({**values, "Rating": rating})
    except ValueError as exc:
        st.warning(str(exc))
    else:
        st.metric("Оценка стоимости", f"≈ {format_price(inr_to_rub(RUB_PER_100_INR, price))} ₽")
        st.caption(f"Пересчёт по [курсу Банка России на {AS_OF}]({SOURCE}). "
                   "Оценка по исходной выборке, не цена российского магазина.")
        if not values["Model"]:
            st.caption("Модель оценивает конфигурацию без точного названия ноутбука.")
        with st.expander("Какие числа извлечены из характеристик"):
            labels = dict(zip(DERIVED, ["ОЗУ, ГБ", "Накопитель, ГБ", "Видеопамять, ГБ", "Ядра", "Потоки"]))
            vals = features.iloc[0]
            st.table([{"Признак": label,
                       "Значение": f"{vals[k]:g}" if vals[k] == vals[k] else "Не извлечено"}
                      for k, label in labels.items()])
