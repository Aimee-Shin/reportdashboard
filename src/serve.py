"""신고현황 대시보드를 로컬에서만 띄우는 서버.

사용: python -X utf8 serve.py <activity.duckdb> <신고현황-대시보드.html> [--no-open] [--port N] [--env 경로] [--settings 경로] [--tracking 경로]
(-I는 쓰지 않는다: 같은 폴더의 prep.py를 불러야 한다)

- 주소·포트는 같은 폴더 server.json 한 곳에서 정한다(대시보드 data 연결 화면도 같은 파일을 읽는다).
  --port는 검사용: 사용자가 server.json 포트에 켜 둔 서버와 부딪치지 않게 다른 포트로 띄운다.
- 서버가 뜨면 기본 브라우저로 대시보드를 연다. --no-open이면 열지 않는다(검사용).
- 그 포트에 이 대시보드 서버가 이미 떠 있으면(GET /가 지금 HTML 파일과 같은 내용을 주면) 새로 띄우지 않고 브라우저만 연다.
  서버는 띄울 때 읽은 HTML 사본을 주므로, 예전 HTML로 떠 있는 서버나 다른 것이 그 포트를 쓰고 있으면 예외로 멈춘다.
- LLM 키는 --env 파일(없으면 HTML과 같은 폴더의 .env)에서 매 요청마다 읽는다. 키 이름·모델 ID는 llm.json 한 곳.
- GET /              빌드한 대시보드 HTML(서버를 띄울 때 읽은 사본)
- GET /activity.json prep.build(DB) 결과. DB 파일 수정 시각이 같으면 캐시, 바뀌면 다시 계산(새로고침만으로 새 데이터).
                     CORS 헤더를 주지 않아 이 서버가 준 페이지(같은 출처)만 읽는다. HTML을 파일(file://)로 열고 '연결'을 누르면
                     데이터를 받지 않고 이 서버 주소로 화면을 옮긴다(Origin null을 허용하면 아무 사이트나 sandbox iframe으로 읽는다).
- GET /llm           어느 LLM에 키가 있는지만 {"enabled": {공급자: bool}}. 키 값은 돌려주지 않는다.
- POST /env          {"text": .env 내용} → 4개 키 이름만 골라 .env 파일에 합쳐 쓴다(새 파일에 든 키만 덮어씀). 응답은 /llm과 같다.
- POST /env/delete   {} → .env 파일(--env 경로)을 Windows 휴지통으로 보낸다(없으면 400). 남은 .env.tmp가 있으면 그것도(185절). 응답은 /llm과 같다.
- POST /suggest      {provider, n, text, cat, reasons, gender} → {"suggestions": [문장…]}. 실패는 {"error": 한국어 원인}.
- GET /settings      {"saveDir": 폴더 | null}. 저장 폴더 경로를 주는 유일한 응답(--settings 파일, 없으면 HTML과 같은 폴더의 settings.json).
- POST /settings     {"saveDir": 폴더} → 있는 폴더의 전체 경로여야 한다(아니면 400). 설정 파일을 통째로 바꿔 쓰고 GET /settings와 같은 응답.
- POST /save-csv     {"day": "YYYY-MM-DD", "text": CSV(BOM 포함)} → 저장 폴더에 신고-조치-{day}.csv(있으면 " (2)"…)를 새로 만들어 그대로 쓴다.
                     229절: 선택 키 "ab"(true|false, 없으면 false). true면 실험 종료 결과 CSV라 이름이 신고-조치-실험결과-{day}.csv다(아니면 400).
                     파일 이름은 서버가 만든다. 응답은 {"saved": true}뿐(경로·이름 없음). 폴더를 안 정했거나 없어졌으면 409.
- 194절 수정 효과 추적(--tracking 파일, 없으면 HTML과 같은 폴더의 tracking.json. 파일이 없으면 빈 목록, 깨졌으면 409):
- GET /tracking      {"items": [{"rq", "at", "before", "after", "state", "endedAt"(끝났을 때만)}…](rq 순서),
                      "limit": {"impressions", "reportRate", "earlyImpressions"}(196절: server.json의 trackImpressions·trackReportRate, 204절: ·trackEarlyImpressions)}.
                     196절 state: "추적 중" | "끝남" | "다시 조치". 194절 파일의 state 없는 항목은 "추적 중"으로 읽는다.
- POST /tracking     {"rq", "at": "YYYY-MM-DD HH:MM:SS", "before", "after"}(네 값 모두 빈 문자열 아님, 다른 키는 400) → 같은 rq는 바꾸고 없으면 더한다(196절: state "추적 중"). 응답은 GET /tracking과 같다.
- POST /tracking/state {"rq", "state": "끝남" | "다시 조치", "endedAt": "YYYY-MM-DD HH:MM:SS"} → 196절: "추적 중"인 그 rq를 끝낸다(없거나 이미 끝났으면 400). 응답은 GET /tracking과 같다.
- POST /tracking/delete {"rq"} → 그 rq를 지운다(없으면 그대로). 응답은 GET /tracking과 같다. 쓰기 실패는 409.
- 208절: 항목에는 선택 키 reflectedAt(올린 반영 시각)·confirmedAt(추적 종료 확인 시각, "끝남"만)이 있을 수 있다(둘 다 "YYYY-MM-DD HH:MM:SS" KST).
  POST /tracking으로 다시 시작하면 둘 다 없어진다(항목을 새로 쓴다).
- POST /tracking/reflect → 208절·227절: 반영 자료에서 (ID, 선택 반영 시각)을 뽑아 같은 rq 항목에 쓴다. 본문은 셋 중 하나(다른 키는 400):
                     {"text": CSV}(208절 본문, CSV로 읽는다) | {"kind" 또는 "name", "text": 글자}(csv·json·txt) | {"kind" 또는 "name", "base64": xlsx 바이트}.
                     kind는 csv|json|txt|xlsx, name은 파일 이름(확장자로 kind를 정한다, 대소문자 무관).
                     반영 시각은 YYYY-MM-DD HH:MM:SS 또는 YYYY-MM-DD(그날 00:00:00). 시각이 없거나 빈 칸인 ID는 reflectedAt을 지워 자동 찾기로 둔다.
                     - csv: 머리 줄 'ID,반영 시각' 또는 'ID'(UTF-8, BOM 허용). txt: 머리 줄 없이 한 줄에 'ID' 또는 'ID<탭이나 쉼표>시각'.
                     - json: [{"ID": "...", "반영 시각": "..."(선택)}…] 또는 ["ID"…]. 값은 글자.
                     - xlsx: 첫 시트 값만(공유 문자열·인라인 글자·숫자, 수식·서식 무시). 첫 행은 csv와 같은 머리. 시각 칸이 숫자면 엑셀 일련번호
                       (1900 날짜 체계, 1899-12-30 + 일수, 소수는 하루 안 시각, 초로 반올림)로 바꾼다.
                     같은 ID가 또 나오면 뒤 것. 형식이 틀리면 위치(N번째 줄 | N번째 항목 | N행)와 함께 400.
                     응답은 GET /tracking + "saved"(시각을 저장한 ID 수)·"auto"(시각 없이 자동 찾기로 둔 ID 수)·"skipped"(추적 기록에 없는 ID 수).
- POST /tracking/confirm {"rq"} → 208절: "끝남"이고 아직 확인하지 않은 rq에 confirmedAt(서버 KST 지금)을 남긴다(아니면 400). 응답은 GET /tracking과 같다.
- 196절: server.json의 trackImpressions(1 이상 정수)·trackReportRate(0 초과 1 이하 수)가 없거나 맞지 않으면 시작할 때 예외로 멈춘다.
  204절: trackEarlyImpressions(1 이상 trackImpressions 이하 정수)도 같다.
- 227절 A/B 실험: server.json의 abControlRatio·abSevereShare·abAlpha(0 초과 1 미만 수), abMaxConcurrent(1 이상 정수, 229절: 그룹별 목표 노출 abTargetImpressions와 실험 기간 abMaxDays는 뺐다. 실험 기간은 화면 통계 기간 단위를 따른다),
  abSevereReason(빈 칸 아닌 글자)도 같다. limit에 "ab": {"controlRatio", "maxConcurrent", "severeReason", "severeShare", "alpha"}로 싣는다.
  - POST /tracking 본문에 선택 키 "ab"(true|false, 없으면 false)를 받는다. 항목에는 늘 "ab"가 있고, ab 항목은 서버가 만든 실험 ID "abId"(AB-{rq}-{at의 YYYYMMDD})도 있다.
    ab가 true면 '실험 중'으로 시작하고, 이미 '실험 중'인 ab 항목(같은 rq는 빼고)이 abMaxConcurrent개 이상이면 409.
  - ab 항목 state: "실험 중" | "효과 있음" | "다시 검토". /tracking/state는 ab 항목에 "효과 있음"·"다시 검토"만 받고, 선택 키 "reason"(빈 칸 아닌 글자,
    예: 유의하게 높음, 차이 없음, 조기 중단, 표본 부족)을 같이 저장한다. ab가 아닌 항목에 reason을 보내면 400.
    229절: 선택 키 "abDays"(판정에 쓴 일 수, 1 이상 정수)도 같이 저장한다. ab가 아닌 항목이나 맞지 않는 값이면 400. 파일에서는 끝난 ab 항목만 가질 수 있다.
  - ab 필드가 없는 파일 항목(227절 전 기록)은 ab=false로 읽는다.
- 보안: 127.0.0.1에만 붙는다. 모든 요청은 Host 헤더가 이 서버 주소(호스트:포트)여야 한다(아니면 403, DNS rebinding 막기). POST는 Content-Type application/json만(다른 사이트의 몰래 보내기는 preflight에 걸린다),
  Origin은 이 서버 주소만 허용하고 null(file://·sandbox iframe)과 다른 출처는 403. OPTIONS(preflight)도 같은 규칙.
  null을 막는 까닭: 아무 웹사이트나 sandbox iframe으로 Origin을 null로 만들어 사용자 키로 호출하거나 .env를 덮어쓸 수 있다.
  185절: POST·OPTIONS·GET /llm·/settings·/activity.json(194절: ·/tracking)은 이 PC(loopback)에서 온 요청만 받는다(아니면 403).
- 그 밖의 경로는 404
"""

