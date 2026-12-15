"""DuckDB 파일의 activity 테이블(load_db.py로 CSV에서 만든 것)을 대시보드가 읽는 activity.json으로 줄인다.

사용: python -I -X utf8 prep.py <activity.duckdb> <activity.json>
서버(serve.py)는 build()를 직접 불러 /activity.json으로 준다.

- DB는 읽기 전용으로 연다. 열은 전부 문자열이다(load_db.py가 all_varchar로 적재, 예전 CSV infer_schema=False 읽기와 같은 값).

- 날짜는 데이터 첫 해 1월 1일부터 센 day index다.
- 이용자: 출석·투표·신고 중 하나라도 한 고유 이용자(제외 플래그 행도 포함).
- 노출: 질문별 투표 수.
- 신고: event_type=report 이고 is_selected_reason=True 인 행.
- 질문: representative_question_id 단위. 문장·카테고리는 가장 많이 나온 값, 카테고리가 없으면 미분류.
  대표 질문 id가 없는 행(mapper 제외)은 질문·노출·신고에서 빼고 이용자 수에만 센다.
- 이전 문장(question_text_history): [대표 질문 id, 이전 문장, 신고 횟수, 고유 신고자 수] 목록(textHistory).
- 큰 배열은 gzip + base64로 담는다(day 순으로 정렬, day별 개수는 따로).
- 다시 세기(초 단위 시각부터)용 그날 안의 초(event_at은 KST 벽시계 시각): voteSec은 impDay·impQ 묶음 순서로(묶음 안은 초 순)
  impN개씩 이어 붙이고, repSec은 repUser·repQ와 같은 줄 순서다. 출석은 날짜만 있어 노출·신고에 쓰지 않는다.
- 최근 24시간 이용자용: activeLo·activeHi(voteLo·voteHi)는 activeUser(voteUser)와 같은 줄 순서로, 그 이용자의 그날 첫·마지막 이벤트 초다.
  출석은 날짜만 있어 그날 0시(0초)로 센다.
- 카테고리별 최근 24시간: cats(카테고리 이름, 정렬)와 catAct*(투표·신고)·catVote*(투표만) 배열. (day, 카테고리, 이용자) 줄마다
  그날 첫·마지막 이벤트 초(Lo·Hi)와 카테고리 번호(Cat)를 담는다. 카테고리는 질문의 대표 카테고리다.
- KPI 팝업의 8시간 칸용: activeShift·voteShift는 activeUser(voteUser)와 같은 줄 순서로, 그 이용자가 그날 이벤트를 낸 칸의 비트(칸 k = 그날 초 // shiftSeconds, 비트 1<<k).
  출석은 그날 0시라 0번 칸이다. 신고 칸은 repSec으로 센다.
- 194절 수정 효과 추적: load_db.py가 activity_old_text로 옮긴 이전 문장 행 중 rq가 questions에 있는 것만 지금 문장 배열과 같은 꼴로 담는다.
  oldImpDay·oldImpQ·oldImpN·oldVoteSec은 impDay·impQ·impN·voteSec, oldRepDay·oldRepUser·oldRepQ·oldRepSec은 repDay·repUser·repQ·repSec과 같다
  (신고 정의도 같다). 이용자 번호는 repUser와 같은 사전이고, 사전에 없는 이용자(이전 문장에만 신고한 이용자)는 그 뒤 번호
  (이용자 수부터, user_id 순)를 받는다. 그 이용자는 userGender에 없고, 200절: 성별은 oldUserGender(같은 순서, genders 번호, 그 이용자 이전 문장·더미 신고 행의
  첫 빈 값 아닌 gender)에 있다. 빈 값이면 pack이, genders에 없는 값이면 replace_strict가 멈춘다.
  203절: oldRepReason은 oldRepQ와 같은 줄 순서의 사유 번호(repReason과 같은 reasons 사전). 빈 사유나 reasons에 없는 사유면 멈춘다.
- 194절 문장 바뀐 시각: question_id마다 (activity ∪ activity_old_text)에서 문장별 첫 event_at을 구해 시간순(같으면 문장 순) 두 번째 문장부터의
  첫 시각. rq의 q 번호(chgQ)와 day index(chgDay)·그날 안의 초(chgSec)로 담는다(q·day·초 순, 같은 q·시각은 하나).
- 194절: activity_old_text가 없는 DB(그 테이블을 만들기 전의 load_db.py로 만든 것)는 이전 문장 행을 이미 지워 question_id마다 문장이 하나라
  이전 문장 이벤트도 문장 바뀐 시각도 0건이다.
- 197절 더미 질문: 문장이 DUMMY_PREFIX로 시작하는 행(activity·activity_old_text)은 추적 밖 모든 필드(questions·이용자·노출·신고·카테고리·
  textHistory 등)에서 뺀다. 더미 질문은 dummyQuestions([rq, 카테고리, 문장], questions와 같은 꼴, q 번호는 questions 뒤를 잇는다)로 따로 주고,
  더미의 지금 문장 이벤트는 이전 문장 이벤트와 함께 old* 배열(추적에만 쓰는 이벤트)에 담는다. 문장 바뀐 시각(chg*)에는 더미도 든다.
- 227절 A/B 실험(같은 기간에 수정 전 문장 A와 수정 후 문장 B가 함께 나옴): 이벤트마다 그 문장이 처음 나온 '문장 바뀜 번호'를 준다.
  0 = 그 question_id의 첫 문장, k(1부터) = 그 rq의 문장 바뀐 시각(chg*, 시각 순, 같은 시각은 하나) k번째에 처음 나온 문장.
  voteChg·repChg는 voteSec·repQ, oldVoteChg·oldRepChg는 oldVoteSec·oldRepQ와 같은 줄 순서다(uint8). 화면은 이 번호로 실험 시작 뒤 이벤트를
  A(시작 전에 처음 나온 문장)·B(시작 이후에 처음 나온 문장)로 나눈다. 문장 바뀐 시각은 문장별 첫 시각이라 A가 시작 뒤에도 나와도 'B가 처음 나온 시각'이다.
"""

