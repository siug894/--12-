import os
import glob
import time
import socket
import logging
import webbrowser
import subprocess
import sys
import numpy as np
import pandas as pd
import streamlit as st

for logger_name in [
    "streamlit",
    "streamlit.runtime.caching.cache_data_api",
    "streamlit.runtime.scriptrunner_utils.script_run_context",
    "streamlit.runtime.state.session_state_proxy"
]:
    logging.getLogger(logger_name).setLevel(logging.ERROR)

LABEL_EATEN = "먹은 음식"
LABEL_PLANNED = "먹을 음식"

ACTIVITY_GENERAL = {
    "1. 비활동적": {
        "남성": 1.0,
        "여성": 1.0,
        "desc": "일상생활에 필요한 최소한의 움직임만 있는 수준입니다. 주로 앉아서 일하는 사무직·학생이며 별도의 운동을 전혀 하지 않는 경우, 하루 걸음 수가 매우 적고 출퇴근 외 신체 활동이 거의 없음"
    },
    "2. 저활동적": {
        "남성": 1.11,
        "여성": 1.12,
        "desc": "가벼운 일상 활동과 주 1∼2회 가벼운 운동을 하는 수준입니다. 사무직이나 학생이지만 일상적인 걷기(출퇴근, 통학 등)를 꾸준히 하는 경우, 주 1∼2회 가벼운 산책, 스트레칭, 조깅 등을 병행함"
    },
    "3. 활동적": {
        "남성": 1.25,
        "여성": 1.27,
        "desc": "규칙적인 중강도 운동을 하거나 활동량이 많은 직업을 가진 수준입니다. 주 3∼5회 이상 헬스(웨이트 트레이닝), 러닝, 수영 등 땀이 나는 운동을 규칙적으로 수행, 서서 일하거나 이동이 많은 직업(서비스직, 배달, 현장직 등)"
    },
    "4. 매우 활동적": {
        "남성": 1.45,
        "여성": 1.48,
        "desc": "매일 고강도 운동을 하거나 육체노동 강도가 매우 높은 수준입니다. 주 6∼7회 고강도 웨이트 트레이닝, 마라톤, 크로스핏 등 격렬한 훈련을 소화하는 운동선수·트레이너 수준, 건설 현장 등 하루 종일 강도 높은 육체노동을 하는 경우"
    }
}

MODE_SPECS = {
    "일반인": {
        "cal_mult": 1.0,
        "carb_ratio": 0.60,
        "prot_ratio": 0.15,
        "fat_ratio": 0.25,
        "sodium_max": 2000.0,
        "sugar_ratio": 0.10,
        "sat_fat_ratio": 0.07,
        "trans_fat_ratio": 0.01,
        "chol_max": 300.0,
        "micro_mult": {
            "식이섬유": 1.0, "칼슘": 1.0, "철분": 1.0, "칼륨": 1.0, "인": 1.0,
            "비타민A": 1.0, "티아민": 1.0, "리보플라빈": 1.0, "니아신": 1.0, "비타민C": 1.0, "비타민D": 1.0
        }
    },
    "다이어트": {
        "cal_mult": 0.8,
        "carb_ratio": 0.45,
        "prot_ratio": 0.30,
        "fat_ratio": 0.25,
        "sodium_max": 1800.0,
        "sugar_ratio": 0.05,
        "sat_fat_ratio": 0.06,
        "trans_fat_ratio": 0.005,
        "chol_max": 250.0,
        "micro_mult": {
            "식이섬유": 1.2, "칼슘": 1.1, "철분": 1.0, "칼륨": 1.1, "인": 1.0,
            "비타민A": 1.0, "티아민": 1.0, "리보플라빈": 1.1, "니아신": 1.1, "비타민C": 1.2, "비타민D": 1.5
        }
    },
    "린매스업": {
        "cal_mult": 1.1,
        "carb_ratio": 0.50,
        "prot_ratio": 0.25,
        "fat_ratio": 0.25,
        "sodium_max": 2000.0,
        "sugar_ratio": 0.07,
        "sat_fat_ratio": 0.07,
        "trans_fat_ratio": 0.01,
        "chol_max": 300.0,
        "micro_mult": {
            "식이섬유": 1.0, "칼슘": 1.1, "철분": 1.1, "칼륨": 1.1, "인": 1.0,
            "비타민A": 1.0, "티아민": 1.15, "리보플라빈": 1.15, "니아신": 1.15, "비타민C": 1.3, "비타민D": 1.5
        }
    },
    "벌크업": {
        "cal_mult": 1.2,
        "carb_ratio": 0.55,
        "prot_ratio": 0.20,
        "fat_ratio": 0.25,
        "sodium_max": 2300.0,
        "sugar_ratio": 0.10,
        "sat_fat_ratio": 0.08,
        "trans_fat_ratio": 0.01,
        "chol_max": 350.0,
        "micro_mult": {
            "식이섬유": 1.0, "칼슘": 1.1, "철분": 1.1, "칼륨": 1.1, "인": 1.0,
            "비타민A": 1.0, "티아민": 1.2, "리보플라빈": 1.2, "니아신": 1.2, "비타민C": 1.5, "비타민D": 1.5
        }
    }
}

NUTRIENT_META = [
    ("열량", "핵심(채움)", "kcal"),
    ("탄수화물", "핵심(채움)", "g"),
    ("단백질", "핵심(채움)", "g"),
    ("지방", "핵심(채움)", "g"),
    ("나트륨", "과잉주의(상한)", "mg"),
    ("당류", "과잉주의(상한)", "g"),
    ("포화지방산", "과잉주의(상한)", "g"),
    ("트랜스지방산", "과잉주의(상한)", "g"),
    ("콜레스테롤", "과잉주의(상한)", "mg"),
    ("식이섬유", "미량(식이섬유)", "g"),
    ("칼슘", "미량(무기질)", "mg"),
    ("철분", "미량(무기질)", "mg"),
    ("칼륨", "미량(무기질)", "mg"),
    ("인", "미량(무기질)", "mg"),
    ("비타민A", "미량(비타민)", "μg RAE"),
    ("티아민", "미량(비타민B1)", "mg"),
    ("리보플라빈", "미량(비타민B2)", "mg"),
    ("니아신", "미량(비타민B3)", "mg"),
    ("비타민C", "미량(비타민)", "mg"),
    ("비타민D", "미량(비타민)", "μg")
]

NUTRIENT_COLS = [item[0] for item in NUTRIENT_META]
EMPTY_COLUMNS = ["표시명", "식품명", "분류", "기본중량"] + NUTRIENT_COLS

CSV_COL_MAP = {
    "에너지(kcal)": "열량",
    "탄수화물(g)": "탄수화물",
    "단백질(g)": "단백질",
    "지방(g)": "지방",
    "나트륨(mg)": "나트륨",
    "당류(g)": "당류",
    "포화지방산(g)": "포화지방산",
    "트랜스지방산(g)": "트랜스지방산",
    "콜레스테롤(mg)": "콜레스테롤",
    "식이섬유(g)": "식이섬유",
    "칼슘(mg)": "칼슘",
    "철(mg)": "철분",
    "칼륨(mg)": "칼륨",
    "인(mg)": "인",
    "비타민 A(μg RAE)": "비타민A",
    "티아민(mg)": "티아민",
    "리보플라빈(mg)": "리보플라빈",
    "니아신(mg)": "니아신",
    "비타민 C(mg)": "비타민C",
    "비타민 D(μg)": "비타민D"
}