import argparse
import base64
import csv
import ctypes
import io
import ipaddress
import itertools
import json
import os
import re
import shutil
import threading
import urllib.error
import urllib.request
import webbrowser
import zipfile
from ctypes import wintypes
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from xml.etree import ElementTree

import importlib
import prep

def _optional_import(name: str):
    try:
        return importlib.import_module(name)
    except ImportError:
        return None

anthropic = _optional_import("anthropic")
grpc = _optional_import("grpc")
httpx2 = _optional_import("httpx2")
openai = _optional_import("openai")
pydantic = _optional_import("pydantic")
genai = _optional_import("google.genai")
genai_errors = _optional_import("google.genai.errors")
genai_types = _optional_import("google.genai.types")
_xai_sdk = _optional_import("xai_sdk")
_xai_chat = _optional_import("xai_sdk.chat")
XaiClient = getattr(_xai_sdk, "Client", None)
xai_user = getattr(_xai_chat, "user", None)

SERVER = json.loads(Path(__file__).with_name("server.json").read_text(encoding="utf-8"))
LLM = json.loads(Path(__file__).with_name("llm.json").read_text(encoding="utf-8"))
HOST: str = SERVER["host"]
PORT: int = SERVER["port"]
PROVIDERS: dict[str, dict[str, str]] = LLM["providers"]
KEY_NAMES = {p["env"] for p in PROVIDERS.values()}
SUGGEST_MIN: int = LLM["suggest"]["min"]
SUGGEST_MAX: int = LLM["suggest"]["max"]
MAX_TOKENS: int = LLM["maxTokens"]
JSON_TYPE = "application/json"
ENV_FILE_NAME = ".env"
ENV_ENCODING = "utf-8-sig"
SETTINGS_FILE_NAME = "settings.json"
# 194절: 수정 효과 추적 기록. 항목은 정확히 이 네 키, at은 화면이 보낸 KST 시각
TRACKING_FILE_NAME = "tracking.json"
TRACKING_KEYS = frozenset({"rq", "at", "before", "after"})
TRACKING_AT_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_LENGTH = len("YYYY-MM-DD")  # 227절: 시각 앞 날짜 부분 길이
# 196절: 추적 상태. 끝난 항목(끝남·다시 조치)만 끝난 시각 endedAt(화면이 보낸 KST)을 가진다
TRACK_ON, TRACK_DONE, TRACK_REDO = "추적 중", "끝남", "다시 조치"
TRACK_ENDED = frozenset({TRACK_DONE, TRACK_REDO})
# 227절: A/B 실험 항목의 상태와 실험 ID(AB-{rq}-{at의 YYYYMMDD}), 끝난 실험의 선택 키 reason
AB_ON, AB_DONE, AB_REDO = "실험 중", "효과 있음", "다시 검토"
AB_ENDED = frozenset({AB_DONE, AB_REDO})
AB_ID_KEY, AB_REASON_KEY, AB_KEY = "abId", "reason", "ab"
AB_DAYS_KEY = "abDays"  # 229절(사용자 "종료를 누른 때의 통계 기간 단위로 고정"): 끝난 실험의 판정 일 수
AB_NOTE_KEY = "abNote"  # 229절(사용자 "실험 종료 사유를 기입할 수 있는 칸"): 끝난 실험의 종료 사유
TRACKING_ON_KEYS = TRACKING_KEYS | {"state"}
TRACKING_ENDED_KEYS = TRACKING_ON_KEYS | {"endedAt"}
TRACKING_STATE_BODY = frozenset({"rq", "state", "endedAt"})
# 208절: 항목의 선택 키. reflectedAt: 올린 반영 시각, confirmedAt: 추적 종료(끝남)를 확인한 시각(서버 KST)
TRACKING_OPTIONAL = frozenset({"reflectedAt", "confirmedAt"})
REFLECT_HEADER = ["ID", "반영 시각"]
# 227절: 반영 자료 종류(kind)와 그 본문 키. xlsx만 바이트라 base64로 받는다
REFLECT_KINDS = {"csv": "text", "json": "text", "txt": "text", "xlsx": "base64"}
REFLECT_NAME_KEYS = frozenset({"kind", "name"})
TXT_SEPARATOR = re.compile(r"[\t,]")
# 227절: xlsx(SpreadsheetML) 읽기. 엑셀 1900 날짜 체계의 일련번호 0일(1900-02-29 버그를 따라 1899-12-30)
XLSX_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
XLSX_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
XLSX_PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
XLSX_TEXT = ".//m:t"  # 칸·공유 문자열 안 글자 조각(서식 조각 포함)
XLSX_CELL_REF = re.compile(r"([A-Z]+)([0-9]+)")
XLSX_COLUMNS = ("A", "B")  # 227절: 읽는 칸(ID, 반영 시각)
XLSX_TIME_COLUMN = XLSX_COLUMNS[1]
XLSX_SHARED_INDEX = re.compile(r"[0-9]+")
EXCEL_EPOCH = datetime(1899, 12, 30)
SECONDS_PER_DAY = 86400
REFLECT_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}( [0-9]{2}:[0-9]{2}:[0-9]{2})?")
MIDNIGHT = "00:00:00"
KST_OFFSET_HOURS = 9
KST = timezone(timedelta(hours=KST_OFFSET_HOURS))  # 208절: 확인 시각은 KST 벽시계(화면 kstNow와 같다)


def track_limit(server: dict[str, object]) -> dict[str, object]:
    """196절: server.json의 추적 기준. 반영 뒤 누적 노출 trackImpressions(1 이상 정수)에 닿으면 추적을 끝내고,
    그 노출의 신고율이 trackReportRate(0 초과 1 이하) 이상이면 다시 조치. 키가 없으면 KeyError, 값이 틀리면 ValueError(서버가 뜨지 않는다).
    204절: 기준에 닿기 전이라도 반영 뒤 노출이 trackEarlyImpressions(1 이상 trackImpressions 이하 정수) 이상이고 신고율이 기준 이상이면 다시 조치."""
    imp, rate, early = server["trackImpressions"], server["trackReportRate"], server["trackEarlyImpressions"]
    if type(imp) is not int or imp < 1:
        raise ValueError(f"server.json trackImpressions는 1 이상 정수여야 해요: {imp!r}")
    if type(rate) not in (int, float) or not 0 < rate <= 1:  # type()은 bool을, 범위 비교는 NaN을 막는다
        raise ValueError(f"server.json trackReportRate는 0보다 크고 1 이하인 수여야 해요: {rate!r}")
    if type(early) is not int or not 1 <= early <= imp:  # 204절: type()은 bool을 막는다
        raise ValueError(f"server.json trackEarlyImpressions는 1 이상 trackImpressions({imp}) 이하 정수여야 해요: {early!r}")
    return {"impressions": imp, "reportRate": rate, "earlyImpressions": early}


SERVER_FILE = "server.json"  # 227절: 설정 오류 메시지의 파일 이름


def ab_limit(server: dict[str, object]) -> dict[str, object]:
    """227절: server.json의 A/B 실험 설정. 비율·유의수준은 0 초과 1 미만 수, 상한은 1 이상 정수, 심각 사유는 빈 칸 아닌 글자.
    키가 없으면 KeyError, 값이 틀리면 ValueError(서버가 뜨지 않는다)."""
    for key in ("abControlRatio", "abSevereShare", "abAlpha"):
        if type(server[key]) not in (int, float) or not 0 < server[key] < 1:  # type()은 bool을, 범위 비교는 NaN을 막는다
            raise ValueError(f"{SERVER_FILE} {key}는 0보다 크고 1보다 작은 수여야 해요: {server[key]!r}")
    if type(server["abMaxConcurrent"]) is not int or server["abMaxConcurrent"] < 1:
        raise ValueError(f"{SERVER_FILE} abMaxConcurrent는 1 이상 정수여야 해요: {server['abMaxConcurrent']!r}")
    if type(server["abSevereReason"]) is not str or not server["abSevereReason"]:
        raise ValueError(f"{SERVER_FILE} abSevereReason은 빈 칸이 아닌 글자여야 해요: {server['abSevereReason']!r}")
    return {
        "controlRatio": server["abControlRatio"],
        "maxConcurrent": server["abMaxConcurrent"], "severeReason": server["abSevereReason"], "severeShare": server["abSevereShare"], "alpha": server["abAlpha"],
    }