import argparse
import base64
import gzip
import json
import os
import sys
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import polars as pl

NO_CATEGORY = "미분류"
SHIFT_S = 8 * 3600  # KPI 팝업 8시간 칸 길이(초, 사용자 결정)
GENDER_NAMES = {"F": "여성", "M": "남성"}
EVENT_AT_FORMAT = "%Y-%m-%d %H:%M:%S"
ACTIVITY_COLS = "event_type, event_at, user_id, gender, representative_question_id, question_text, category, reason, is_selected_reason, question_id, is_excluded_reporter"  # 227절: question_id + 공통 제외 플래그
ACTIVITY_SQL = f"SELECT {ACTIVITY_COLS} FROM activity"
# 194절: 이전 문장 행(load_db.py가 activity에서 옮긴 것)과 그 테이블이 있는지
OLD_TABLE = "activity_old_text"
OLD_SQL = f"SELECT {ACTIVITY_COLS} FROM {OLD_TABLE}"
TEN_SCHOOL_USERS_PATH = Path(__file__).with_name("ten_school_users.json")
CORRECTED_START_AT = "2023-05-04 00:00:00"
HAS_OLD_SQL = f"SELECT count(*) FROM duckdb_tables() WHERE schema_name = 'main' AND table_name = '{OLD_TABLE}'"
# 194절: question_id마다 문장별 첫 시각, 시간순(같으면 문장 순, load_db.py CHECK_SQL과 같은 순서) 두 번째 문장부터. n_rq는 question_id의 rq 개수(1이어야 한다)
CHANGE_SQL = f"""
WITH t AS (SELECT question_id, representative_question_id AS rq, question_text, event_at FROM activity
           UNION ALL SELECT question_id, representative_question_id, question_text, event_at FROM {OLD_TABLE}),
f AS (SELECT question_id, question_text, min(event_at) AS at FROM t WHERE question_id IS NOT NULL AND question_text IS NOT NULL GROUP BY ALL),
r AS (SELECT question_id, any_value(rq) AS rq, count(DISTINCT rq) AS n_rq FROM t WHERE question_id IS NOT NULL GROUP BY question_id)
SELECT r.rq, f.at, r.n_rq FROM f JOIN r USING (question_id)
QUALIFY row_number() OVER (PARTITION BY f.question_id ORDER BY f.at, f.question_text) > 1
"""
# 227절: (question_id, 문장)마다 그 문장이 처음 나온 문장 바뀜 번호. CHANGE_SQL과 같은 순서로 question_id의 첫 문장은 0,
# 나머지는 그 rq의 바뀐 시각(같은 시각은 하나) 중 몇 번째인지(1부터). {source}는 activity(와 OLD_TABLE)의 (question_id, rq, 문장, 시각)
TEXT_CHG_SQL = """
WITH t AS ({source}),
f AS (SELECT question_id, question_text, min(event_at) AS first_at FROM t WHERE question_id IS NOT NULL AND question_text IS NOT NULL GROUP BY ALL),
r AS (SELECT question_id, any_value(rq) AS rq FROM t WHERE question_id IS NOT NULL GROUP BY question_id),
n AS (SELECT f.*, r.rq, row_number() OVER (PARTITION BY f.question_id ORDER BY f.first_at, f.question_text) AS i FROM f JOIN r USING (question_id)),
k AS (SELECT rq, first_at, row_number() OVER (PARTITION BY rq ORDER BY first_at) AS k FROM (SELECT DISTINCT rq, first_at FROM n WHERE i > 1))
SELECT n.question_id, n.question_text AS text, CAST(CASE WHEN n.i = 1 THEN 0 ELSE k.k END AS INTEGER) AS chg FROM n LEFT JOIN k ON n.rq = k.rq AND n.first_at = k.first_at
"""
TEXT_SOURCE = "SELECT question_id, representative_question_id AS rq, question_text, event_at FROM {table}"
# 197절: 더미 질문 문장 접두(이 문장의 행은 추적 밖 집계에서 뺀다)
DUMMY_PREFIX = "[더미]"
# 197절: 더미 이전 문장은 '이전 문장 줄'에서 뺀다(접두는 ? 인자)
HISTORY_SQL = """SELECT representative_question_id, question_text, reports, reporters FROM question_text_history
WHERE representative_question_id IS NOT NULL AND NOT starts_with(question_text, ?) ORDER BY ALL"""
EMPTY_GENDER = "빈 값"
# 시각(at) → 날짜와 그날 안의 초. 194절: 이전 문장 행·문장 바뀐 시각도 같은 식으로 센다
CLOCK = (pl.col("at").dt.date().alias("date"), (pl.col("at") - pl.col("at").dt.truncate("1d")).dt.total_seconds().alias("sec"))
# build 결과(activity.json) 값의 종류: 숫자, 묶은 배열(문자열), 이름 목록, day별 개수, 질문 줄, 이전 문장 줄(진행보고 84절 감사 13번)
Activity = dict[str, int | str | list[str] | list[int] | list[tuple[str, str, str]] | list[tuple[str, str, int, int]]]


