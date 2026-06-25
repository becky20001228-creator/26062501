import re
from io import BytesIO

import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="컨트롤러 재고 대시보드",
    layout="wide",
    page_icon="📦",
)


st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 2rem;
    }
    .main-title {
        font-size: 1.9rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }
    .sub-title {
        color: #5f6b7a;
        margin-bottom: 1rem;
    }
    .card {
        background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
        border: 1px solid #e5eaf2;
        border-radius: 18px;
        padding: 1rem 1.1rem;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
    }
    .kpi-label {
        color: #64748b;
        font-size: 0.9rem;
        margin-bottom: 0.25rem;
    }
    .kpi-value {
        font-size: 1.7rem;
        font-weight: 800;
        color: #0f172a;
        line-height: 1.1;
    }
    .kpi-note {
        color: #64748b;
        font-size: 0.82rem;
        margin-top: 0.25rem;
    }
    div[data-testid="stDataFrame"] {
        border-radius: 14px;
        overflow: hidden;
        border: 1px solid #e5eaf2;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def normalize_text(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


def clean_numeric(value):
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return value
    text = str(value).replace(",", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    return float(match.group()) if match else None


def find_column(df, candidates):
    lowered = {str(col).strip().lower(): col for col in df.columns}
    for candidate in candidates:
        candidate_lower = candidate.lower()
        for key, original in lowered.items():
            if candidate_lower == key or candidate_lower in key:
                return original
    return None


def detect_schema(df):
    warehouse_col = find_column(df, ["창고명", "창고", "warehouse", "보관처", "location"])
    item_col = find_column(df, ["품목", "자재명", "item", "material", "controller", "제품명"])
    spec_col = find_column(df, ["규격", "spec", "사양", "모델", "type"])
    qty_col = find_column(
        df,
        ["양품 재고 수량", "양품재고수량", "재고 수량", "재고수량", "good qty", "good stock", "qty", "수량"],
    )
    return warehouse_col, item_col, spec_col, qty_col


def load_excel(uploaded_file):
    suffix = uploaded_file.name.lower()
    data = uploaded_file.getvalue()
    if suffix.endswith(".csv"):
        return pd.read_csv(BytesIO(data))
    if suffix.endswith(".xlsx") or suffix.endswith(".xls"):
        try:
            return pd.read_excel(BytesIO(data), sheet_name=0, engine="openpyxl")
        except ImportError as exc:
            raise ImportError(
                "엑셀 파일을 읽기 위해 필요한 `openpyxl` 패키지가 설치되어 있지 않습니다. "
                "requirements.txt를 다시 배포한 뒤 Streamlit Cloud에서 재빌드해 주세요."
            ) from exc
    raise ValueError("지원하지 않는 파일 형식입니다. xlsx, xls, csv만 업로드해 주세요.")


def apply_filters(df):
    st.sidebar.header("필터")

    warehouse_options = ["전체"] + sorted([x for x in df["창고명"].dropna().unique().tolist() if x != ""])
    selected_warehouse = st.sidebar.selectbox("창고 선택", warehouse_options)

    item_search = st.sidebar.text_input("품목 검색", placeholder="예: 컨트롤러")

    qty_series = pd.to_numeric(df["양품 재고 수량"], errors="coerce")
    min_qty = int(qty_series.min()) if qty_series.notna().any() else 0
    max_qty = int(qty_series.max()) if qty_series.notna().any() else 0
    if min_qty > max_qty:
        min_qty, max_qty = 0, 0

    qty_range = st.sidebar.slider(
        "재고 수량 범위",
        min_value=min_qty,
        max_value=max_qty if max_qty >= min_qty else min_qty,
        value=(min_qty, max_qty),
    )

    filtered = df.copy()
    if selected_warehouse != "전체":
        filtered = filtered[filtered["창고명"] == selected_warehouse]

    if item_search.strip():
        pattern = item_search.strip().lower()
        filtered = filtered[
            filtered["품목"].str.lower().str.contains(pattern, na=False)
            | filtered["규격"].str.lower().str.contains(pattern, na=False)
        ]

    qty_filtered = pd.to_numeric(filtered["양품 재고 수량"], errors="coerce").fillna(0)
    filtered = filtered[(qty_filtered >= qty_range[0]) & (qty_filtered <= qty_range[1])]

    return filtered, selected_warehouse


def build_dashboard(df):
    warehouse_col, item_col, spec_col, qty_col = detect_schema(df)

    missing = [
        name
        for name, col in [
            ("창고명", warehouse_col),
            ("품목", item_col),
            ("규격", spec_col),
            ("양품 재고 수량", qty_col),
        ]
        if col is None
    ]

    if missing:
        st.error(
            "엑셀에서 필요한 컬럼을 찾지 못했습니다: "
            + ", ".join(missing)
            + ". 컬럼명을 확인한 뒤 다시 업로드해 주세요."
        )
        st.caption("찾는 컬럼 예시: 창고명/창고, 품목/자재명, 규격/사양/모델, 양품 재고 수량/재고수량/수량")
        st.dataframe(df, use_container_width=True)
        return

    result = df[[warehouse_col, item_col, spec_col, qty_col]].copy()
    result.columns = ["창고명", "품목", "규격", "양품 재고 수량"]
    result["창고명"] = result["창고명"].map(normalize_text)
    result["품목"] = result["품목"].map(normalize_text)
    result["규격"] = result["규격"].map(normalize_text)
    result["양품 재고 수량"] = result["양품 재고 수량"].map(clean_numeric)
    result = result.dropna(subset=["창고명", "품목", "규격"], how="all")

    if result["양품 재고 수량"].notna().any():
        result["양품 재고 수량"] = result["양품 재고 수량"].fillna(0).astype(float).round(0).astype("Int64")
    else:
        result["양품 재고 수량"] = pd.Series([pd.NA] * len(result), dtype="Int64")

    filtered, selected_warehouse = apply_filters(result)

    total_qty = int(filtered["양품 재고 수량"].fillna(0).sum())
    warehouse_count = int(filtered["창고명"].nunique(dropna=True))
    item_count = int(filtered[["품목", "규격"]].drop_duplicates().shape[0])

    filtered_qty = pd.to_numeric(filtered["양품 재고 수량"], errors="coerce").fillna(0)
    warehouse_totals = (
        filtered.assign(_qty=filtered_qty)
        .groupby("창고명", dropna=False)["_qty"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
        .rename(columns={"_qty": "양품 재고 수량"})
    )

    item_totals = (
        filtered.assign(_qty=filtered_qty)
        .groupby(["품목", "규격"], dropna=False)["_qty"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
        .rename(columns={"_qty": "양품 재고 수량"})
    )

    st.markdown('<div class="main-title">I. 컨트롤러 재고현황</div>', unsafe_allow_html=True)
    subtitle = "엑셀 파일을 업로드하면 자사 창고 및 외주사 창고의 컨트롤러 재고를 확인할 수 있습니다."
    if selected_warehouse != "전체":
        subtitle += f" 현재 선택 창고: {selected_warehouse}"
    st.markdown(f'<div class="sub-title">{subtitle}</div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f'<div class="card"><div class="kpi-label">총 재고 수량</div><div class="kpi-value">{total_qty:,}</div><div class="kpi-note">양품 재고 수량 기준</div></div>',
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f'<div class="card"><div class="kpi-label">창고 수</div><div class="kpi-value">{warehouse_count:,}</div><div class="kpi-note">필터 적용 후 창고 수</div></div>',
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f'<div class="card"><div class="kpi-label">품목/규격 수</div><div class="kpi-value">{item_count:,}</div><div class="kpi-note">중복 제거 후 집계</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")

    tabs = st.tabs(["전체", "창고별 탭", "집계"])

    with tabs[0]:
        st.subheader("재고 상세 표")
        display_df = filtered.copy()
        display_df["양품 재고 수량"] = display_df["양품 재고 수량"].astype("string").replace("<NA>", "-")
        st.dataframe(display_df, use_container_width=True, hide_index=True)

    with tabs[1]:
        st.subheader("창고별 탭")
        if filtered.empty:
            st.info("선택한 조건에 해당하는 데이터가 없습니다.")
        else:
            warehouse_list = sorted([x for x in filtered["창고명"].dropna().unique().tolist() if x != ""])
            if not warehouse_list:
                st.info("창고명이 비어 있습니다.")
            else:
                inner_tabs = st.tabs(warehouse_list)
                for tab, warehouse_name in zip(inner_tabs, warehouse_list):
                    with tab:
                        warehouse_df = filtered[filtered["창고명"] == warehouse_name].copy()
                        warehouse_df["양품 재고 수량"] = warehouse_df["양품 재고 수량"].astype("string").replace("<NA>", "-")
                        st.caption(f"창고: {warehouse_name} / 건수: {len(warehouse_df):,}")
                        st.dataframe(warehouse_df, use_container_width=True, hide_index=True)

    with tabs[2]:
        left, right = st.columns(2)
        with left:
            st.subheader("창고별 합계")
            st.dataframe(warehouse_totals, use_container_width=True, hide_index=True)
        with right:
            st.subheader("품목별 합계")
            st.dataframe(item_totals, use_container_width=True, hide_index=True)

    st.download_button(
        "표 다운로드 (CSV)",
        data=filtered.to_csv(index=False).encode("utf-8-sig"),
        file_name="controller_inventory_dashboard_filtered.csv",
        mime="text/csv",
    )


st.sidebar.header("업로드")
uploaded = st.sidebar.file_uploader("재고 엑셀 파일 업로드", type=["xlsx", "xls", "csv"])

st.sidebar.markdown(
    """
    **필수 컬럼 안내**
    - 창고명
    - 품목
    - 규격
    - 양품 재고 수량

    컬럼명이 조금 달라도 비슷한 이름을 자동 인식합니다.
    """,
)

if uploaded is None:
    st.info("엑셀 파일을 업로드하면 컨트롤러 재고 대시보드가 표시됩니다.")
else:
    try:
        frame = load_excel(uploaded)
        build_dashboard(frame)
    except Exception as exc:
        st.exception(exc)