TRACK_LIMIT = {**track_limit(SERVER), AB_KEY: ab_limit(SERVER)}  # 227절: ab
TRACK_LIMIT_CORRECTED = {**TRACK_LIMIT, "reportRate": 0.001}  # 10개 학교 보정본 기준(0.1%)
# 진행보고 82절: 조치 CSV를 다운로드 폴더 대신 사용자가 정한 폴더에 서버가 직접 쓴다(브라우저는 이름·경로를 보내지 않는다)
CSV_STEM = "신고-조치-"
AB_CSV_STEM = "신고-조치-실험결과-"  # 229절(사용자 "실험 결과도 자료로 만들어서 제공"): 실험 종료 결과 CSV
CSV_SUFFIX = ".csv"
FIRST_COPY_NUMBER = 2
DAY_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
HTTP_OK, HTTP_NO_CONTENT, HTTP_BAD, HTTP_FORBIDDEN, HTTP_NOT_FOUND, HTTP_CONFLICT, HTTP_MEDIA, HTTP_UPSTREAM = 200, 204, 400, 403, 404, 409, 415, 502
HTTP_LENGTH_REQUIRED, HTTP_TOO_LARGE, HTTP_SERVER_ERROR = 411, 413, 500
# 진행보고 84절 감사 5번: POST 본문 상한. /save-csv가 조치 CSV 전체를 보내므로 실제 CSV(수 MB 이하)보다 넉넉히 크게 잡는다
MAX_BODY_MB = 32
MAX_BODY_BYTES = MAX_BODY_MB * 1024 * 1024
# 진행보고 84절 감사 8번: running()이 응답 없는 프로그램에 영원히 매달리지 않게. 이 PC의 큰 응답 19초 끊김보다 길게 잡는다
RUNNING_TIMEOUT_S = 30
AUTH_CODES = (401, 403)
RATE_CODE = 429
# 이 PC에서는 python의 큰 응답이 가끔 19초 뒤 끊긴다(보안 프로그램 추정). 한 번에 보내면 거의 늘, 64KiB씩 나눠도 HTTP/1.0(응답마다 연결 닫기)이면
# 80번 중 2번 끊겼다. 64KiB씩 + HTTP/1.1(연결 유지, Node 서버와 같은 방식)은 80번 모두 성공
WRITE_CHUNK = 64 * 1024
# SHFileOperationW: 지우기(FO_DELETE)를 휴지통으로(FOF_ALLOWUNDO), 묻지 않고(FOF_NOCONFIRMATION) 진행 창 없이(FOF_SILENT)
FO_DELETE = 0x0003
FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO = 0x0004, 0x0010, 0x0040
# 185절: 휴지통으로 못 보내고 아예 지워질 때는 묻는다(FOF_NOCONFIRMATION을 이 경우만 덮는다)
FOF_WANTNUKEWARNING = 0x4000
# 185절: LLM 한 번 부를 때 기다리는 시간(사용자 결정). Gemini는 밀리초로 받는다
LLM_TIMEOUT_S = 120
LLM_MAX_RETRIES = 0  # 186절(사용자 "재시도 끄기"): anthropic·openai SDK 기본 재시도(2번)를 꺼서 시간 초과 때 120초만 기다린다
MS_PER_S = 1000
# 185절: 요청 소켓 읽기·쓰기 한 번의 시간 상한(사용자 결정). 본문을 보내다 멈춘 연결이 스레드를 붙잡지 않게
BODY_TIMEOUT_S = 30
GEMINI_BAD_KEY = "API_KEY_INVALID"  # 185절: Gemini는 틀린 키를 400 INVALID_ARGUMENT로 주고 details에 이 이유를 담는다
LOCAL_ONLY_GETS = ("/activity.json", "/activity-raw.json", "/llm", "/settings", "/tracking")  # 194절: /tracking 더함
# 185절: .env·설정·CSV 쓰기를 한 번에 하나만(같은 이름 CSV를 동시에 만들 때 FileExistsError도 막는다)
FILE_LOCK = threading.Lock()
SCHEMA = {
    "type": "object",
    "properties": {"suggestions": {"type": "array", "items": {"type": "string"}}},
    "required": ["suggestions"],
    "additionalProperties": False,
}