def pack(s: pl.Series, dtype: type) -> str:
    if s.null_count():
        raise ValueError(f"{s.name}: 빈 값 {s.null_count()}개")
    # 형식 범위를 넘는 값(예: 이유·카테고리 256개 이상을 uint8로)이 조용히 돌아 감기지 않게 멈춘다(진행보고 84절 감사 11번)
    info = np.iinfo(dtype)
    if not s.is_between(info.min, info.max).all():
        raise ValueError(f"{s.name}: 값 {s.min()}~{s.max()}가 {info.dtype}({info.min}~{info.max}) 범위를 넘음")
    return base64.b64encode(gzip.compress(s.to_numpy().astype(dtype).tobytes())).decode()


def per_day(days: pl.Series, n_days: int) -> list[int]:
    return np.bincount(days.to_numpy(), minlength=n_days).tolist()


def events(table: pl.DataFrame) -> pl.DataFrame:
    """ACTIVITY_COLS 열의 표 → 이벤트 표(194절: activity와 activity_old_text가 같이 쓴다)."""
    return table.lazy().select(
        pl.col("event_type"),
        pl.col("event_at").str.to_datetime(EVENT_AT_FORMAT).alias("at"),
        pl.col("user_id").cast(pl.Int64),
        pl.col("gender"),
        # mapper 제외 행(대표 질문 id 없음, 문장이 'vote' 같은 자리표시)은 질문·노출·신고 집계에서 뺀다.
        # 이용자·투표 이용자에는 그대로 센다(사용자 결정)
        pl.col("representative_question_id").alias("rq"),
        pl.col("question_text").alias("text"),
        pl.col("category").fill_null(NO_CATEGORY).alias("cat"),
        pl.col("reason"),
        (pl.col("is_selected_reason") == "True").alias("selected"),
        pl.col("question_id"),  # 227절: 문장 바뀜 번호(chg)를 붙일 때만 쓴다
    ).with_columns(*CLOCK).collect()