FOOD_GUIDE = {
    "열량": "현미밥, 고구마, 닭가슴살, 견과류",
    "탄수화물": "현미밥, 고구마, 오트밀, 식빵",
    "단백질": "닭가슴살, 계란, 두부, 연어, 소고기",
    "지방": "아몬드, 연어, 우유, 계란",
    "식이섬유": "현미밥, 오트밀, 브로콜리, 사과",
    "칼슘": "우유, 요거트, 멸치볶음, 두부",
    "철분": "소고기, 계란, 시금치나물, 두부",
    "칼륨": "바나나, 감자, 시금치나물, 고구마",
    "인": "닭가슴살, 우유, 아몬드, 연어",
    "비타민A": "당근, 고구마, 계란, 시금치나물",
    "티아민": "돼지고기, 현미밥, 연어, 오트밀",
    "리보플라빈": "우유, 계란, 아몬드, 버섯볶음",
    "니아신": "닭가슴살, 참치, 연어",
    "비타민C": "브로콜리, 사과, 토마토",
    "비타민D": "연어, 계란, 우유",
    "나트륨": "김치, 국·찌개류, 라면 과잉 섭취 주의",
    "당류": "탄산음료, 케이크, 디저트류 섭취 주의",
    "포화지방산": "삼겹살, 치킨, 피자 과다 섭취 주의",
    "트랜스지방산": "튀김류, 패스트푸드 섭취 제한",
    "콜레스테롤": "계란노른자, 내장류 과다 섭취 주의"
}

NON_MEAL_PATTERN = (
    "소금|천일염|식용유|설탕|간장|고추장|된장|참기름|들기름|후추|고춧가루|식초|마요네즈|케첩|"
    "물엿|올리고당|향신료|조미료|춘장|소스|분말|가루|원액|농축액|엑기스|시럽|육수|다시마|액젓|쌈장|"
    "드레싱|양념장|기름장|주류|맥주|소주|막걸리|와인|위스키|빙수|케이크|과자|초콜릿|사탕|젤리|아이스크림|"
    "마카롱|도넛|쿠키|타르트|와플|크로플|스낵|껌|캔디|탄산|콜라|사이다|에이드|라떼|프라페|스무디|커피|차|음료|주스"
)

SNACK_EXCLUDE_PATTERN = (
    "소금|천일염|식용유|설탕|간장|고추장|된장|참기름|들기름|후추|고춧가루|식초|마요네즈|케첩|"
    "물엿|올리고당|향신료|조미료|춘장|소스|분말|가루|원액|농축액|엑기스|시럽|육수|다시마|액젓|쌈장|"
    "드레싱|양념장|기름장|주류|맥주|소주|막걸리|와인|위스키"
)