class UserError(Exception):
    """화면에 그대로 보일 한국어 원인과 HTTP 상태."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


if pydantic is not None:
    class Suggestions(pydantic.BaseModel):
        suggestions: list[str]


    class SuggestRequest(pydantic.BaseModel):
        provider: str
        n: int = pydantic.Field(ge=SUGGEST_MIN, le=SUGGEST_MAX)
        text: str = pydantic.Field(min_length=1)
        cat: str
        reasons: dict[str, int]
        gender: dict[str, int]
else:
    Suggestions = None
    SuggestRequest = None


def env_entry(line: str) -> tuple[str, str]:
    """'KEY=VALUE'(앞 export, 값 따옴표 허용) 한 줄 → (이름, 값). 키 줄이 아니면 ('', '')."""
    name, sep, value = line.strip().removeprefix("export ").partition("=")
    return (name.strip(), value.strip().strip("\"'")) if sep else ("", "")


def read_keys(text: str) -> dict[str, str]:
    """.env 내용에서 llm.json의 키 이름 4개 중 값이 있는 것만."""
    return {n: v for n, v in map(env_entry, text.splitlines()) if n in KEY_NAMES and v}


def read_env(path: Path) -> str:
    """.env 내용. utf-8-sig: 메모장 등이 붙인 BOM을 떼고 읽는다(쓸 때는 utf-8이라 BOM을 다시 붙이지 않는다)."""
    try:
        return path.read_text(encoding=ENV_ENCODING)
    except UnicodeDecodeError as e:
        # 185절: PowerShell 5.1의 echo > .env(UTF-16)나 cp949로 저장한 파일
        raise UserError(HTTP_BAD, ".env가 UTF-8이 아니에요. UTF-8로 저장해 주세요.") from e


def merge_env(path: Path, new: dict[str, str]) -> None:
    """새 키만 덮어쓰고 나머지 줄(다른 키·주석)은 그대로 둔다."""
    lines = read_env(path).splitlines() if path.exists() else []
    kept = [line for line in lines if env_entry(line)[0] not in new]
    # 185절: 먼저 바이트로 바꾼다(바꾸지 못하면 .env.tmp를 만들지 않는다)
    data = ("\n".join([*kept, *(f"{n}={v}" for n, v in new.items())]) + "\n").encode("utf-8")
    # 진행보고 84절 감사 9번: set_save_dir처럼 임시 파일에 다 쓴 뒤 바꿔 끼운다(쓰다 끊겨도 .env가 반쯤 쓰인 채 남지 않는다)
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


class SHFileOpStructW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", wintypes.WORD),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", wintypes.LPVOID),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def to_recycle_bin(path: Path) -> None:
    """파일 하나를 Windows 휴지통으로 보낸다(되살릴 수 있다). 실패하면 OSError."""
    # pFrom은 이중 NUL로 끝나야 한다: ctypes가 붙이는 NUL 하나에 하나를 더 붙인다. 휴지통으로 보내려면 전체 경로여야 한다
    op = SHFileOpStructW(wFunc=FO_DELETE, pFrom=f"{path.resolve()}\0", fFlags=FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_WANTNUKEWARNING)
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code or op.fAnyOperationsAborted:
        raise OSError(f"{path}를 휴지통으로 보내지 못했어요(SHFileOperationW {code:#x}).")


def tracking_body(body: dict[str, object], keys: frozenset[str]) -> dict[str, str]:
    """194절: 본문이 정확히 keys이고 값이 모두 빈 문자열이 아닌 문자열이면 그 값들. 아니면 400."""
    values = {k: v for k, v in body.items() if isinstance(v, str) and v}
    if body.keys() != keys or len(values) != len(body):
        raise UserError(HTTP_BAD, f"추적 기록 값이 맞지 않아요({', '.join(sorted(keys))}만, 모두 빈 칸이 아닌 글자로 보내 주세요).")
    try:
        "".join(values.values()).encode("utf-8")
    except UnicodeEncodeError as e:
        raise UserError(HTTP_BAD, "추적 기록에 저장할 수 없는 글자가 있어요.") from e  # 짝 없는 서로게이트: 파일을 건드리기 전에 막는다
    return values


def tracking_time(value: str, name: str) -> None:
    """194절 at·196절 endedAt: 'YYYY-MM-DD HH:MM:SS'(있는 날짜)가 아니면 400."""
    try:
        datetime.strptime(value, TRACKING_AT_FORMAT)
    except ValueError as e:
        raise UserError(HTTP_BAD, f"시각({name}) 형식이 맞지 않아요(YYYY-MM-DD HH:MM:SS).") from e


def ab_id(rq: str, at: str) -> str:
    """227절: 실험 ID AB-{rq}-{at(YYYY-MM-DD …)의 YYYYMMDD}."""
    return f"AB-{rq}-{at[:DATE_LENGTH].replace('-', '')}"


def ab_days_ok(value: object) -> bool:
    """229절: 실험 판정 일 수(abDays)는 1 이상 정수(bool 아님)."""
    return type(value) is int and value >= 1


def ab_note_ok(value: object) -> bool:
    """229절: 실험 종료 사유(abNote)는 공백이 아닌 글자가 있는 문자열."""
    return isinstance(value, str) and value.strip() != ""


def tracking_item(item: dict[str, object]) -> dict[str, object]:
    """196절: 파일의 항목 하나(상태 포함). 형태가 다르면 TypeError(부른 쪽이 409로 바꾼다)."""
    # 194절 파일 항목은 state가 없다: 상태를 두기 전에 남긴, 끝난 적 없는 추적이라 '추적 중'으로 읽는다(정상 상태)
    item = {**item, "state": TRACK_ON} if item.keys() == TRACKING_KEYS else item
    # 227절: ab가 없는 항목은 A/B 실험을 두기 전에 남긴 전후 추적이라 ab=false로 읽는다(정상 상태)
    item = item if AB_KEY in item else {**item, AB_KEY: False}
    ab = item[AB_KEY]
    if type(ab) is not bool:
        raise TypeError("ab")
    on_state, ended_states = (AB_ON, AB_ENDED) if ab else (TRACK_ON, TRACK_ENDED)
    # 208절: 선택 키를 뺀 나머지로 상태 모양을 본다. 227절: ab 항목은 abId가 있고 reason을 선택으로 가진다
    base = item.keys() - TRACKING_OPTIONAL - {AB_KEY} - ({AB_ID_KEY, AB_REASON_KEY, AB_DAYS_KEY, AB_NOTE_KEY} if ab else set())
    on = base == TRACKING_ON_KEYS and item["state"] == on_state
    ended = base == TRACKING_ENDED_KEYS and item["state"] in ended_states
    confirm_ok = "confirmedAt" not in item or item["state"] == TRACK_DONE  # 208절: 확인은 끝남만
    reason_ok = AB_REASON_KEY not in item or ended  # 227절: reason은 끝난 실험만
    days_ok = AB_DAYS_KEY not in item or (ended and ab_days_ok(item[AB_DAYS_KEY]))  # 229절: abDays도 끝난 실험만
    note_ok = AB_NOTE_KEY not in item or (AB_DAYS_KEY in item and ab_note_ok(item[AB_NOTE_KEY]))  # 229절: abNote는 abDays가 있는(끝난) 실험만
    strings = all(isinstance(v, str) for k, v in item.items() if k not in (AB_KEY, AB_DAYS_KEY))
    if not (on or ended) or not confirm_ok or not reason_ok or not days_ok or not note_ok or not strings or (ab and item.get(AB_ID_KEY) != ab_id(item["rq"], item["at"])):
        raise TypeError("item")
    for key in TRACKING_OPTIONAL & item.keys():
        datetime.strptime(item[key], TRACKING_AT_FORMAT)  # 208절: 틀리면 ValueError(부른 쪽이 409로 바꾼다)
    return item


def reflect_row(row: list[str], where: str) -> tuple[str, str | None]:
    """208절: 반영 자료 한 줄 → (ID, 'YYYY-MM-DD HH:MM:SS'). 날짜만 있으면 그날 00:00:00. 틀리면 위치(where)와 함께 400.
    227절: 시각 칸은 선택이다. 칸이 없거나 빈 칸이면 None(자동 찾기)."""
    at = row[1] if len(row) == len(REFLECT_HEADER) else ""
    if not 1 <= len(row) <= len(REFLECT_HEADER) or not row[0] or (at and not REFLECT_TIME.fullmatch(at)):
        raise UserError(HTTP_BAD, f"반영 자료 {where}이 맞지 않아요(ID와 선택 반영 시각, 시각은 YYYY-MM-DD HH:MM:SS 또는 YYYY-MM-DD).")
    if not at:
        return row[0], None
    at = at if " " in at else f"{at} {MIDNIGHT}"
    try:
        datetime.strptime(at, TRACKING_AT_FORMAT)
    except ValueError as e:
        raise UserError(HTTP_BAD, f"반영 자료 {where}의 시각이 없는 날짜·시각이에요.") from e
    return row[0], at


def header_rows(rows: list[tuple[str, list[str]]]) -> dict[str, str | None]:
    """227절: csv·xlsx 공통. 첫 줄은 머리('ID,반영 시각' 또는 'ID'), 나머지는 reflect_row. 머리 줄 말고 줄이 없으면 400."""
    if not rows or rows[0][1] not in (REFLECT_HEADER, REFLECT_HEADER[:1]):
        raise UserError(HTTP_BAD, f"반영 자료 1번째 줄(머리 줄)은 '{','.join(REFLECT_HEADER)}' 또는 '{REFLECT_HEADER[0]}'이어야 해요.")
    return dict(reflect_row(row, where) for where, row in rows[1:])


def csv_rows(text: str) -> list[tuple[str, list[str]]]:
    """208절: CSV(앞 BOM 허용) → (위치, 칸) 줄 목록."""
    reader = csv.reader(io.StringIO(text.removeprefix("\ufeff")))
    return [(f"{reader.line_num}번째 줄", row) for row in reader]  # line_num: 방금 읽은 줄 번호(머리 줄 = 1)


def txt_times(text: str) -> dict[str, str | None]:
    """227절: txt는 머리 줄 없이 한 줄에 'ID' 또는 'ID<탭이나 쉼표>시각'(앞 BOM 허용)."""
    lines = text.removeprefix("\ufeff").splitlines()
    return dict(reflect_row(TXT_SEPARATOR.split(line), f"{n}번째 줄") for n, line in enumerate(lines, 1))


def json_times(text: str) -> dict[str, str | None]:
    """227절: json은 [{"ID", "반영 시각"(선택)}…] 또는 ["ID"…]. 항목 꼴이 다르면 몇 번째 항목인지 400."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise UserError(HTTP_BAD, f"반영 자료 JSON을 읽을 수 없어요({e.msg}, {e.lineno}번째 줄).") from e
    if not isinstance(data, list):
        raise UserError(HTTP_BAD, "반영 자료 JSON은 목록([...])이어야 해요.")

    def row(entry: object, where: str) -> list[str]:
        if isinstance(entry, str):
            return [entry]
        ok = isinstance(entry, dict) and REFLECT_HEADER[0] in entry and entry.keys() <= set(REFLECT_HEADER) and all(isinstance(v, str) for v in entry.values())
        if not ok:
            raise UserError(HTTP_BAD, f"반영 자료 {where}이 맞지 않아요(\"ID\" 글자 하나 또는 {{\"ID\", \"반영 시각\"}} 객체).")
        return [entry[k] for k in REFLECT_HEADER if k in entry]

    return dict(reflect_row(row(entry, f"{n}번째 항목"), f"{n}번째 항목") for n, entry in enumerate(data, 1))


def xlsx_cell(cell: ElementTree.Element, shared: list[str], column: str, where: str) -> str:
    """227절: xlsx 칸 하나의 값(글자). 공유 문자열(t="s")·인라인 글자·수식 결과 글자는 그대로, 숫자는 시각 칸(B)이면 엑셀 일련번호를 시각으로 바꾼다."""
    kind = cell.get("t", "n")
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iterfind(XLSX_TEXT, XLSX_NS))
    value = cell.findtext("m:v", "", XLSX_NS)
    if kind == "s":
        if not XLSX_SHARED_INDEX.fullmatch(value) or int(value) >= len(shared):
            raise UserError(HTTP_BAD, f"반영 자료 {where}의 공유 문자열 번호가 맞지 않아요.")
        return shared[int(value)]
    if kind == "n" and value and column == XLSX_TIME_COLUMN:
        try:
            serial = float(value)
        except ValueError as e:
            raise UserError(HTTP_BAD, f"반영 자료 {where}의 시각 숫자를 읽을 수 없어요.") from e
        return (EXCEL_EPOCH + timedelta(seconds=round(serial * SECONDS_PER_DAY))).strftime(TRACKING_AT_FORMAT)
    return value