def day_of(year: int) -> pl.Expr:
    """date 열 → 데이터 첫 해 1월 1일부터 센 day index."""
    return (pl.col("date") - pl.lit(date(year, 1, 1))).dt.total_days().cast(pl.Int32).alias("day")


def build(db_path: str, mode: str = "corrected") -> Activity:
    if mode not in ("corrected", "raw"):
        raise ValueError(f"mode는 'corrected' 또는 'raw'여야 합니다: {mode!r}")
    with duckdb.connect(db_path, read_only=True) as con:
        table = con.sql(ACTIVITY_SQL).pl()
        # 수집 도중 바뀐 이전 문장(load_db.py가 activity에서 뺀 것): 상세 카드에 줄로만 보인다
        history = con.execute(HISTORY_SQL, [DUMMY_PREFIX]).fetchall()
        # 194절: activity_old_text가 없는 DB는 이전 문장 행을 이미 지운 DB라 이전 문장 이벤트·문장 바뀐 시각이 0건인 정상 상태다(폴백 아님).
        # 없는 테이블을 SELECT하면 오류라 duckdb_tables()로 먼저 본다
        has_old = con.sql(HAS_OLD_SQL).fetchall()[0][0] > 0
        old_table = con.sql(OLD_SQL).pl() if has_old else table.clear()
        changes = con.sql(CHANGE_SQL).pl() if has_old else pl.DataFrame(schema={"rq": pl.String, "at": pl.String, "n_rq": pl.Int64})
        # 227절: 이전 문장 테이블이 없으면 question_id마다 문장이 하나라 모두 0번이다(activity만 본다)
        sources = ["activity", *([OLD_TABLE] if has_old else [])]
        text_chg = con.sql(TEXT_CHG_SQL.format(source=" UNION ALL ".join(TEXT_SOURCE.format(table=t) for t in sources))).pl()
    # 197절: 더미 문장 행은 지금 문장 집계에서 빼고 추적 이벤트(old*)와 dummyQuestions로만 보낸다
    dummy = pl.col("question_text").str.starts_with(DUMMY_PREFIX).fill_null(False)
    dummy_table = table.filter(dummy)
    real_table = table.filter(~dummy)
    if mode == "corrected":
        # 10개 표본 학교 동일 모수 + 공통 제외 유저(is_excluded_reporter=False) + EDA 공식 시작일(2023-05-04~) 적용
        if TEN_SCHOOL_USERS_PATH.exists():
            school_uids = [str(u) for u in json.loads(TEN_SCHOOL_USERS_PATH.read_text(encoding="utf-8"))]
        else:
            school_uids = real_table.filter(pl.col("event_type") == "vote")["user_id"].unique().to_list()
        real_table = real_table.filter(
            pl.col("user_id").is_in(school_uids)
            & (pl.col("is_excluded_reporter") == "False")
            & (pl.col("event_at") >= CORRECTED_START_AT)
        )
    # 227절: 이벤트마다 문장 바뀜 번호(chg). left join은 왼쪽 줄 순서를 지켜 기존 배열 순서가 그대로다
    raw = events(real_table).join(text_chg, on=["question_id", "text"], how="left", maintain_order="left")
    # 185절: 시각이 빈 행은 날짜·초를 셀 수 없다. 조용히 빠지지 않게 몇 행인지 밝히고 멈춘다
    if missing_at := raw["at"].null_count():
        raise ValueError(f"event_at이 빈 행 {missing_at}개(행 {raw.height}개 중): 시각 없는 이벤트는 날짜를 셀 수 없다")
    first_date = raw["date"].min()
    # 빈 DB(또는 시각이 전부 빈 값)면 .year에서 알 수 없는 AttributeError 대신 분명히 멈춘다(진행보고 84절 감사 4번)
    if first_date is None:
        raise ValueError(f"activity 테이블에 날짜가 있는 행이 없음(행 {raw.height}개): 대시보드를 만들 데이터가 없다")
    year = first_date.year
    df = raw.with_columns(
        day_of(year),
        (pl.col("user_id").rank("dense") - 1).cast(pl.UInt32).alias("u"),
    )
    n_days = int(df["day"].max()) + 1

    users = df.group_by("u").agg(pl.col("gender").drop_nulls().first()).sort("u")
    # 성별이 없거나 모르는 값인 이용자는 KeyError·빈 값 오류 대신 몇 명·어떤 값인지 밝히고 멈춘다(진행보고 84절 감사 4번, 사용자 결정)
    bad = users.filter(pl.col("gender").is_null() | ~pl.col("gender").is_in(list(GENDER_NAMES)))["gender"]
    if bad.len():
        values = ", ".join(bad.fill_null(EMPTY_GENDER).unique().sort().to_list())
        raise ValueError(f"성별이 없거나 {'·'.join(GENDER_NAMES)}이 아닌 이용자 {bad.len()}명(값: {values})")
    genders = sorted(users["gender"].drop_nulls().unique().to_list())
    questions = (
        df.filter(pl.col("rq").is_not_null())
        .group_by("rq")
        .agg(pl.col("text").mode().sort().first(), pl.col("cat").mode().sort().first())
        .sort("rq")
        .with_row_index("q")
    )
    df = df.join(questions.select("rq", "q"), on="rq", how="left")

    span = (pl.col("sec").min().alias("lo"), pl.col("sec").max().alias("hi"))
    shift = (2 ** (pl.col("sec") // SHIFT_S)).unique().sum().alias("shift")  # 이벤트를 낸 8시간 칸들의 비트 합
    active = df.group_by("day", "u").agg(*span, shift).sort("day", "u")
    vote = df.filter(pl.col("event_type") == "vote").group_by("day", "u").agg(*span, shift).sort("day", "u")
    votes = df.filter((pl.col("event_type") == "vote") & pl.col("q").is_not_null()).sort("day", "q", "sec")
    imp = votes.group_by("day", "q").len().sort("day", "q")
    rep = df.filter((pl.col("event_type") == "report") & pl.col("selected") & pl.col("q").is_not_null()).sort("day", "u")
    # 185절: 고른 신고 사유가 빈 행은 사유 번호를 줄 수 없다(sorted가 None과 문자열 비교로 멈추기 전에 몇 행인지 밝힌다)
    if missing_reason := rep["reason"].null_count():
        raise ValueError(f"is_selected_reason=True인 신고 중 reason이 빈 행 {missing_reason}개")
    reasons = sorted(rep["reason"].unique().to_list())
    rep = rep.with_columns(pl.col("reason").replace_strict(reasons, list(range(len(reasons)))).alias("r"))
    # 카테고리별 최근 24시간: 질문의 대표 카테고리(questions.cat)로 투표·신고 이벤트를 나눈다(출석은 질문이 없어 빠진다)
    cats = sorted(questions["cat"].unique().to_list())
    qcat = questions.select("q", pl.col("cat").replace_strict(cats, list(range(len(cats)))).alias("c"))
    qev = df.filter(pl.col("event_type").is_in(["vote", "report"]) & pl.col("q").is_not_null()).join(qcat, on="q")
    cat_act = qev.group_by("day", "c", "u").agg(*span).sort("day", "c", "u")
    cat_vote = qev.filter(pl.col("event_type") == "vote").group_by("day", "c", "u").agg(*span).sort("day", "c", "u")
    # 197절: 더미 질문(지금 문장의 rq별 대표 문장·카테고리는 questions와 같은 규칙). q 번호는 questions 뒤를 잇는다
    dummy_raw = events(dummy_table)
    dummy_questions = (
        dummy_raw.filter(pl.col("rq").is_not_null())
        .group_by("rq")
        .agg(pl.col("text").mode().sort().first(), pl.col("cat").mode().sort().first())
        .sort("rq")
        .with_row_index("q", offset=questions.height)
    )
    # 한 rq에 더미 문장과 보통 문장이 섞이면 같은 key가 두 번 생겨 어느 쪽인지 정할 수 없다
    if mixed := dummy_questions.join(questions, on="rq").height:
        raise ValueError(f"더미 문장과 보통 문장이 함께 있는 rq {mixed}개: 더미 질문은 새 rq여야 한다")
    all_q = pl.concat([questions.select("rq", "q"), dummy_questions.select("rq", "q")])
    # 194절: 이전 문장 이벤트(rq가 questions에 있는 것만, inner join). 투표·신고 정의와 정렬은 지금 문장 배열과 같다.
    # 197절: 더미의 지금 문장 이벤트도 여기에 담고, rq는 더미 질문까지 본다
    old = events(pl.concat([old_table, dummy_table])).with_columns(day_of(year)).join(all_q, on="rq").join(text_chg, on=["question_id", "text"], how="left", maintain_order="left")  # 227절: chg
    old_votes = old.filter(pl.col("event_type") == "vote").sort("day", "q", "sec")
    old_imp = old_votes.group_by("day", "q").len().sort("day", "q")
    old_rep = old.filter((pl.col("event_type") == "report") & pl.col("selected"))
    # 194절: 이용자 번호는 repUser 사전 그대로, 사전에 없는 이용자는 이용자 수부터 user_id 순으로 이어 붙인다(기존 번호가 user_id 순 dense rank라서)
    known = df.select("user_id", "u").unique()
    # 200절: 사전 밖 이용자의 성별도 함께 모은다(users와 같이 첫 빈 값 아닌 값)
    extra = (
        old_rep.join(known, on="user_id", how="anti").group_by("user_id").agg(pl.col("gender").drop_nulls().first())
        .sort("user_id").with_row_index("u", offset=users.height)
    )
    old_rep = old_rep.join(pl.concat([known, extra.select("user_id", "u")]), on="user_id").sort("day", "u")
    # 203절: 이전 문장·더미 신고의 사유 번호(repReason과 같은 reasons 사전). 빈 사유나 사전에 없는 사유는 번호를 줄 수 없어 멈춘다
    if missing_old_reason := old_rep["reason"].null_count():
        raise ValueError(f"이전 문장·더미 신고 중 reason이 빈 행 {missing_old_reason}개")
    if unknown := sorted(set(old_rep["reason"].unique().to_list()) - set(reasons)):
        raise ValueError(f"이전 문장·더미 신고 사유 {unknown}가 지금 문장 신고 사유(reasons)에 없다")
    # 194절: 문장 바뀐 시각. 한 question_id가 rq 둘 이상에 걸치면 어느 rq의 바뀜인지 정할 수 없어 멈춘다
    if split := changes.filter(pl.col("n_rq") > 1).height:
        raise ValueError(f"rq가 둘 이상인 question_id의 문장 바뀜 {split}개: 어느 rq의 바뀐 시각인지 정할 수 없다")
    chg = (
        changes.lazy().select("rq", pl.col("at").str.to_datetime(EVENT_AT_FORMAT)).with_columns(*CLOCK).with_columns(day_of(year))
        .join(all_q.lazy(), on="rq").unique(["q", "day", "sec"]).sort("q", "day", "sec").collect()  # 197절: 더미 질문의 바뀐 시각도
    )

    return {
        "year": year,
        "first": int(df["day"].min()),
        "last": n_days - 1,
        "genders": [GENDER_NAMES[g] for g in genders],
        "userGender": pack(users["gender"].replace_strict(genders, list(range(len(genders)))), np.uint8),
        "questions": questions.select("rq", "cat", "text").rows(),
        "reasons": reasons,
        "activeDay": per_day(active["day"], n_days),
        "activeUser": pack(active["u"], np.uint32),
        "activeLo": pack(active["lo"], np.uint32),
        "activeHi": pack(active["hi"], np.uint32),
        "voteDay": per_day(vote["day"], n_days),
        "voteUser": pack(vote["u"], np.uint32),
        "voteLo": pack(vote["lo"], np.uint32),
        "voteHi": pack(vote["hi"], np.uint32),
        "shiftSeconds": SHIFT_S,
        "activeShift": pack(active["shift"], np.uint8),
        "voteShift": pack(vote["shift"], np.uint8),
        "impDay": pack(imp["day"], np.uint16),
        "impQ": pack(imp["q"], np.uint32),
        "impN": pack(imp["len"], np.uint32),
        "voteSec": pack(votes["sec"], np.uint32),
        "repDay": per_day(rep["day"], n_days),
        "repUser": pack(rep["u"], np.uint32),
        "repQ": pack(rep["q"], np.uint32),
        "repReason": pack(rep["r"], np.uint8),
        "repSec": pack(rep["sec"], np.uint32),
        "cats": cats,
        "catActDay": per_day(cat_act["day"], n_days),
        "catActUser": pack(cat_act["u"], np.uint32),
        "catActCat": pack(cat_act["c"], np.uint8),
        "catActLo": pack(cat_act["lo"], np.uint32),
        "catActHi": pack(cat_act["hi"], np.uint32),
        "catVoteDay": per_day(cat_vote["day"], n_days),
        "catVoteUser": pack(cat_vote["u"], np.uint32),
        "catVoteCat": pack(cat_vote["c"], np.uint8),
        "catVoteLo": pack(cat_vote["lo"], np.uint32),
        "catVoteHi": pack(cat_vote["hi"], np.uint32),
        "textHistory": history,
        "oldImpDay": pack(old_imp["day"], np.uint16),
        "oldImpQ": pack(old_imp["q"], np.uint32),
        "oldImpN": pack(old_imp["len"], np.uint32),
        "oldVoteSec": pack(old_votes["sec"], np.uint32),
        "oldRepDay": per_day(old_rep["day"], n_days),
        "oldRepUser": pack(old_rep["u"], np.uint32),
        "oldRepQ": pack(old_rep["q"], np.uint32),
        "oldRepSec": pack(old_rep["sec"], np.uint32),
        "oldRepReason": pack(old_rep["reason"].replace_strict(reasons, list(range(len(reasons)))), np.uint8),  # 203절
        "chgQ": pack(chg["q"], np.uint32),
        "chgDay": pack(chg["day"], np.uint16),
        "chgSec": pack(chg["sec"], np.uint32),
        "dummyQuestions": dummy_questions.select("rq", "cat", "text").rows(),  # 197절
        "oldUserGender": pack(extra["gender"].replace_strict(genders, list(range(len(genders)))), np.uint8),  # 200절
        "voteChg": pack(votes["chg"], np.uint8),  # 227절
        "repChg": pack(rep["chg"], np.uint8),
        "oldVoteChg": pack(old_votes["chg"], np.uint8),
        "oldRepChg": pack(old_rep["chg"], np.uint8),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DuckDB → 대시보드 activity.json 생성")
    parser.add_argument("db")
    parser.add_argument("out")
    parser.add_argument("--mode", choices=["corrected", "raw"], default="corrected")
    args = parser.parse_args()
    out = build(args.db, mode=args.mode)
    # 185절: 임시 파일에 다 쓴 뒤 바꿔 끼운다(쓰다 끊겨도 activity.json이 반쯤 쓰인 채 남지 않는다)
    tmp = f"{args.out}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, args.out)
    print(f"[{args.mode}] questions", len(out["questions"]), "days", out["first"], out["last"])