def inject_custom_styles():
    st.markdown(
        """
        <style>
        .stApp {
            background-color: rgb(248, 250, 252);
        }
        [data-testid="stSidebar"] {
            background-color: rgb(241, 245, 249);
            border-right: 2px solid rgb(203, 213, 225);
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 14px !important;
            padding: 18px !important;
            background-color: rgb(255, 255, 255);
            border: 1.5px solid rgb(203, 213, 225) !important;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.05);
            margin-bottom: 14px;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.zone-emerald) {
            background: linear-gradient(180deg, rgba(236, 253, 245, 0.9) 0%, rgb(255, 255, 255) 140px) !important;
            border: 2px solid rgb(16, 185, 129) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.zone-blue) {
            background: linear-gradient(180deg, rgba(239, 246, 255, 0.9) 0%, rgb(255, 255, 255) 140px) !important;
            border: 2px solid rgb(59, 130, 246) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.zone-violet) {
            background: linear-gradient(180deg, rgba(245, 243, 255, 0.9) 0%, rgb(255, 255, 255) 140px) !important;
            border: 2px solid rgb(139, 92, 246) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.zone-amber) {
            background: linear-gradient(180deg, rgba(255, 251, 235, 0.95) 0%, rgb(255, 255, 255) 140px) !important;
            border: 2px solid rgb(245, 158, 11) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.side-indigo) {
            background-color: rgb(255, 255, 255) !important;
            border: 2px solid rgb(99, 102, 241) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.side-teal) {
            background-color: rgb(255, 255, 255) !important;
            border: 2px solid rgb(20, 184, 166) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.side-orange) {
            background-color: rgb(255, 255, 255) !important;
            border: 2px solid rgb(249, 115, 22) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.rec-item-card) {
            background-color: rgb(255, 255, 255) !important;
            border: 1.5px solid rgb(251, 191, 36) !important;
        }
        [data-testid="stMetric"] {
            background-color: rgb(255, 255, 255);
            border: 1.5px solid rgb(191, 219, 254);
            border-top: 4px solid rgb(59, 130, 246);
            border-radius: 10px;
            padding: 12px 14px;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
        }
        .stSelectbox div[data-baseweb="select"] > div,
        .stNumberInput div[data-baseweb="input"],
        .stTextInput div[data-baseweb="input"] {
            background-color: rgb(255, 255, 255) !important;
            border: 1.5px solid rgb(148, 163, 184) !important;
            border-radius: 8px !important;
        }
        .stSelectbox div[data-baseweb="select"] > div:focus-within,
        .stNumberInput div[data-baseweb="input"]:focus-within,
        .stTextInput div[data-baseweb="input"]:focus-within {
            border: 2px solid rgb(37, 99, 235) !important;
            box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.16) !important;
        }
        .stRadio > div[role="radiogroup"] {
            background-color: rgb(255, 255, 255);
            border: 1.5px solid rgb(148, 163, 184);
            border-radius: 8px;
            padding: 7px 12px;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            padding: 6px;
            background-color: rgb(243, 244, 246);
            border: 1.5px solid rgb(209, 213, 219);
            border-radius: 10px;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: rgb(255, 255, 255);
            border: 1px solid rgb(209, 213, 219);
            border-radius: 8px;
            padding: 8px 16px;
            font-weight: 600;
            color: rgb(55, 65, 81);
        }
        .stTabs [aria-selected="true"] {
            background-color: rgb(124, 58, 237) !important;
            color: rgb(255, 255, 255) !important;
            border: 1.5px solid rgb(109, 40, 217) !important;
        }
        .stButton > button {
            border-radius: 8px !important;
            font-weight: 700 !important;
            border: 1.5px solid rgb(148, 163, 184) !important;
        }
        .banner-emerald {
            background-color: rgb(16, 185, 129);
            color: rgb(255, 255, 255);
            padding: 9px 14px;
            border-radius: 9px;
            font-size: 1.08rem;
            font-weight: 700;
            margin-bottom: 14px;
        }
        .banner-blue {
            background-color: rgb(37, 99, 235);
            color: rgb(255, 255, 255);
            padding: 9px 14px;
            border-radius: 9px;
            font-size: 1.08rem;
            font-weight: 700;
            margin-bottom: 14px;
        }
        .banner-violet {
            background-color: rgb(124, 58, 237);
            color: rgb(255, 255, 255);
            padding: 9px 14px;
            border-radius: 9px;
            font-size: 1.08rem;
            font-weight: 700;
            margin-bottom: 14px;
        }
        .banner-amber {
            background-color: rgb(217, 119, 6);
            color: rgb(255, 255, 255);
            padding: 9px 14px;
            border-radius: 9px;
            font-size: 1.08rem;
            font-weight: 700;
            margin-bottom: 14px;
        }
        .side-title-indigo {
            background-color: rgb(79, 70, 229);
            color: rgb(255, 255, 255);
            padding: 7px 12px;
            border-radius: 7px;
            font-size: 0.98rem;
            font-weight: 700;
            margin-bottom: 12px;
        }
        .side-title-teal {
            background-color: rgb(13, 148, 136);
            color: rgb(255, 255, 255);
            padding: 7px 12px;
            border-radius: 7px;
            font-size: 0.98rem;
            font-weight: 700;
            margin-bottom: 12px;
        }
        .side-title-orange {
            background-color: rgb(234, 88, 12);
            color: rgb(255, 255, 255);
            padding: 7px 12px;
            border-radius: 7px;
            font-size: 0.98rem;
            font-weight: 700;
            margin-bottom: 12px;
        }
        .preview-pill {
            background-color: rgb(240, 253, 244);
            border: 1.5px solid rgb(134, 239, 172);
            color: rgb(22, 101, 52);
            border-radius: 9px;
            padding: 10px 14px;
            font-size: 0.92rem;
            font-weight: 600;
            margin-top: 6px;
            margin-bottom: 10px;
        }
        .profile-summary-box {
            background-color: rgb(238, 242, 255);
            border: 1.5px solid rgb(165, 180, 252);
            color: rgb(49, 46, 129);
            border-radius: 8px;
            padding: 10px 12px;
            font-size: 0.86rem;
            line-height: 1.55;
            margin-top: 8px;
        }
        .target-summary-box {
            background-color: rgb(240, 253, 250);
            border: 1.5px solid rgb(94, 234, 212);
            color: rgb(17, 94, 89);
            border-radius: 8px;
            padding: 10px 12px;
            font-size: 0.88rem;
            font-weight: 600;
            line-height: 1.55;
            margin-top: 8px;
        }
        .desc-box {
            background-color: rgb(248, 250, 252);
            border: 1px solid rgb(203, 213, 225);
            color: rgb(51, 65, 85);
            border-radius: 8px;
            padding: 8px 10px;
            font-size: 0.82rem;
            line-height: 1.45;
            margin-top: 6px;
            margin-bottom: 8px;
        }
        .badge-eaten {
            display: inline-block;
            background-color: rgb(220, 252, 231);
            color: rgb(21, 128, 61);
            border: 1px solid rgb(134, 239, 172);
            border-radius: 999px;
            padding: 2px 8px;
            font-size: 0.76rem;
            font-weight: 700;
        }
        .badge-planned {
            display: inline-block;
            background-color: rgb(219, 234, 254);
            color: rgb(29, 78, 216);
            border: 1px solid rgb(147, 197, 253);
            border-radius: 999px;
            padding: 2px 8px;
            font-size: 0.76rem;
            font-weight: 700;
        }
        .badge-meal {
            display: inline-block;
            background-color: rgb(254, 243, 199);
            color: rgb(180, 83, 9);
            border: 1px solid rgb(252, 211, 77);
            border-radius: 999px;
            padding: 2px 8px;
            font-size: 0.76rem;
            font-weight: 700;
            margin-right: 4px;
        }
        .sub-divider {
            border-top: 1.5px dashed rgb(203, 213, 225);
            margin: 10px 0;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

def render_dashed_line():
    st.markdown("<div class='sub-divider'></div>", unsafe_allow_html=True)

def find_default_csv_path():
    search_dirs = [os.getcwd()]
    if "__file__" in globals():
        search_dirs.append(os.path.dirname(os.path.abspath(__file__)))
    for sub in ["Downloads", "Desktop", "Documents", ".spyder-py3"]:
        p = os.path.expanduser(f"~/{sub}")
        if os.path.isdir(p):
            search_dirs.append(p)

    target_names = [
        "전국통합식품영양성분정보표준데이터 (1).csv",
        "전국통합식품영양성분정보표준데이터.csv"
    ]
    for d in search_dirs:
        for fname in target_names:
            candidate = os.path.join(d, fname)
            if os.path.isfile(candidate):
                return candidate
        matched = sorted(glob.glob(os.path.join(d, "*전국통합식품영양성분정보표준데이터*.csv")))
        if matched:
            return matched[0]
    return None

def parse_csv_source(file_source):
    raw = None
    for enc in ["cp949", "utf-8-sig", "euc-kr", "utf-8"]:
        try:
            if hasattr(file_source, "seek"):
                file_source.seek(0)
            raw = pd.read_csv(file_source, encoding=enc, low_memory=False)
            break
        except Exception:
            raw = None

    if raw is None or "식품명" not in raw.columns:
        return pd.DataFrame(columns=EMPTY_COLUMNS)

    req_cols = [c for c in ["에너지(kcal)", "탄수화물(g)", "단백질(g)", "지방(g)"] if c in raw.columns]
    if req_cols:
        raw = raw.dropna(subset=req_cols).copy()

    clean = pd.DataFrame()
    clean["식품명"] = raw["식품명"].astype(str).str.strip()
    clean["데이터구분명"] = (
        raw["데이터구분명"].fillna("일반식품").astype(str).str.strip()
        if "데이터구분명" in raw.columns
        else "음식"
    )

    if "식품중량" in raw.columns:
        w_num = pd.to_numeric(raw["식품중량"].astype(str).str.extract(r"(\d+\.?\d*)")[0], errors="coerce").fillna(150.0)
    else:
        w_num = pd.Series(150.0, index=raw.index)
    clean["기본중량"] = np.where((w_num >= 20.0) & (w_num <= 600.0), w_num, 150.0)

    for src_col, dst_col in CSV_COL_MAP.items():
        if src_col in raw.columns:
            clean[dst_col] = pd.to_numeric(raw[src_col], errors="coerce").fillna(0.0)
        else:
            clean[dst_col] = 0.0

    meals = clean[clean["데이터구분명"] == "음식"].copy()
    if meals.empty:
        meals = clean.copy()

    meals["표시명"] = meals["식품명"].str.split("_").str[0].str.strip()
    meals["표시명"] = meals["표시명"].str.replace(r"\s*\(.*?\)\s*", "", regex=True).str.strip()
    meals = meals[meals["표시명"] != ""]

    grouped_meals = meals.groupby("표시명", as_index=False)[["기본중량"] + NUTRIENT_COLS].median()
    grouped_meals["식품명"] = grouped_meals["표시명"]
    grouped_meals["분류"] = "음식"

    core_rules = [
        ("피자", clean["식품명"].str.startswith("피자_", na=False), "음식", 200),
        ("라면", clean["식품명"].str.startswith("라면_", na=False), "음식", 500),
        ("치킨", clean["식품명"].str.startswith("닭튀김", na=False), "음식", 250),
        ("양념치킨", clean["식품명"].str.contains("닭강정|양념치킨", na=False) & (~clean["식품명"].str.contains("치밥|도시락|볶음밥|소스", na=False)), "음식", 250),
        ("햄버거", clean["식품명"].str.startswith(("버거", "햄버거"), na=False), "음식", 200),
        ("닭가슴살", clean["식품명"].str.contains("닭가슴살", na=False) & (clean["단백질"] >= 18.0) & (clean["탄수화물"] <= 6.0) & (clean["열량"] <= 180.0), "음식", 150),
        ("닭가슴살 소시지", clean["식품명"].str.contains("닭가슴살", na=False) & clean["식품명"].str.contains("소시지|후랑크", na=False), "간식", 100),
        ("닭가슴살 스테이크", clean["식품명"].str.contains("닭가슴살", na=False) & clean["식품명"].str.contains("스테이크", na=False) & (~clean["식품명"].str.contains("밥|도시락", na=False)), "음식", 150),
        ("현미밥", clean["식품명"].str.contains("순 현미밥|현미밥", na=False) & (~clean["식품명"].str.contains("&|x|X|볶음|덮밥|도시락|김밥|닭|불고기|제육|오리", na=False)), "음식", 210),
        ("계란", clean["식품명"].isin(["달걀_삶은것", "달걀"]), "음식", 100),
        ("삶은 계란", clean["식품명"] == "달걀_삶은것", "음식", 100),
        ("계란후라이", clean["식품명"].str.contains("달걀후라이|달걀부침", na=False), "음식", 60),
        ("계란말이", clean["식품명"].str.contains("달걀말이", na=False), "음식", 100),
        ("계란찜", clean["식품명"] == "달걀찜", "음식", 150),
        ("두부", clean["식품명"].str.contains("두부", na=False) & (~clean["식품명"].str.contains("찌개|국|전골|조림|볶음|무침|김치|과자|칩|스낵|샐러드|스테이크|만두|동그랑땡|달걀", na=False)) & (clean["열량"] <= 140.0), "음식", 150),
        ("연어", clean["식품명"].str.contains("연어구이|훈제연어스테이크", na=False), "음식", 150),
        ("삼겹살", clean["식품명"].str.contains("삼겹살구이", na=False), "음식", 180),
        ("소고기", clean["식품명"].str.contains("소고기구이|수육_소고기", na=False), "음식", 150),
        ("그릭요거트", clean["식품명"].str.contains("그릭요거트|그릭 요거트", na=False) & (~clean["식품명"].str.contains("케이크|크로플|아이스크림|빙수|과자|초콜릿|빵", na=False)) & (clean["열량"] <= 200.0), "간식", 150),
        ("요거트", clean["식품명"].str.contains("플레인요거트|마시는요거트", na=False) & (~clean["식품명"].str.contains("케이크|크로플|아이스크림|빙수", na=False)), "간식", 150),
        ("단백질 쉐이크", clean["식품명"].str.contains("단백질쉐이크|프로틴", na=False) & (~clean["식품명"].str.contains("쿠키|바|초코볼|칩|빵|죽", na=False)), "간식", 40),
        ("두유", clean["식품명"].str.contains("두유", na=False) & (~clean["식품명"].str.contains("케이크|아이스크림|라떼|크림|면|빵", na=False)) & (clean["열량"] <= 100.0), "간식", 190),
        ("아몬드", clean["식품명"].str.contains("아몬드", na=False) & (clean["열량"] >= 500.0) & (clean["단백질"] >= 15.0), "간식", 30),
        ("오트밀", clean["식품명"].str.contains("오트밀", na=False) & (~clean["식품명"].str.contains("쿠키|스콘|빵|케이크|초콜릿|바", na=False)), "음식", 50),
        ("사과", clean["식품명"].str.contains("사과", na=False) & (clean["열량"] >= 40.0) & (clean["열량"] <= 75.0) & (clean["지방"] <= 1.0) & (~clean["식품명"].str.contains("주스|음료|차|식초|케이크|빵", na=False)), "간식", 180),
        ("바나나", clean["식품명"].str.contains("바나나", na=False) & (clean["열량"] >= 70.0) & (clean["열량"] <= 115.0) & (clean["지방"] <= 1.5) & (~clean["식품명"].str.contains("라떼|우유|주스|음료|스무디", na=False)), "간식", 120),
        ("토마토", clean["식품명"].str.contains("토마토", na=False) & (clean["열량"] <= 45.0) & (clean["지방"] <= 1.0) & (~clean["식품명"].str.contains("주스|소스|케첩|커피|차|에이드", na=False)), "간식", 150),
        ("브로콜리", clean["식품명"].str.startswith("브로콜리", na=False), "음식", 100),
        ("아메리카노", clean["식품명"].str.contains("커피_아메리카노", na=False), "간식", 350)
    ]

    core_rows = []
    for rep_name, mask_cond, cat_name, def_weight in core_rules:
        sub = clean[mask_cond]
        if not sub.empty:
            med = sub[NUTRIENT_COLS].median()
            item_dict = {
                "표시명": rep_name,
                "식품명": rep_name,
                "분류": cat_name,
                "기본중량": def_weight
            }
            for col in NUTRIENT_COLS:
                item_dict[col] = round(float(med[col]), 2)
            core_rows.append(item_dict)

    core_df = pd.DataFrame(core_rows) if core_rows else pd.DataFrame(columns=EMPTY_COLUMNS)
    merged = pd.concat([core_df, grouped_meals[EMPTY_COLUMNS]], ignore_index=True)
    merged = merged.drop_duplicates(subset=["표시명"], keep="first").copy()
    merged["기본중량"] = merged["기본중량"].round(0).astype(int)
    for col in NUTRIENT_COLS:
        merged[col] = merged[col].round(2)
    merged = merged.sort_values(by="표시명").reset_index(drop=True)
    return merged

def get_food_dataframe(uploaded_file=None):
    if uploaded_file is not None:
        return parse_csv_source(uploaded_file)
    auto_path = find_default_csv_path()
    if auto_path is not None:
        cached_key = f"simple_csv_df_{auto_path}"
        if cached_key not in st.session_state:
            st.session_state[cached_key] = parse_csv_source(auto_path)
        return st.session_state[cached_key]
    return pd.DataFrame(columns=EMPTY_COLUMNS)

def search_foods(keyword, food_df):
    kw = keyword.strip()
    if food_df.empty or not kw:
        return food_df
    matched = food_df[food_df["표시명"].str.contains(kw, case=False, na=False)].copy()
    if matched.empty:
        return matched
    ranks = np.where(
        matched["표시명"] == kw,
        0,
        np.where(matched["표시명"].str.startswith(kw, na=False), 1, 2)
    )
    matched["_rank"] = ranks
    matched["_len"] = matched["표시명"].str.len()
    return matched.sort_values(by=["_rank", "_len", "표시명"]).drop(columns=["_rank", "_len"]).reset_index(drop=True)

def get_targets(gender, weight, height, age, mode, general_activity):
    bmi = weight / ((height / 100.0) ** 2)
    if bmi < 18.5:
        bmi_status = "저체중"
    elif bmi < 23.0:
        bmi_status = "정상 체중"
    elif bmi < 25.0:
        bmi_status = "과체중(비만전단계)"
    else:
        bmi_status = "비만"
    bmr = 10.0 * weight + 6.25 * height - 5.0 * age + (5.0 if gender == "남성" else -161.0)
    act_factor = ACTIVITY_GENERAL[general_activity][gender] if mode == "일반인" else 1.375
    tdee = bmr * act_factor
    spec = MODE_SPECS[mode]
    target_cal = tdee * spec["cal_mult"]
    is_male = gender == "남성"

    fiber_base = 30.0 if is_male else (25.0 if age >= 50 else 20.0)
    ca_base = (700.0 if age >= 50 else 800.0) if is_male else (800.0 if age >= 50 else 700.0)
    ca_min = (600.0 if age >= 50 else 650.0) if is_male else (600.0 if age >= 50 else 550.0)
    ca_max = 2000.0 if age >= 50 else 2500.0

    fe_base = (9.0 if age >= 50 else 10.0) if is_male else (8.0 if age >= 50 else 14.0)
    fe_min = (7.0 if age >= 50 else 8.0) if is_male else (6.0 if age >= 50 else 11.0)

    vita_base = (700.0 if age >= 65 else (750.0 if age >= 50 else 800.0)) if is_male else (600.0 if age >= 50 else 650.0)
    vita_min = (450.0 if age >= 65 else (500.0 if age >= 50 else 550.0)) if is_male else (400.0 if age >= 50 else 450.0)

    vitd_base = 15.0 if age >= 65 else 10.0
    na_adeq = 1100.0 if age >= 75 else (1300.0 if age >= 65 else 1500.0)
    p_max = 3000.0 if age >= 70 else 3500.0

    mm = spec["micro_mult"]
    targets = {
        "열량": round(target_cal, 1),
        "탄수화물": round((target_cal * spec["carb_ratio"]) / 4.0, 1),
        "단백질": round((target_cal * spec["prot_ratio"]) / 4.0, 1),
        "지방": round((target_cal * spec["fat_ratio"]) / 9.0, 1),
        "나트륨": round(spec["sodium_max"], 1),
        "당류": round((target_cal * spec["sugar_ratio"]) / 4.0, 1),
        "포화지방산": round((target_cal * spec["sat_fat_ratio"]) / 9.0, 1),
        "트랜스지방산": round((target_cal * spec["trans_fat_ratio"]) / 9.0, 2),
        "콜레스테롤": round(spec["chol_max"], 1),
        "식이섬유": round(fiber_base * mm["식이섬유"], 1),
        "칼슘": round(ca_base * mm["칼슘"], 1),
        "철분": round(fe_base * mm["철분"], 1),
        "칼륨": round(3500.0 * mm["칼륨"], 1),
        "인": round(700.0 * mm["인"], 1),
        "비타민A": round(vita_base * mm["비타민A"], 1),
        "티아민": round((1.2 if is_male else 1.1) * mm["티아민"], 2),
        "리보플라빈": round((1.5 if is_male else 1.2) * mm["리보플라빈"], 2),
        "니아신": round((16.0 if is_male else 14.0) * mm["니아신"], 1),
        "비타민C": round(100.0 * mm["비타민C"], 1),
        "비타민D": round(vitd_base * mm["비타민D"], 1)
    }

    min_limits = {
        "칼슘": ca_min,
        "철분": fe_min,
        "인": 580.0,
        "비타민A": vita_min,
        "티아민": 1.0 if is_male else 0.9,
        "리보플라빈": 1.3 if is_male else 1.0,
        "니아신": 12.0 if is_male else 11.0,
        "비타민C": 75.0,
        "나트륨_충분": na_adeq
    }

    max_limits = {
        "열량": round(target_cal * 1.1, 1),
        "탄수화물": round(targets["탄수화물"] * 1.15, 1),
        "단백질": round(targets["단백질"] * 1.3, 1),
        "지방": round(targets["지방"] * 1.15, 1),
        "나트륨": targets["나트륨"],
        "당류": targets["당류"],
        "포화지방산": targets["포화지방산"],
        "트랜스지방산": targets["트랜스지방산"],
        "콜레스테롤": targets["콜레스테롤"],
        "칼슘": ca_max,
        "철분": 45.0,
        "인": p_max,
        "비타민A": 3000.0,
        "니아신": 35.0,
        "비타민C": 2000.0,
        "비타민D": 100.0
    }

    return {
        "bmi": round(bmi, 1),
        "bmi_status": bmi_status,
        "bmr": round(bmr, 0),
        "tdee": round(tdee, 0),
        "act_factor": act_factor,
        "spec": spec,
        "targets": targets,
        "min_limits": min_limits,
        "max_limits": max_limits
    }

def compute_intake_totals(meal_log):
    eaten = {k: 0.0 for k in NUTRIENT_COLS}
    planned = {k: 0.0 for k in NUTRIENT_COLS}
    combined = {k: 0.0 for k in NUTRIENT_COLS}
    for item in meal_log:
        bucket = eaten if item["구분"] == LABEL_EATEN else planned
        for col in NUTRIENT_COLS:
            val = float(item.get(col, 0.0))
            bucket[col] += val
            combined[col] += val
    return eaten, planned, combined

def evaluate_nutrients(totals, profile_res):
    targets = profile_res["targets"]
    min_limits = profile_res["min_limits"]
    max_limits = profile_res["max_limits"]
    upper_only = {"나트륨", "당류", "포화지방산", "트랜스지방산", "콜레스테롤"}

    deficient = []
    excessive = []
    all_rows = []

    for name, group, unit in NUTRIENT_META:
        cur = round(totals.get(name, 0.0), 2)
        tgt = targets[name]
        pct = round((cur / tgt * 100.0), 1) if tgt > 0 else 0.0
        min_v = min_limits.get(name, None)
        max_v = max_limits.get(name, None)
        status = "적정"

        if name in upper_only:
            if cur > tgt:
                status = "초과(상한선 돌파)"
                excessive.append({
                    "영양소": name,
                    "현재 합계": f"{cur:g} {unit}",
                    "권장 상한": f"{tgt:g} {unit}",
                    "초과량": f"+{round(cur - tgt, 2):g} {unit}",
                    "관리 및 주의 식품": FOOD_GUIDE.get(name, "")
                })
            elif cur >= tgt * 0.85:
                status = "주의(상한 근접)"
            else:
                status = "안정(여유)"
        else:
            if max_v is not None and cur > max_v:
                status = "초과(최대/허용량 초과)"
                excessive.append({
                    "영양소": name,
                    "현재 합계": f"{cur:g} {unit}",
                    "권장 상한": f"{max_v:g} {unit}",
                    "초과량": f"+{round(cur - max_v, 2):g} {unit}",
                    "관리 및 주의 식품": f"목표({tgt:g}{unit}) 및 허용 상한 초과"
                })
            elif min_v is not None and cur < min_v:
                status = "심각 부족(최소섭취량 미달)"
                deficient.append({
                    "영양소": name,
                    "부족 단계": "최소섭취량 미달",
                    "현재 합계": f"{cur:g} {unit}",
                    "목표 권장량": f"{tgt:g} {unit} (최소 {min_v:g})",
                    "부족량": f"-{round(tgt - cur, 2):g} {unit}",
                    "추천 식품 예시": FOOD_GUIDE.get(name, "")
                })
            elif cur < tgt * 0.85:
                status = "부족(권장량 미달)"
                deficient.append({
                    "영양소": name,
                    "부족 단계": "권장섭취량 미달",
                    "현재 합계": f"{cur:g} {unit}",
                    "목표 권장량": f"{tgt:g} {unit}",
                    "부족량": f"-{round(tgt - cur, 2):g} {unit}",
                    "추천 식품 예시": FOOD_GUIDE.get(name, "")
                })

        all_rows.append({
            "구분": group,
            "영양소": name,
            "현재 합계": f"{cur:g} {unit}",
            "목표/상한": f"{tgt:g} {unit}",
            "달성률(%)": pct,
            "상태": status
        })

    return deficient, excessive, pd.DataFrame(all_rows)

def recommend_meals(food_df, totals, profile_res, mode, next_meal_type, top_n=12, logged_names=None):
    targets = profile_res["targets"]
    rem_cal = targets["열량"] - totals["열량"]
    rem_carb = targets["탄수화물"] - totals["탄수화물"]
    rem_prot = targets["단백질"] - totals["단백질"]
    rem_fat = targets["지방"] - totals["지방"]
    rem_na = targets["나트륨"] - totals["나트륨"]

    rem_summary = {
        "남은칼로리": round(rem_cal, 0),
        "남은탄수화물": round(rem_carb, 1),
        "남은단백질": round(rem_prot, 1),
        "남은지방": round(rem_fat, 1),
        "남은나트륨": round(rem_na, 0)
    }

    if food_df.empty:
        return pd.DataFrame(), False, rem_summary

    if next_meal_type == "간식":
        candidates = food_df[~food_df["표시명"].str.contains(SNACK_EXCLUDE_PATTERN, na=False)].copy()
        serving_g = candidates["기본중량"].clip(30, 180)
    else:
        meal_subset = food_df[
            (food_df["분류"] == "음식") & (~food_df["표시명"].str.contains(NON_MEAL_PATTERN, na=False))
        ]
        if meal_subset.empty:
            meal_subset = food_df[~food_df["표시명"].str.contains(NON_MEAL_PATTERN, na=False)]
        candidates = meal_subset.copy()
        serving_g = candidates["기본중량"].clip(100, 300)

    if logged_names:
        unlogged = candidates[~candidates["표시명"].isin(logged_names)]
        if len(unlogged) >= top_n:
            candidates = unlogged.copy()
            serving_g = serving_g.loc[candidates.index]

    if candidates.empty:
        return pd.DataFrame(), False, rem_summary

    ratio = serving_g / 100.0
    candidates["제공중량"] = serving_g.round(0).astype(int)
    for col in ["열량", "탄수화물", "단백질", "지방", "나트륨", "당류", "식이섬유"]:
        candidates[f"메뉴_{col}"] = (candidates[col] * ratio).round(1)

    min_cal = 30.0 if next_meal_type == "간식" else 60.0
    candidates = candidates[(candidates["메뉴_열량"] >= min_cal) & (candidates["메뉴_당류"] <= 25.0)].copy()
    if candidates.empty:
        return pd.DataFrame(), False, rem_summary

    low_budget_mode = (rem_na <= 0) or (rem_cal <= 150)
    if not low_budget_mode:
        filtered = candidates[
            (candidates["메뉴_열량"] <= rem_cal * 1.1) &
            (candidates["메뉴_나트륨"] <= rem_na)
        ].copy()
        if len(filtered) < top_n:
            relaxed = candidates[
                (candidates["메뉴_열량"] <= max(rem_cal * 1.25, 350.0)) &
                (candidates["메뉴_나트륨"] <= max(rem_na * 1.2, 400.0))
            ].copy()
            filtered = relaxed if len(relaxed) >= top_n else candidates.sort_values(by=["메뉴_나트륨", "메뉴_열량"]).head(max(top_n * 2, 30)).copy()
            if rem_na <= 0 or rem_cal <= 150:
                low_budget_mode = True
    else:
        filtered = candidates[
            (candidates["메뉴_나트륨"] <= 350.0) &
            (candidates["메뉴_열량"] <= max(300.0, rem_cal * 1.15))
        ].copy()
        if len(filtered) < top_n:
            filtered = candidates.sort_values(by=["메뉴_나트륨", "메뉴_열량"]).head(max(top_n * 2, 30)).copy()

    prot_weight = 3.5 if mode in ["다이어트", "린매스업"] else (2.8 if mode == "벌크업" else 2.2)
    carb_weight = 1.6 if mode in ["벌크업", "린매스업"] else 1.0

    p_gain = np.minimum(filtered["메뉴_단백질"], max(rem_prot, 0.0)) if rem_prot > 0 else filtered["메뉴_단백질"] * 0.2
    c_gain = np.minimum(filtered["메뉴_탄수화물"], max(rem_carb, 0.0)) if rem_carb > 0 else 0.0
    fib_gain = filtered["메뉴_식이섬유"] * 2.0
    na_pen = (filtered["메뉴_나트륨"] / max(rem_na, 300.0)) * 20.0
    sugar_pen = filtered["메뉴_당류"] * 1.5
    fat_pen = np.maximum(0.0, filtered["메뉴_지방"] - max(rem_fat, 5.0)) * 2.5
    cal_pen = np.maximum(0.0, filtered["메뉴_열량"] - max(rem_cal, 150.0)) * 0.15

    filtered["추천점수"] = p_gain * prot_weight + c_gain * carb_weight + fib_gain - na_pen - sugar_pen - fat_pen - cal_pen
    top_recs = filtered.sort_values(by="추천점수", ascending=False).drop_duplicates(subset=["표시명"]).head(top_n).reset_index(drop=True)

    reasons = []
    for _, row in top_recs.iterrows():
        cal_pct = round((row["메뉴_열량"] / rem_cal * 100.0), 0) if rem_cal > 0 else 100
        na_tag = "여유 내" if row["메뉴_나트륨"] <= max(rem_na, 0) else "저염 관리"
        cal_txt = f"남은 칼로리의 {int(cal_pct)}% 사용" if rem_cal > 0 else "저열량·저염 집중"
        reasons.append(f"단백질 +{row['메뉴_단백질']:.1f}g 보충 · 나트륨 {int(row['메뉴_나트륨'])}mg({na_tag}) · {cal_txt}")
    top_recs["추천사유"] = reasons

    return top_recs, low_budget_mode, rem_summary

def make_log_entry(food_row, status_type, meal_time, grams):
    ratio = grams / 100.0
    entry = {
        "구분": status_type,
        "끼니": meal_time,
        "식품명": food_row["표시명"],
        "분량": int(grams)
    }
    for col in NUTRIENT_COLS:
        entry[col] = round(float(food_row[col]) * ratio, 2)
    return entry

def run_dashboard():
    st.set_page_config(page_title="식단·영양 헬스케어 대시보드", layout="wide")
    inject_custom_styles()

    if "meal_log" not in st.session_state:
        st.session_state.meal_log = []

    auto_csv = find_default_csv_path()

    with st.sidebar:
        with st.container(border=True):
            st.markdown("<div class='side-indigo'></div><div class='side-title-indigo'>내 신체 정보 입력</div>", unsafe_allow_html=True)
            sb_c1, sb_c2 = st.columns(2)
            with sb_c1:
                gender = st.selectbox("성별", ["남성", "여성"], index=0)
                height = st.number_input("키 (cm)", min_value=120.0, max_value=230.0, value=175.0, step=0.5)
            with sb_c2:
                age = st.number_input("나이 (세)", min_value=15, max_value=100, value=22, step=1)
                weight = st.number_input("몸무게 (kg)", min_value=30.0, max_value=200.0, value=70.0, step=0.5)
            sidebar_profile_box = st.empty()

        with st.container(border=True):
            st.markdown("<div class='side-teal'></div><div class='side-title-teal'>목표 모드 설정</div>", unsafe_allow_html=True)
            mode = st.selectbox("식단 관리 모드", ["일반인", "다이어트", "린매스업", "벌크업"], index=2)
            general_activity = "2. 저활동적"
            if mode == "일반인":
                render_dashed_line()
                general_activity = st.radio(
                    "평소 활동량 선택 (4단계)",
                    list(ACTIVITY_GENERAL.keys()),
                    index=1
                )
                sel_coef = ACTIVITY_GENERAL[general_activity][gender]
                desc_plain = ACTIVITY_GENERAL[general_activity]["desc"]
                st.markdown(
                    f"<div class='desc-box'><b>적용 활동계수({gender}): {sel_coef}</b><br>{desc_plain}</div>",
                    unsafe_allow_html=True
                )

            profile_res = get_targets(gender, weight, height, age, mode, general_activity)
            spec = profile_res["spec"]
            tgt = profile_res["targets"]

            sidebar_profile_box.markdown(
                f"<div class='profile-summary-box'>"
                f"<b>BMI:</b> {profile_res['bmi']} ({profile_res['bmi_status']})<br>"
                f"<b>기초대사량(BMR):</b> {profile_res['bmr']:,.0f} kcal<br>"
                f"<b>유지열량(TDEE):</b> {profile_res['tdee']:,.0f} kcal (계수 {profile_res['act_factor']})"
                f"</div>",
                unsafe_allow_html=True
            )

            st.markdown(
                f"<div class='target-summary-box'>"
                f"[{mode}] 하루 목표: {tgt['열량']:,.0f} kcal<br>"
                f"탄 {int(spec['carb_ratio']*100)}% · 단 {int(spec['prot_ratio']*100)}% · 지 {int(spec['fat_ratio']*100)}%<br>"
                f"체중당 단백질: {tgt['단백질']/weight:.2f} g/kg"
                f"</div>",
                unsafe_allow_html=True
            )

        sidebar_meal_container = st.container(border=True)

    st.title("식단·영양 헬스케어 대시보드")

    with st.expander("프로젝트 설명서 및 이용 안내 보기 (클릭)"):
        st.markdown(
            "- **간편한 화면 동선**: 좌측 사이드바 맨 위에서 **내 신체 정보(성별·나이·키·몸무게)**와 **목표 모드**를 설정하고, 메인 화면 맨 위에서 **오늘 먹은 음식과 앞으로 먹을 음식**을 바로 검색해 추가할 수 있습니다.\n"
            "- **모드별 활동계수 설계 기준**: `일반인` 모드는 개인별 직업·생활 패턴 차이가 크므로 4단계 활동 수준을 직접 선택해 반영하며, `다이어트·린매스업·벌크업` 모드는 규칙적인 운동을 전제로 표준 운동 활동계수(1.375)를 일괄 적용한 뒤 각 목표별 열량 증감률(다이어트 -20%, 린매스업 +10%, 벌크업 +20%)과 탄·단·지 비율로 정밀 조정하도록 단순화했습니다.\n"
            "- **먹은 음식 + 먹을 음식 통합 진단**: 이미 섭취한 음식(`먹은 음식`)과 계획 중인 식단(`먹을 음식`)을 합산해 부족·초과 영양소를 미리 시뮬레이션하고 다음 끼니 최적 메뉴를 추천합니다."
        )

    with st.container(border=True):
        st.markdown("<div class='zone-emerald'></div><div class='banner-emerald'>1. 식단 검색 및 추가 (먹은 음식 · 먹을 음식)</div>", unsafe_allow_html=True)

        uploaded_csv = None
        if auto_csv is None:
            uploaded_csv = st.file_uploader("식품영양성분 CSV 파일 선택", type=["csv"])
        food_df = get_food_dataframe(uploaded_csv)

        top_c1, top_c2, top_c3 = st.columns([1.5, 2.0, 1.0])
        with top_c1:
            search_kw = st.text_input("음식 이름 검색", placeholder="예: 라면, 피자, 닭가슴살, 현미밥, 계란")
        matched_df = search_foods(search_kw, food_df)

        with top_c2:
            if matched_df.empty:
                selected_food_label = None
                default_g = 150
                st.selectbox("대표 음식 선택", ["검색 결과 없음"], disabled=True)
            else:
                food_options = matched_df["표시명"].tolist()
                selected_food_label = st.selectbox(f"대표 음식 선택 ({len(food_options):,}종)", food_options)
                sel_row = matched_df[matched_df["표시명"] == selected_food_label].iloc[0]
                default_g = int(sel_row.get("기본중량", 150))

        with top_c3:
            grams = st.number_input("섭취 분량 (g)", min_value=5, max_value=2000, value=default_g, step=10)

        bot_c1, bot_c2, bot_c3, bot_c4 = st.columns([1.5, 1.1, 1.0, 1.0])
        with bot_c1:
            intake_type = st.radio("식단 기록 상태", [LABEL_EATEN, LABEL_PLANNED], horizontal=True)
        with bot_c2:
            meal_time = st.selectbox("끼니 시간대", ["아침", "점심", "저녁", "간식"], index=2)
        with bot_c3:
            st.write("")
            add_clicked = st.button("+ 식단에 담기", type="primary", use_container_width=True, disabled=(selected_food_label is None))
        with bot_c4:
            st.write("")
            sample_clicked = st.button("예시 식단 채우기", use_container_width=True, disabled=food_df.empty)

        if selected_food_label is not None:
            p_row = matched_df[matched_df["표시명"] == selected_food_label].iloc[0]
            p_ratio = grams / 100.0
            st.markdown(
                f"<div class='preview-pill'>"
                f"선택 메뉴 영양 미리보기 ({selected_food_label} {grams}g 기준) &nbsp;▶&nbsp; "
                f"열량 {p_row['열량']*p_ratio:,.0f} kcal &nbsp;|&nbsp; "
                f"탄수화물 {p_row['탄수화물']*p_ratio:.1f}g &nbsp;|&nbsp; "
                f"단백질 {p_row['단백질']*p_ratio:.1f}g &nbsp;|&nbsp; "
                f"지방 {p_row['지방']*p_ratio:.1f}g &nbsp;|&nbsp; "
                f"나트륨 {p_row['나트륨']*p_ratio:,.0f}mg"
                f"</div>",
                unsafe_allow_html=True
            )
        elif food_df.empty:
            st.warning("CSV 파일을 코드와 같은 폴더나 다운로드 폴더에 넣어주세요.")

        if add_clicked and selected_food_label is not None:
            row_data = matched_df[matched_df["표시명"] == selected_food_label].iloc[0]
            st.session_state.meal_log.append(make_log_entry(row_data, intake_type, meal_time, grams))
            st.rerun()

        if sample_clicked:
            sample_queries = [
                ("삶은 계란", LABEL_EATEN, "아침", 100),
                ("현미밥", LABEL_EATEN, "점심", 210),
                ("닭가슴살", LABEL_EATEN, "점심", 150),
                ("김치찌개", LABEL_PLANNED, "저녁", 250)
            ]
            for q_kw, s_type, m_time, g_val in sample_queries:
                found = search_foods(q_kw, food_df)
                if not found.empty:
                    st.session_state.meal_log.append(make_log_entry(found.iloc[0], s_type, m_time, g_val))
            st.rerun()

    with sidebar_meal_container:
        st.markdown(
            f"<div class='side-orange'></div><div class='side-title-orange'>오늘 담은 식단 ({len(st.session_state.meal_log)}개)</div>",
            unsafe_allow_html=True
        )
        if not st.session_state.meal_log:
            st.caption("메인 화면 상단에서 먹은 음식이나 먹을 음식을 추가해 보세요.")
        else:
            for idx, item in enumerate(st.session_state.meal_log):
                badge_cls = "badge-eaten" if item["구분"] == LABEL_EATEN else "badge-planned"
                with st.container(border=True):
                    i_col1, i_col2 = st.columns([3.7, 1.2])
                    with i_col1:
                        st.markdown(
                            f"<span class='badge-meal'>{item['끼니']}</span>"
                            f"<span class='{badge_cls}'>{item['구분']}</span><br>"
                            f"<b>{item['식품명']}</b> ({item['분량']}g)<br>"
                            f"<span style='font-size:0.8rem; color:rgb(71, 85, 105);'>"
                            f"{item['열량']:.0f}kcal · 탄 {item['탄수화물']:.0f}g · 단 {item['단백질']:.1f}g</span>",
                            unsafe_allow_html=True
                        )
                    with i_col2:
                        if st.button("삭제", key=f"del_{idx}", use_container_width=True):
                            st.session_state.meal_log.pop(idx)
                            st.rerun()

            if st.button("전체 식단 비우기", use_container_width=True):
                st.session_state.meal_log = []
                st.rerun()

    eaten_tot, planned_tot, total_intake = compute_intake_totals(st.session_state.meal_log)

    with st.container(border=True):
        st.markdown(
            "<div class='zone-blue'></div><div class='banner-blue'>2. 오늘의 5대 영양소 요약 (먹은 음식 + 먹을 음식 합산)</div>",
            unsafe_allow_html=True
        )
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric(
            "총 칼로리",
            f"{total_intake['열량']:,.0f} kcal",
            f"먹은 {eaten_tot['열량']:,.0f} + 먹을 {planned_tot['열량']:,.0f}"
        )
        m2.metric("탄수화물", f"{total_intake['탄수화물']:.1f} g", f"목표 {tgt['탄수화물']:.0f}g")
        m3.metric("단백질", f"{total_intake['단백질']:.1f} g", f"목표 {tgt['단백질']:.0f}g")
        m4.metric("지방", f"{total_intake['지방']:.1f} g", f"목표 {tgt['지방']:.0f}g")
        m5.metric("나트륨", f"{total_intake['나트륨']:,.0f} mg", f"상한 {tgt['나트륨']:,.0f}mg")

    deficient_list, excessive_list, all_eval_df = evaluate_nutrients(total_intake, profile_res)

    with st.container(border=True):
        st.markdown(
            "<div class='zone-violet'></div><div class='banner-violet'>3. 목표 대비 과부족 게이지 & 영양 진단 리포트</div>",
            unsafe_allow_html=True
        )
        tab1, tab2, tab3 = st.tabs([
            "5대 영양소 달성률 게이지",
            f"부족({len(deficient_list)}) · 초과({len(excessive_list)}) 영양소 상세 진단",
            "20대 영양소 전체 기준표 비교"
        ])

        with tab1:
            core_items = [
                ("칼로리", "열량", "kcal"),
                ("탄수화물", "탄수화물", "g"),
                ("단백질", "단백질", "g"),
                ("지방", "지방", "g"),
                ("나트륨 (일일 상한)", "나트륨", "mg")
            ]
            for label, key, unit in core_items:
                cur_v = total_intake[key]
                tgt_v = tgt[key]
                ratio_pct = (cur_v / tgt_v * 100.0) if tgt_v > 0 else 0.0
                with st.container(border=True):
                    g_col1, g_col2 = st.columns([3.5, 1.2])
                    with g_col1:
                        st.progress(
                            min(max(ratio_pct / 100.0, 0.0), 1.0),
                            text=f"**{label}** — {cur_v:,.1f} {unit} / {tgt_v:,.1f} {unit} ({ratio_pct:.1f}%)"
                        )
                    with g_col2:
                        diff = tgt_v - cur_v
                        if key == "나트륨":
                            badge_txt = f"여유 {int(diff):,}mg" if diff >= 0 else f"초과 +{int(-diff):,}mg"
                        else:
                            badge_txt = f"부족 {diff:.1f}{unit}" if diff > 0 else f"충족 (+{-diff:.1f}{unit})"
                        st.markdown(f"**상태:** {badge_txt}")

            prot_gap = round(tgt["단백질"] - total_intake["단백질"], 1)
            na_rem = round(tgt["나트륨"] - total_intake["나트륨"], 0)
            msg_parts = []
            if prot_gap > 0:
                msg_parts.append(f"단백질이 목표보다 **{prot_gap}g** 부족해요.")
            else:
                msg_parts.append("단백질 목표량을 충분히 채웠어요.")
            if na_rem >= 0:
                msg_parts.append(f"나트륨은 남은 한도 **{int(na_rem):,}mg** 이내로 유지해 주세요.")
            else:
                msg_parts.append(f"나트륨이 권장 상한을 **{int(-na_rem):,}mg** 초과했습니다! 저염 식단으로 조절이 필요합니다.")
            st.info("헬스케어 요약 점검: " + " ".join(msg_parts))

        with tab2:
            d_col1, d_col2 = st.columns(2)
            with d_col1:
                with st.container(border=True):
                    st.markdown("**[초과된 영양소 확인]**")
                    if excessive_list:
                        st.error(f"총 {len(excessive_list)}개 영양소가 권장 상한/허용치를 초과했습니다.")
                        st.dataframe(pd.DataFrame(excessive_list), use_container_width=True, hide_index=True)
                    else:
                        st.success("상한선을 초과한 영양소가 없습니다.")
            with d_col2:
                with st.container(border=True):
                    st.markdown("**[부족한 영양소 확인]**")
                    if deficient_list:
                        st.warning(f"총 {len(deficient_list)}개 영양소가 권장량 또는 최소섭취량보다 부족합니다.")
                        st.dataframe(pd.DataFrame(deficient_list), use_container_width=True, hide_index=True)
                    else:
                        st.success("모든 주요 영양소가 권장 기준 이상 채워졌습니다.")

        with tab3:
            st.dataframe(all_eval_df, use_container_width=True, hide_index=True)

    with st.container(border=True):
        st.markdown(
            "<div class='zone-amber'></div><div class='banner-amber'>4. 부족 영양소 맞춤 '다음 끼니' 추천</div>",
            unsafe_allow_html=True
        )
        with st.container(border=True):
            rec_head1, rec_head2, rec_head3 = st.columns([2.4, 1, 1])
            with rec_head2:
                next_target_meal = st.selectbox("추천 메뉴를 담을 끼니", ["저녁", "간식", "점심", "아침"], index=0)
            with rec_head3:
                rec_count = st.selectbox("추천 음식 표시 개수", [6, 9, 12, 18, 24], index=2)
            with rec_head1:
                already_logged = {item["식품명"] for item in st.session_state.meal_log}
                recs_df, is_low_budget, rem_dict = recommend_meals(
                    food_df, total_intake, profile_res, mode, next_target_meal, top_n=rec_count, logged_names=already_logged
                )
                prot_badge = f"+{rem_dict['남은단백질']:.1f}g 더 필요" if rem_dict["남은단백질"] > 0 else "목표 달성"
                st.markdown(
                    f"**남은 하루 영양소 여유분 ({next_target_meal} 추천 기준)**<br>"
                    f"칼로리 여유: 약 **{rem_dict['남은칼로리']:,.0f} kcal** &nbsp;|&nbsp; "
                    f"나트륨 여유: **{rem_dict['남은나트륨']:,.0f} mg** &nbsp;|&nbsp; "
                    f"단백질 보충: **{prot_badge}**",
                    unsafe_allow_html=True
                )
                if is_low_budget:
                    st.caption("남은 칼로리 여유가 적거나 나트륨 상한에 가까워 저염·저열량 중심 메뉴를 우선 추천합니다.")

        if recs_df.empty:
            st.caption("조건에 맞는 추천 후보가 없습니다.")
        else:
            cols_per_row = 3
            for row_start in range(0, len(recs_df), cols_per_row):
                rec_cols = st.columns(cols_per_row)
                chunk = recs_df.iloc[row_start:row_start + cols_per_row]
                for col_idx, (rec_idx, r_row) in enumerate(chunk.iterrows()):
                    with rec_cols[col_idx]:
                        with st.container(border=True):
                            st.markdown(
                                f"<div class='rec-item-card'></div>"
                                f"<b>추천 {rec_idx+1}. {r_row['표시명']} ({r_row['제공중량']}g)</b>",
                                unsafe_allow_html=True
                            )
                            render_dashed_line()
                            st.write(
                                f"열량 {r_row['메뉴_열량']:.0f}kcal | "
                                f"탄 {r_row['메뉴_탄수화물']:.1f}g | "
                                f"단 {r_row['메뉴_단백질']:.1f}g | "
                                f"지 {r_row['메뉴_지방']:.1f}g | "
                                f"나트륨 {r_row['메뉴_나트륨']:.0f}mg"
                            )
                            st.caption(r_row["추천사유"])
                            if st.button(f"+ {next_target_meal} 먹을 음식에 담기", key=f"rec_add_{rec_idx}", use_container_width=True):
                                orig_row = food_df[food_df["표시명"] == r_row["표시명"]].iloc[0]
                                st.session_state.meal_log.append(
                                    make_log_entry(orig_row, LABEL_PLANNED, next_target_meal, r_row["제공중량"])
                                )
                                st.rerun()

def is_streamlit_context():
    if os.environ.get("STREAMLIT_AUTO_RUN") == "1":
        return True
    try:
        if hasattr(st, "runtime") and st.runtime.exists():
            return True
    except Exception:
        pass
    for mod_name in (
        "streamlit.runtime.scriptrunner_utils.script_run_context",
        "streamlit.runtime.scriptrunner",
    ):
        try:
            mod = __import__(mod_name, fromlist=["get_script_run_ctx"])
            if mod.get_script_run_ctx() is not None:
                return True
        except Exception:
            pass
    return False

def is_port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0

def find_available_port(start_port=8501):
    for p in range(start_port, start_port + 50):
        if not is_port_open(p):
            return p
    return start_port

if is_streamlit_context():
    run_dashboard()
elif __name__ == "__main__":
    port = find_available_port(8501)
    env = os.environ.copy()
    env["STREAMLIT_AUTO_RUN"] = "1"
    subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", os.path.abspath(__file__),
            "--server.port", str(port),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false"
        ],
        env=env,
        stdin=subprocess.DEVNULL
    )
    for _ in range(40):
        if is_port_open(port):
            break
        time.sleep(0.5)
    url = f"http://localhost:{port}"
    print(f"스트림릿 실행 완료: {url}")
    webbrowser.open(url)