def xlsx_rows(data: bytes) -> list[tuple[str, list[str]]]:
    """227절: 표준 라이브러리(zipfile + xml.etree)로 xlsx 첫 시트의 A·B 칸 값만 읽어 (위치, 칸) 줄 목록으로 준다. 빈 행은 빠진다."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            sheet_id = ElementTree.fromstring(book.read("xl/workbook.xml")).find("m:sheets/m:sheet", XLSX_NS).get(XLSX_REL_NS)
            rels = ElementTree.fromstring(book.read("xl/_rels/workbook.xml.rels"))
            target = next(r.get("Target") for r in rels.iter(XLSX_PKG_REL) if r.get("Id") == sheet_id)
            sheet = ElementTree.fromstring(book.read(target.lstrip("/") if target.startswith("/") else f"xl/{target}"))
            names = book.namelist()
            strings = ElementTree.fromstring(book.read("xl/sharedStrings.xml")) if "xl/sharedStrings.xml" in names else None
    except (zipfile.BadZipFile, KeyError, AttributeError, StopIteration, ElementTree.ParseError) as e:
        raise UserError(HTTP_BAD, "반영 자료 xlsx를 읽을 수 없어요(엑셀 통합 문서가 아니거나 첫 시트가 없어요).") from e
    shared = [] if strings is None else ["".join(t.text or "" for t in si.iterfind(XLSX_TEXT, XLSX_NS)) for si in strings.iterfind("m:si", XLSX_NS)]
    out: list[tuple[str, list[str]]] = []
    for row in sheet.iterfind("m:sheetData/m:row", XLSX_NS):
        where = f"{row.get('r')}행"
        cells = {XLSX_CELL_REF.fullmatch(c.get("r", "")).group(1): c for c in row.iterfind("m:c", XLSX_NS) if XLSX_CELL_REF.fullmatch(c.get("r", ""))}
        if cells.keys() - set(XLSX_COLUMNS):
            raise UserError(HTTP_BAD, f"반영 자료 {where}에 A·B 말고 다른 칸이 있어요.")
        values = [xlsx_cell(cells[c], shared, c, where) if c in cells else "" for c in XLSX_COLUMNS]
        if any(values):
            out.append((where, values if values[1] else values[:1]))  # B가 빈 칸이면 ID 한 칸(머리 'ID'·시각 없는 ID)
    return out


def reflect_times(body: dict[str, object]) -> dict[str, str | None]:
    """208절·227절: /tracking/reflect 본문 → {ID: 반영 시각 | None}. 본문 꼴이 틀리면 400."""
    if body.keys() == {"text"} and isinstance(body["text"], str):
        return header_rows(csv_rows(body["text"]))  # 208절 본문(종류 없이 text)은 CSV다
    named = body.keys() & REFLECT_NAME_KEYS
    label = body[next(iter(named))] if len(named) == 1 else None
    kind = (label if "kind" in body else Path(label).suffix.removeprefix(".").lower()) if isinstance(label, str) else None
    content = body.get(REFLECT_KINDS[kind]) if kind in REFLECT_KINDS else None
    if not isinstance(content, str) or body.keys() != {*named, REFLECT_KINDS[kind]}:
        raise UserError(HTTP_BAD, "반영 자료는 {kind 또는 name, text}(csv·json·txt)나 {kind 또는 name, base64}(xlsx)로 보내 주세요.")
    if kind == "csv":
        return header_rows(csv_rows(content))
    if kind == "txt":
        return txt_times(content)
    if kind == "json":
        return json_times(content)
    try:
        data = base64.b64decode(content, validate=True)
    except ValueError as e:
        raise UserError(HTTP_BAD, "반영 자료 xlsx의 base64를 풀 수 없어요.") from e
    return header_rows(xlsx_rows(data))


def by_rq(item: dict[str, object]) -> object:
    return item["rq"]


def tracking_reply(items: list[dict[str, object]], mode: str = "corrected") -> dict[str, object]:
    """GET /tracking과 모든 추적 POST의 응답. 196절: 화면이 판정에 쓰는 server.json 기준(limit)을 같이 준다(다시 빌드 없이 서버만 다시 켜면 바뀐다)."""
    return {"items": items, "limit": TRACK_LIMIT if mode == "raw" else TRACK_LIMIT_CORRECTED}


def counts(d: dict[str, int]) -> str:
    """{이름: 건수} → '이름 N건, …'(많은 순), 비었으면 '없음'."""
    return ", ".join(f"{k} {v}건" for k, v in sorted(d.items(), key=lambda kv: -kv[1])) or "없음"


def suggest_prompt(r: SuggestRequest) -> str:
    return (
        "아래는 이용자 신고가 많이 들어온 질문 문장이에요.\n"
        f"질문: {r.text}\n카테고리: {r.cat}\n신고 사유 분포: {counts(r.reasons)}\n신고자 성비: {counts(r.gender)}\n\n"
        f"질문의 뜻은 지키면서, 덜 불쾌하고 신고될 만한 요소를 줄인 한국어 질문 문장을 정확히 {r.n}개 제안하세요. "
        '설명 없이 {"suggestions": [문장, ...]} JSON으로만 답하세요.'
    )


def ask_claude(key: str, model: str, prompt: str) -> str:
    r = anthropic.Anthropic(api_key=key, timeout=LLM_TIMEOUT_S, max_retries=LLM_MAX_RETRIES).messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    if r.stop_reason == "refusal":
        raise UserError(HTTP_UPSTREAM, "Claude가 이 문장의 추천을 거절했어요.")
    return "".join(b.text for b in r.content if b.type == "text")


def ask_gpt(key: str, model: str, prompt: str) -> str:
    r = openai.OpenAI(api_key=key, timeout=LLM_TIMEOUT_S, max_retries=LLM_MAX_RETRIES).responses.create(
        model=model,
        input=prompt,
        text={"format": {"type": "json_schema", "name": "suggestions", "schema": SCHEMA, "strict": True}},
    )
    return r.output_text


def ask_gemini(key: str, model: str, prompt: str) -> str:
    http_options = genai_types.HttpOptions(timeout=LLM_TIMEOUT_S * MS_PER_S)
    r = genai.Client(api_key=key, http_options=http_options).models.generate_content(
        model=model,
        contents=prompt,
        config=genai_types.GenerateContentConfig(response_mime_type=JSON_TYPE, response_json_schema=SCHEMA),
    )
    if r.text is None:
        # 185절: 빈 문자열로 넘기면 "형식이 아니에요"로 잘못 보인다. Claude 거절처럼 원인을 그대로 알린다
        raise UserError(HTTP_UPSTREAM, "Gemini가 응답을 주지 않았어요.")
    return r.text


def ask_grok(key: str, model: str, prompt: str) -> Suggestions:
    chat = XaiClient(api_key=key, timeout=LLM_TIMEOUT_S).chat.create(model=model)
    chat.append(xai_user(prompt))
    return chat.parse(Suggestions)[1]


def upstream_error(label: str, kind: str, detail: str = "") -> UserError:
    text = {
        "auth": f"{label} 키가 맞지 않거나 권한이 없어요. .env의 키를 확인하세요.",
        "rate": f"{label} 요청 제한에 걸렸어요. 잠시 뒤 다시 해 보세요.",
        "net": f"{label} 서버에 연결하지 못했어요. 인터넷 연결을 확인하세요.",
        "slow": f"{label} 응답이 너무 늦어요({LLM_TIMEOUT_S}초). 잠시 뒤 다시 해 보세요.",
        "api": f"{label} 서버가 오류를 돌려줬어요({detail}).",
    }[kind]
    return UserError(HTTP_UPSTREAM, text)


def gemini_kind(e: Exception) -> str:
    """Gemini 오류 → upstream_error 종류. 185절: 틀린 키(400 + API_KEY_INVALID)도 키 문제로 알린다."""
    if e.code in AUTH_CODES or GEMINI_BAD_KEY in f"{e.status} {e.details}":
        return "auth"
    return "rate" if e.code == RATE_CODE else "api"


def _exc_types(*items) -> tuple[type[BaseException], ...]:
    return tuple(x for x in items if isinstance(x, type) and issubclass(x, BaseException))


def call_llm(provider: str, key: str, prompt: str) -> Suggestions:
    """공급자 SDK를 부른다. SDK 예외는 화면용 한국어 원인(UserError)으로 바꾼다(다른 길로 다시 시도하지 않는다)."""
    p = PROVIDERS[provider]
    label, model = p["label"], p["model"]
    if pydantic is None:
        raise UserError(HTTP_UPSTREAM, "LLM 추천 기능을 쓰려면 pydantic 패키지를 설치해 주세요.")
    needed = {
        "claude": (anthropic, "anthropic"),
        "gpt": (openai, "openai"),
        "gemini": (genai, "google-genai"),
        "grok": (XaiClient, "xai-sdk"),
    }
    mod, pkg = needed[provider]
    if mod is None:
        raise UserError(HTTP_UPSTREAM, f"{label} 추천 기능을 쓰려면 '{pkg}' 패키지를 설치해 주세요(pip install {pkg}).")
    auth_errs = _exc_types(
        getattr(anthropic, "AuthenticationError", None), getattr(anthropic, "PermissionDeniedError", None),
        getattr(openai, "AuthenticationError", None), getattr(openai, "PermissionDeniedError", None),
    )
    rate_errs = _exc_types(getattr(anthropic, "RateLimitError", None), getattr(openai, "RateLimitError", None))
    status_errs = _exc_types(getattr(anthropic, "APIStatusError", None), getattr(openai, "APIStatusError", None))
    timeout_errs = _exc_types(
        getattr(anthropic, "APITimeoutError", None), getattr(openai, "APITimeoutError", None),
        getattr(httpx2, "TimeoutException", None),
    )
    conn_errs = _exc_types(
        getattr(anthropic, "APIConnectionError", None), getattr(openai, "APIConnectionError", None),
        getattr(httpx2, "TransportError", None),
    )
    gemini_err = _exc_types(getattr(genai_errors, "APIError", None))
    grpc_err = _exc_types(getattr(grpc, "RpcError", None))
    try:
        if provider == "grok":
            return ask_grok(key, model, prompt)
        text = {"claude": ask_claude, "gpt": ask_gpt, "gemini": ask_gemini}[provider](key, model, prompt)
        return Suggestions.model_validate_json(text)
    except pydantic.ValidationError as e:
        raise UserError(HTTP_UPSTREAM, f"{label}의 추천이 정한 형식(JSON 문장 목록)이 아니에요.") from e
    except auth_errs as e:
        raise upstream_error(label, "auth") from e
    except rate_errs as e:
        raise upstream_error(label, "rate") from e
    except status_errs as e:
        raise upstream_error(label, "api", str(e.status_code)) from e
    except timeout_errs as e:
        raise upstream_error(label, "slow") from e
    except conn_errs as e:
        raise upstream_error(label, "net") from e
    except gemini_err as e:
        raise upstream_error(label, gemini_kind(e), str(e.code)) from e
    except grpc_err as e:
        code = e.code()
        kind = {grpc.StatusCode.UNAUTHENTICATED: "auth", grpc.StatusCode.PERMISSION_DENIED: "auth", grpc.StatusCode.RESOURCE_EXHAUSTED: "rate",
                grpc.StatusCode.UNAVAILABLE: "net", grpc.StatusCode.DEADLINE_EXCEEDED: "slow"}.get(code, "api")
        raise upstream_error(label, kind, code.name) from e


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = BODY_TIMEOUT_S  # 185절: 넘기면 TimeoutError, BaseHTTPRequestHandler가 그 연결을 닫는다
    db_path: str
    html: bytes  # 서버를 띄울 때 읽은 HTML 사본(디스크를 다시 읽으면 예전 서버도 새 HTML을 줘 running()이 못 가린다)
    env_path: Path
    settings_path: Path
    tracking_path: Path  # 194절
    origin: str  # 이 서버 주소의 Origin(http://호스트:포트)
    cache: dict[str, tuple[float, bytes]] = {}
    # 110절: 요청이 동시에 와도 prep.build는 한 번만(예전엔 스레드마다 따로 계산해 메모리가 계산 수만큼 늘었다)
    cache_lock = threading.Lock()

    def route(self) -> tuple[str, str]:
        path, _, query = self.path.partition("?")
        mode = "raw" if "mode=raw" in query else "corrected"
        return path, mode

    def do_GET(self) -> None:
        path, mode = self.route()
        if self.wrong_host() or (path in LOCAL_ONLY_GETS and self.not_local()):
            return
        if path == "/":
            self.send(self.html, "text/html; charset=utf-8")
        elif path in ("/activity.json", "/activity-raw.json"):
            try:
                body = self.activity("raw" if path == "/activity-raw.json" else "corrected")
            except Exception as e:
                # 진행보고 84절 감사 4번: 연결을 끊지 않고 원인을 500으로 알린 뒤 예외는 그대로 올린다(검은 창에 traceback)
                self.reply(HTTP_SERVER_ERROR, {"error": f"{type(e).__name__}: {e}"})
                raise
            self.send(body, "application/json; charset=utf-8")
        elif path in ("/llm", "/settings", "/tracking"):  # 194절: /tracking 더함
            # 같은 출처 GET에는 Origin이 없다. 있으면 허용한 출처만
            if "Origin" in self.headers and not self.allowed():
                self.send_error(HTTP_FORBIDDEN)
                return
            try:
                if path == "/tracking":
                    # 194절: 쓰는 중(os.replace)에 열어 두면 Windows에서 바꿔 끼우기가 실패하니 잠그고 읽는다
                    with FILE_LOCK:
                        self.reply(HTTP_OK, tracking_reply(self.tracking_items(), mode=mode))
                else:
                    self.reply(HTTP_OK, self.enabled() if path == "/llm" else {"saveDir": self.save_dir()})
            except UserError as e:
                self.reply(e.status, {"error": e.message})
            except Exception as e:
                self.unexpected(e)
                raise
        else:
            self.send_error(HTTP_NOT_FOUND)

    def do_OPTIONS(self) -> None:
        if self.wrong_host() or self.not_local():
            return
        if not self.allowed():
            self.send_error(HTTP_FORBIDDEN)
            return
        self.send_response(HTTP_NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:
        path, mode = self.route()
        if self.wrong_host() or self.not_local():
            return
        if not self.allowed():
            self.send_error(HTTP_FORBIDDEN)
            return
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != JSON_TYPE:
            self.send_error(HTTP_MEDIA)
            return
        try:
            body = self.read_body()
            if path == "/env":
                self.reply(HTTP_OK, self.save_env(body))
            elif path == "/env/delete":
                self.reply(HTTP_OK, self.delete_env())
            elif path == "/suggest":
                self.reply(HTTP_OK, self.suggest(body))
            elif path == "/settings":
                self.reply(HTTP_OK, self.set_save_dir(body))
            elif path == "/save-csv":
                self.reply(HTTP_OK, self.save_csv(body))
            elif path == "/tracking":  # 194절
                self.reply(HTTP_OK, self.save_tracking(body, mode=mode))
            elif path == "/tracking/state":  # 196절
                self.reply(HTTP_OK, self.end_tracking(body, mode=mode))
            elif path == "/tracking/delete":  # 194절
                self.reply(HTTP_OK, self.delete_tracking(body, mode=mode))
            elif path == "/tracking/reflect":  # 208절
                self.reply(HTTP_OK, self.reflect_tracking(body, mode=mode))
            elif path == "/tracking/confirm":  # 208절
                self.reply(HTTP_OK, self.confirm_tracking(body, mode=mode))
            else:
                self.send_error(HTTP_NOT_FOUND)
        except UserError as e:
            self.reply(e.status, {"error": e.message})
        except Exception as e:
            self.unexpected(e)
            raise

    def unexpected(self, e: Exception) -> None:
        """185절: 연결을 끊지 않고 500으로 알린다. 원인은 예외 이름만(경로·키 값이 화면에 새지 않게). 부른 쪽이 예외를 그대로 올린다."""
        self.reply(HTTP_SERVER_ERROR, {"error": type(e).__name__})

    def read_body(self) -> dict[str, object]:
        """POST 본문 JSON 객체. 길이·크기·형식이 틀리면 UserError(진행보고 84절 감사 5번: 연결을 끊지 않고 한국어 원인)."""
        length = self.headers.get("Content-Length")
        if length is None or not length.isdecimal():
            # 본문 끝을 모르니 남은 바이트가 다음 요청으로 읽히지 않게 응답 뒤 연결을 닫는다
            self.close_connection = True
            if length is None:
                raise UserError(HTTP_LENGTH_REQUIRED, "요청 본문 길이(Content-Length)가 없어요.")
            raise UserError(HTTP_BAD, "요청 본문 길이(Content-Length)가 숫자가 아니에요.")
        size = int(length)
        if size > MAX_BODY_BYTES:
            # 읽지 않고 닫으면 TCP RST로 브라우저가 413 응답을 못 읽는다: 조금씩 읽어 버린다
            while size > 0 and (got := self.rfile.read(min(size, WRITE_CHUNK))):
                size -= len(got)
            raise UserError(HTTP_TOO_LARGE, f"요청 본문이 너무 커요({MAX_BODY_MB}MB까지).")
        try:
            body = json.loads(self.rfile.read(size))
        except ValueError as e:
            raise UserError(HTTP_BAD, "요청 본문이 JSON이 아니에요.") from e
        if not isinstance(body, dict):
            raise UserError(HTTP_BAD, "요청 본문은 JSON 객체({…})여야 해요.")
        return body

    def wrong_host(self) -> bool:
        """Host가 이 서버 주소(호스트:포트)가 아니면 403을 보내고 True(DNS rebinding: 다른 이름으로 이 포트에 붙은 페이지를 막는다)."""
        if self.headers.get("Host") == self.origin.removeprefix("http://"):
            return False
        self.send_error(HTTP_FORBIDDEN)
        return True

    def not_local(self) -> bool:
        """185절: 이 PC(loopback)에서 온 요청이 아니면 403을 보내고 True(키·쓰기 경로는 이 PC에서만)."""
        if ipaddress.ip_address(self.client_address[0]).is_loopback:
            return False
        self.send_error(HTTP_FORBIDDEN)
        return True

    def allowed(self) -> bool:
        return self.headers.get("Origin") == self.origin

    def keys(self) -> dict[str, str]:
        return read_keys(read_env(self.env_path)) if self.env_path.exists() else {}

    def enabled(self) -> dict[str, dict[str, bool]]:
        keys = self.keys()
        return {"enabled": {name: p["env"] in keys for name, p in PROVIDERS.items()}}

    def save_env(self, body: dict[str, object]) -> dict[str, dict[str, bool]]:
        text = body.get("text")
        if not isinstance(text, str):
            raise UserError(HTTP_BAD, "보낼 .env 내용(text)이 없어요.")
        new = read_keys(text)
        if not new:
            raise UserError(HTTP_BAD, f"파일에 쓸 수 있는 API 키가 없어요({', '.join(sorted(KEY_NAMES))} 중 하나가 있어야 해요).")
        with FILE_LOCK:
            merge_env(self.env_path, new)
            return self.enabled()

    def delete_env(self) -> dict[str, dict[str, bool]]:
        with FILE_LOCK:
            if not self.env_path.exists():
                raise UserError(HTTP_BAD, "지울 .env가 없어요")
            to_recycle_bin(self.env_path)
            # 185절: 쓰다 끊긴 .env.tmp에도 키가 있을 수 있다
            tmp = self.env_path.with_name(f"{self.env_path.name}.tmp")
            if tmp.exists():
                to_recycle_bin(tmp)
            return self.enabled()

    def suggest(self, body: dict[str, object]) -> dict[str, list[str]]:
        if pydantic is None or SuggestRequest is None:
            raise UserError(HTTP_UPSTREAM, "LLM 추천 기능을 쓰려면 pydantic 패키지를 설치해 주세요.")
        try:
            r = SuggestRequest.model_validate(body)
        except pydantic.ValidationError as e:
            raise UserError(HTTP_BAD, f"추천 요청 값이 맞지 않아요(개수는 {SUGGEST_MIN}~{SUGGEST_MAX}개).") from e
        if r.provider not in PROVIDERS:
            raise UserError(HTTP_BAD, "알 수 없는 LLM이에요.")
        key = self.keys().get(PROVIDERS[r.provider]["env"])
        if not key:
            raise UserError(HTTP_BAD, f"{PROVIDERS[r.provider]['label']} 키가 없어요. .env 파일을 끌어다 놓으세요.")
        got = call_llm(r.provider, key, suggest_prompt(r)).suggestions
        if len(got) != r.n or not all(s.strip() for s in got):
            raise UserError(HTTP_UPSTREAM, f"추천 개수가 맞지 않아요({r.n}개를 요청했는데 빈 문장 빼고 {sum(1 for s in got if s.strip())}개를 받았어요).")
        return {"suggestions": got}

    def save_dir(self) -> str | None:
        if not self.settings_path.exists():
            return None
        try:
            return json.loads(self.settings_path.read_text(encoding="utf-8"))["saveDir"]
        except (ValueError, KeyError, TypeError) as e:
            # 185절: JSON이 아니거나(UTF-8 아님 포함) saveDir이 없다. POST /settings가 통째로 바꿔 써서 고칠 수 있다
            raise UserError(HTTP_CONFLICT, "저장 폴더 설정 파일이 깨졌어요. 설정에서 저장 폴더를 다시 정해 주세요") from e

    def set_save_dir(self, body: dict[str, object]) -> dict[str, str]:
        raw = body.get("saveDir")
        if not isinstance(raw, str) or not Path(raw).is_absolute():
            raise UserError(HTTP_BAD, "전체 경로를 넣어 주세요(C:로 시작하는 폴더 경로).")
        folder = Path(raw).resolve()
        if not folder.is_dir():
            raise UserError(HTTP_BAD, "그런 폴더가 없어요")
        # 임시 파일에 다 쓴 뒤 바꿔 끼운다: 쓰다 끊겨도 설정 파일이 반쯤 쓰인 채 남지 않는다
        tmp = self.settings_path.with_name(f"{self.settings_path.name}.tmp")
        with FILE_LOCK:
            tmp.write_text(json.dumps({"saveDir": str(folder)}, ensure_ascii=False), encoding="utf-8", newline="\n")
            os.replace(tmp, self.settings_path)
        return {"saveDir": str(folder)}

    def save_csv(self, body: dict[str, object]) -> dict[str, bool]:
        day, text = body.get("day"), body.get("text")
        if not isinstance(day, str) or not DAY_PATTERN.fullmatch(day):
            raise UserError(HTTP_BAD, "날짜 형식이 맞지 않아요(YYYY-MM-DD).")
        try:
            date.fromisoformat(day)
        except ValueError as e:
            raise UserError(HTTP_BAD, "없는 날짜예요(YYYY-MM-DD).") from e  # 185절: 2026-02-30 같은 값
        if not isinstance(text, str):
            raise UserError(HTTP_BAD, "저장할 CSV 내용이 없어요.")
        ab = body.get(AB_KEY, False)  # 229절: 실험 종료 결과 CSV면 이름이 다르다
        if type(ab) is not bool:
            raise UserError(HTTP_BAD, "실험 결과 여부(ab)는 true나 false로 보내 주세요.")
        stem = AB_CSV_STEM if ab else CSV_STEM
        # 185절: 파일을 만들기 전에 바이트로 바꾼다(짝 없는 서로게이트 등은 빈 파일을 남기지 않고 400)
        try:
            data = text.encode("utf-8")
        except UnicodeEncodeError as e:
            raise UserError(HTTP_BAD, "CSV 내용에 저장할 수 없는 글자가 있어요.") from e
        saved = self.save_dir()
        if saved is None:
            raise UserError(HTTP_CONFLICT, "저장 폴더를 설정에서 정해 주세요")
        folder = Path(saved)
        if not folder.is_dir():
            raise UserError(HTTP_CONFLICT, "저장 폴더가 없어졌어요. 설정에서 다시 정해 주세요")
        copies = (folder / f"{stem}{day} ({n}){CSV_SUFFIX}" for n in itertools.count(FIRST_COPY_NUMBER))
        with FILE_LOCK:
            target = next(p for p in itertools.chain([folder / f"{stem}{day}{CSV_SUFFIX}"], copies) if not p.exists())
            # 'x': 그 사이 같은 이름이 생겼으면 덮어쓰지 않고 FileExistsError. 바이트로 써서 줄바꿈을 바꾸지 않는다
            try:
                with target.open("xb") as f:
                    f.write(data)
            except OSError as e:
                # 185절: 읽기 전용 폴더·디스크 가득 등. 원인에 경로를 넣지 않는다
                raise UserError(HTTP_CONFLICT, "저장 폴더에 쓸 수 없어요. 폴더 권한이나 남은 공간을 확인해 주세요") from e
        return {"saved": True}

    def tracking_items(self) -> list[dict[str, object]]:
        """194절: 추적 기록 항목(rq 순서). 파일이 없으면 빈 목록. FILE_LOCK 안에서 부른다. 196절: 항목마다 state가 있다(tracking_item)."""
        if not self.tracking_path.exists():
            return []
        try:
            items = json.loads(self.tracking_path.read_text(encoding="utf-8"))["items"]
            # 형태가 다르면(목록이 아니거나 항목이 객체가 아니거나 키·값이 다르면) 아래 except로 409
            if not isinstance(items, list):
                raise TypeError("items")
            return sorted(map(tracking_item, items), key=by_rq)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            # JSON이 아니거나(UTF-8 아님 포함) items가 없거나 형태가 다르다. 경로는 넣지 않는다
            raise UserError(HTTP_CONFLICT, "수정 효과 추적 기록 파일이 깨졌어요. 파일을 고치거나 치운 뒤 다시 해 주세요") from e

    def write_tracking(self, items: list[dict[str, object]], mode: str = "corrected") -> dict[str, object]:
        """194절: FILE_LOCK 안에서 부른다. 임시 파일에 다 쓴 뒤 바꿔 끼운다(set_save_dir와 같다). 쓰기 실패는 save_csv처럼 409."""
        items = sorted(items, key=by_rq)
        tmp = self.tracking_path.with_name(f"{self.tracking_path.name}.tmp")
        try:
            tmp.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8", newline="\n")
            os.replace(tmp, self.tracking_path)
        except OSError as e:
            raise UserError(HTTP_CONFLICT, "수정 효과 추적 기록을 쓸 수 없어요. 폴더 권한이나 남은 공간을 확인해 주세요") from e
        return tracking_reply(items, mode=mode)

    def save_tracking(self, body: dict[str, object], mode: str = "corrected") -> dict[str, object]:
        """194절: 같은 rq는 바꾸고 없으면 더한다. 196절: 새로 고친 문장이라 '추적 중'으로 (다시) 시작한다.
        208절: 항목을 새로 쓰므로 이전 reflectedAt·confirmedAt·endedAt은 남지 않는다(새 추적).
        227절: 선택 키 ab(true|false, 없으면 false). true면 '실험 중'과 실험 ID로 시작하고, 같은 rq를 뺀 '실험 중' ab 항목이 상한 이상이면 409."""
        ab = body.get(AB_KEY, False)
        if type(ab) is not bool:
            raise UserError(HTTP_BAD, "A/B 실험 여부(ab)는 true나 false로 보내 주세요.")
        item = tracking_body({k: v for k, v in body.items() if k != AB_KEY}, TRACKING_KEYS)
        tracking_time(item["at"], "at")
        new = {**item, "state": AB_ON, AB_KEY: True, AB_ID_KEY: ab_id(item["rq"], item["at"])} if ab else {**item, "state": TRACK_ON, AB_KEY: False}
        with FILE_LOCK:
            others = [i for i in self.tracking_items() if i["rq"] != item["rq"]]
            limit = TRACK_LIMIT[AB_KEY]["maxConcurrent"]
            if ab and sum(i[AB_KEY] and i["state"] == AB_ON for i in others) >= limit:
                raise UserError(HTTP_CONFLICT, f"동시에 진행할 수 있는 A/B 실험은 {limit}개까지예요. 진행 중인 실험이 끝난 뒤 다시 해 주세요.")
            return self.write_tracking([*others, new], mode=mode)

    def end_tracking(self, body: dict[str, object], mode: str = "corrected") -> dict[str, object]:
        """196절: '추적 중'인 rq를 끝남·다시 조치로 바꾸고 끝난 시각을 남긴다. 그런 rq가 없으면(없거나 이미 끝남) 파일을 건드리지 않고 400.
        227절: '실험 중'인 ab rq는 효과 있음·다시 검토로 바꾸고, 선택 키 reason을 같이 남긴다. ab와 맞지 않는 상태나 ab가 아닌 항목의 reason은 400.
        229절: 선택 키 abDays(1 이상 정수)도 ab 항목에만 같이 남긴다. 맞지 않는 값이나 ab가 아닌 항목이면 400.
        229절: 선택 키 abNote(종료 사유)는 abDays와 함께일 때만, 앞뒤 공백을 지운 글자로 ab 항목에 남긴다. 공백뿐이거나 abDays가 없거나 ab가 아닌 항목이면 400."""
        days = {k: v for k, v in body.items() if k == AB_DAYS_KEY}
        if days and not ab_days_ok(days[AB_DAYS_KEY]):
            raise UserError(HTTP_BAD, "판정 일 수(abDays)는 1 이상 정수로 보내 주세요.")
        rest = {k: v for k, v in body.items() if k != AB_DAYS_KEY}
        change = tracking_body(rest, TRACKING_STATE_BODY | (rest.keys() & {AB_REASON_KEY, AB_NOTE_KEY}))
        if AB_NOTE_KEY in change and not (days and ab_note_ok(change[AB_NOTE_KEY])):
            raise UserError(HTTP_BAD, "종료 사유(abNote)는 판정 일 수(abDays)와 함께, 공백이 아닌 글자로 보내 주세요.")
        change = {**change, AB_NOTE_KEY: change[AB_NOTE_KEY].strip()} if AB_NOTE_KEY in change else change
        if change["state"] not in TRACK_ENDED | AB_ENDED:
            raise UserError(HTTP_BAD, f"추적 상태는 {', '.join(sorted(TRACK_ENDED | AB_ENDED))} 중 하나여야 해요.")
        tracking_time(change["endedAt"], "endedAt")
        with FILE_LOCK:
            items = self.tracking_items()
            target = next((i for i in items if i["rq"] == change["rq"] and i["state"] in (TRACK_ON, AB_ON)), None)
            if target is None:
                raise UserError(HTTP_BAD, "추적 중인 기록이 아니에요(없거나 이미 끝났어요).")
            allowed = AB_ENDED if target[AB_KEY] else TRACK_ENDED
            if change["state"] not in allowed:
                raise UserError(HTTP_BAD, f"{'A/B 실험' if target[AB_KEY] else '추적'} 상태는 {', '.join(sorted(allowed))} 중 하나여야 해요.")
            if AB_REASON_KEY in change and not target[AB_KEY]:
                raise UserError(HTTP_BAD, "판정 이유(reason)는 A/B 실험 기록에만 남길 수 있어요.")
            if days and not target[AB_KEY]:
                raise UserError(HTTP_BAD, "판정 일 수(abDays)는 A/B 실험 기록에만 남길 수 있어요.")  # 229절: abNote는 abDays와 함께라 여기서 같이 막힌다
            return self.write_tracking([{**i, **change, **days} if i["rq"] == change["rq"] else i for i in items], mode=mode)

    def delete_tracking(self, body: dict[str, object], mode: str = "corrected") -> dict[str, object]:
        """194절: 그 rq를 지운다. 없으면 파일을 건드리지 않고 그대로 준다."""
        rq = tracking_body(body, frozenset({"rq"}))["rq"]
        with FILE_LOCK:
            items = self.tracking_items()
            kept = [i for i in items if i["rq"] != rq]
            return self.write_tracking(kept, mode=mode) if len(kept) != len(items) else tracking_reply(items, mode=mode)

    def reflect_tracking(self, body: dict[str, object], mode: str = "corrected") -> dict[str, object]:
        """208절: 반영 자료의 시각을 같은 rq 항목의 reflectedAt에 덮어쓴다. 추적 기록에 없는 ID는 건너뛰고 수를 센다(쓸 것이 없으면 파일을 건드리지 않는다).
        227절: 시각이 없는 ID는 reflectedAt을 지워 자동 찾기로 둔다."""
        times = reflect_times(body)
        if not times:
            raise UserError(HTTP_BAD, "반영 자료에 머리 줄 말고 ID 줄이 없어요.")
        with FILE_LOCK:
            items = self.tracking_items()
            found = times.keys() & {i["rq"] for i in items}

            def apply(i: dict[str, object]) -> dict[str, object]:
                kept = {k: v for k, v in i.items() if k != "reflectedAt"}
                return {**kept, "reflectedAt": times[i["rq"]]} if times[i["rq"]] else kept

            reply = self.write_tracking([apply(i) if i["rq"] in found else i for i in items], mode=mode) if found else tracking_reply(items, mode=mode)
        saved = sum(times[rq] is not None for rq in found)
        return {**reply, "saved": saved, "auto": len(found) - saved, "skipped": len(times) - len(found)}

    def confirm_tracking(self, body: dict[str, object], mode: str = "corrected") -> dict[str, object]:
        """208절: '끝남'이고 아직 확인하지 않은 rq에 confirmedAt(서버 KST 지금)을 남긴다. 기록은 지우지 않는다. 그런 rq가 없으면 파일을 건드리지 않고 400."""
        rq = tracking_body(body, frozenset({"rq"}))["rq"]
        with FILE_LOCK:
            items = self.tracking_items()
            if not any(i["rq"] == rq and i["state"] == TRACK_DONE and "confirmedAt" not in i for i in items):
                raise UserError(HTTP_BAD, "확인할 수 있는 추적 종료 기록이 아니에요(없거나 끝남이 아니거나 이미 확인했어요).")
            at = datetime.now(KST).strftime(TRACKING_AT_FORMAT)
            return self.write_tracking([{**i, "confirmedAt": at} if i["rq"] == rq else i for i in items], mode=mode)

    def end_headers(self) -> None:
        # 진행보고 84절 감사 7번: 모든 응답(send·reply·send_error·OPTIONS)에 붙여 다른 사이트가 iframe에 넣는 클릭재킹을 막는다
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        super().end_headers()

    def reply(self, status: int, data: object) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.allowed():
            self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
        self.end_headers()
        self.wfile.write(body)

    def activity(self, mode: str = "corrected") -> bytes:
        with type(self).cache_lock:
            mtime = os.path.getmtime(self.db_path)
            cache = type(self).cache.get(mode)
            if cache is None or cache[0] != mtime:
                body = json.dumps(prep.build(self.db_path, mode=mode), ensure_ascii=False, separators=(",", ":")).encode()
                type(self).cache[mode] = cache = (mtime, body)
            return cache[1]

    def send(self, body: bytes, content_type: str) -> None:
        self.send_response(HTTP_OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        shutil.copyfileobj(io.BytesIO(body), self.wfile, WRITE_CHUNK)


def running(url: str, html: bytes) -> bool:
    """이 포트에 이 HTML을 주는 대시보드 서버가 떠 있으면 True, 아무것도 없으면 False. 예전 대시보드 서버나 다른 것이 있으면 예외."""
    try:
        # 진행보고 84절 감사 8번: 시간을 넘기면 예외를 그대로 올린다
        with urllib.request.urlopen(url, timeout=RUNNING_TIMEOUT_S) as r:
            body = r.read()
    except urllib.error.URLError as e:
        if isinstance(e.reason, ConnectionRefusedError):
            return False
        raise
    if body != html:
        raise RuntimeError(f"{url}에 예전 대시보드 서버나 다른 프로그램이 떠 있어요. 검은 창을 닫거나 그 프로그램을 끄고 다시 여세요.")
    return True


class DashboardServer(ThreadingHTTPServer):
    # 185절: Windows의 SO_REUSEADDR는 이미 쓰는 포트에도 붙게 해 같은 포트에 서버 둘이 뜬다. 끄면 두 번째는 OSError
    allow_reuse_address = False


def serve(db_path: str, html_path: str, open_browser: bool, port: int, env_path: Path, settings_path: Path, tracking_path: Path) -> None:
    url = f"http://{HOST}:{port}/"
    html = Path(html_path).read_bytes()
    if running(url, html):
        print(f"이미 켜져 있음: {url}", flush=True)
        if open_browser:
            webbrowser.open(url)
        return
    Handler.db_path, Handler.html, Handler.env_path, Handler.settings_path = db_path, html, env_path, settings_path
    Handler.tracking_path = tracking_path  # 194절
    Handler.origin = url.rstrip("/")
    with DashboardServer((HOST, port), Handler) as server:
        print(url, flush=True)
        if open_browser:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="신고현황 대시보드 로컬 서버")
    parser.add_argument("db")
    parser.add_argument("html")
    parser.add_argument("--no-open", action="store_true", help="브라우저를 열지 않는다(검사용)")
    parser.add_argument("--port", type=int, default=PORT, help="검사용 포트(기본은 server.json)")
    parser.add_argument("--env", type=Path, help="LLM 키 파일(기본은 HTML과 같은 폴더의 .env)")
    parser.add_argument("--settings", type=Path, help="저장 폴더 설정 파일(기본은 HTML과 같은 폴더의 settings.json)")
    parser.add_argument("--tracking", type=Path, help="194절 수정 효과 추적 기록 파일(기본은 HTML과 같은 폴더의 tracking.json)")
    args = parser.parse_args()
    html_path = Path(args.html)
    serve(args.db, args.html, not args.no_open, args.port, args.env or html_path.with_name(ENV_FILE_NAME),
          args.settings or html_path.with_name(SETTINGS_FILE_NAME), args.tracking or html_path.with_name(TRACKING_FILE_NAME))
