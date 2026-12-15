"""신고현황 대시보드 HTML에 [10개 학교 보정본 / 원본] 전환 토글, 소수점 포맷 보정,
GitHub Pages 정적 모드 어댑터를 적용해 로컬 HTML과 docs/index.html을 함께 생성한다.

사용:
    python -X utf8 src/build_pages.py <원본_HTML> <출력_로컬_HTML> <출력_docs_index_HTML>
"""

import sys
from pathlib import Path

MODE_BAR_HTML = r"""<style id="rd-mode-bar-style">
#rd-mode-bar{position:sticky;top:0;z-index:9999;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;padding:8px 16px;background:#064431;color:#f3f7f5;font-family:-apple-system,BlinkMacSystemFont,"Pretendard","Malgun Gothic",sans-serif;font-size:13px;line-height:1.4;border-bottom:1px solid rgba(255,255,255,.14);box-shadow:0 2px 8px rgba(0,0,0,.12)}
#rd-mode-bar .rdm-left{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
#rd-mode-bar .rdm-title{font-weight:700;letter-spacing:-.01em;color:#ffffff;display:flex;align-items:center;gap:6px}
#rd-mode-bar .rdm-seg{display:inline-flex;background:rgba(255,255,255,.12);padding:2px;border-radius:8px;gap:2px}
#rd-mode-bar .rdm-btn{border:0;background:transparent;color:#d6e6df;padding:5px 11px;border-radius:6px;font-size:12.5px;font-weight:600;cursor:pointer;transition:all .15s ease;font-family:inherit}
#rd-mode-bar .rdm-btn:hover{background:rgba(255,255,255,.12);color:#fff}
#rd-mode-bar .rdm-btn[aria-pressed="true"]{background:#ffffff;color:#064431;box-shadow:0 1px 3px rgba(0,0,0,.18)}
#rd-mode-bar .rdm-right{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
#rd-mode-bar .rdm-note{font-size:12px;color:#d8ebe3}
#rd-mode-bar .rdm-note b{color:#ffffff}
#rd-mode-bar .rdm-pill{display:inline-block;padding:2px 7px;border-radius:999px;font-size:11px;font-weight:700;background:#10b981;color:#042f23}
#rd-mode-bar .rdm-pill--warn{background:#f59e0b;color:#2b1800}
#rd-mode-bar .rdm-info-btn{border:1px solid rgba(255,255,255,.35);background:rgba(255,255,255,.08);color:#fff;padding:4px 10px;border-radius:6px;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit}
#rd-mode-bar .rdm-info-btn:hover{background:rgba(255,255,255,.18)}
#rd-audit-modal{position:fixed;inset:0;z-index:10000;background:rgba(4,24,17,.62);display:none;align-items:center;justify-content:center;padding:16px;font-family:-apple-system,BlinkMacSystemFont,"Pretendard","Malgun Gothic",sans-serif}
#rd-audit-modal.open{display:flex}
#rd-audit-dialog{background:#fff;color:#111827;max-width:760px;width:100%;max-height:86vh;overflow:auto;border-radius:14px;box-shadow:0 20px 50px rgba(0,0,0,.32);padding:22px 24px}
#rd-audit-dialog h3{margin:0 0 8px;font-size:17px;color:#064431}
#rd-audit-dialog p{margin:0 0 12px;font-size:13px;color:#374151;line-height:1.55}
#rd-audit-dialog table{width:100%;border-collapse:collapse;font-size:12.5px;margin:10px 0 14px}
#rd-audit-dialog th,#rd-audit-dialog td{border:1px solid #e5e7eb;padding:7px 9px;text-align:right}
#rd-audit-dialog th:first-child,#rd-audit-dialog td:first-child{text-align:left;font-weight:600}
#rd-audit-dialog th{background:#f3f8f6;color:#064431}
#rd-audit-dialog ul{margin:0 0 14px;padding-left:18px;font-size:12.5px;color:#374151;line-height:1.6}
#rd-audit-dialog .rdm-close{border:0;background:#064431;color:#fff;padding:7px 14px;border-radius:8px;font-size:13px;font-weight:600;cursor:pointer;float:right}
</style>
<div id="rd-mode-bar" role="region" aria-label="데이터 보정 모드 전환">
  <div class="rdm-left">
    <span class="rdm-title">데이터 기준</span>
    <div class="rdm-seg" role="group" aria-label="데이터셋 선택">
      <button type="button" class="rdm-btn" id="rdm-btn-corrected">10개 학교 보정본 (권장)</button>
      <button type="button" class="rdm-btn" id="rdm-btn-raw">원본 (전체 학교 신고)</button>
    </div>
    <span class="rdm-pill" id="rdm-pill"></span>
  </div>
  <div class="rdm-right">
    <span class="rdm-note" id="rdm-note"></span>
    <button type="button" class="rdm-info-btn" id="rdm-info-open">보정 상세</button>
  </div>
</div>
<div id="rd-audit-modal" role="dialog" aria-modal="true" aria-labelledby="rdm-modal-title">
  <div id="rd-audit-dialog">
    <h3 id="rdm-modal-title">신고현황 대시보드 데이터 보정 내역 (EDA · SQL 덤프 검증 반영)</h3>
    <p>원본 <code>activity.duckdb</code>는 투표 데이터가 <b>10개 표본 학교</b>(실유저 4,830명)만 존재하는데 신고·출석 데이터는 <b>전체 3,196개 학교</b> 유저가 그대로 포함되어 있어, 투표 대비 신고율이 약 <b>200배 과대계상</b>되고 투표 기능 사용률이 <b>0.3%</b>로 왜곡되는 모수 불일치가 있었습니다.</p>
    <table>
      <thead><tr><th>지표 (비교 항목)</th><th>원본 대시보드 (5/1~6/30)</th><th>10개 학교 보정본 (5/4~6/30)</th><th>EDA 검증치 (5/4~24.5/5)</th></tr></thead>
      <tbody>
        <tr><td>전체 투표 대비 신고율</td><td>3.639% (42,163 / 1,158,745)</td><td><b>0.018%</b> (193 / 1,085,779)</td><td>0.018% (194 / 1,096,275)</td></tr>
        <tr><td>여학생 (F) 신고율</td><td>4.549% (28,599 / 628,661)</td><td><b>0.018%</b> (108 / 587,577)</td><td>0.018% (109 / 592,144)</td></tr>
        <tr><td>남학생 (M) 신고율</td><td>2.559% (13,564 / 530,084)</td><td><b>0.017%</b> (85 / 498,202)</td><td>0.017% (85 / 504,131)</td></tr>
        <tr><td>여학생 · 체취 신고율</td><td>21.025% (1,038 / 4,937)</td><td><b>0.110%</b> (5 / 4,562)</td><td>0.109% (5 / 4,591)</td></tr>
        <tr><td>여학생 · 유머 신고율</td><td>7.343% (411 / 5,597)</td><td><b>0.019%</b> (1 / 5,347)</td><td>0.019% (1 / 5,410)</td></tr>
        <tr><td>남학생 · 체취 신고율</td><td>13.192% (546 / 4,139)</td><td><b>0.156%</b> (6 / 3,841)</td><td>0.155% (6 / 3,867)</td></tr>
        <tr><td>6월 투표 기능 사용률</td><td>0.8% (1,872 / 228,446명)</td><td><b>83.4%</b> (1,835 / 2,201명)</td><td>동일 10개 학교 모수</td></tr>
      </tbody>
    </table>
    <ul>
      <li><b>10개 학교 동일 모수 일치</b>: 원본 SQL 덤프에서 투표 기록이 존재하는 10개 학교 전체 유저(5,090명)로 투표·신고·출석 모수를 일치시켰습니다.</li>
      <li><b>공통 제외 유저 반영</b>: DB에 저장되어 있었으나 기존 집계에서 누락된 <code>is_excluded_reporter='True'</code>(총 신고 1~2건 &amp; 모두 '그냥 싫어'인 8,794명)를 제외했습니다.</li>
      <li><b>분석 기간 및 기준값 조정</b>: EDA 시작일(<code>2023-05-04</code>) 이전(5/1~5/3) 데이터를 제외하고, 조치·추적 신고율 기준을 과대계상 기준(<code>5%</code>)에서 보정본 기준(<code>0.1%</code>, 평균의 약 5.6배, 대상 64개 질문)으로 재조정했습니다.</li>
      <li><b>시연용 더미 안내</b>: 추적·A/B 실험 탭 시연을 위한 <code>[더미]</code> 질문 100개는 현황 집계에서 자동 분리되어 있습니다.</li>
    </ul>
    <button type="button" class="rdm-close" id="rdm-info-close">닫기</button>
    <div style="clear:both"></div>
  </div>
</div>
<script id="rd-mode-bootstrap">
(function(){
  const params = new URLSearchParams(location.search);
  const mode = params.get("mode") === "raw" ? "raw" : "corrected";
  window.__RD_MODE = mode;
  const host = location.hostname;
  window.__RD_IS_STATIC = location.protocol !== "file:" && host !== "127.0.0.1" && host !== "localhost" && host !== "::1" && host !== "[::1]";

  const btnC = document.getElementById("rdm-btn-corrected");
  const btnR = document.getElementById("rdm-btn-raw");
  const pill = document.getElementById("rdm-pill");
  const note = document.getElementById("rdm-note");
  btnC.setAttribute("aria-pressed", mode === "corrected" ? "true" : "false");
  btnR.setAttribute("aria-pressed", mode === "raw" ? "true" : "false");

  if (mode === "corrected") {
    pill.textContent = "모수 보정 완료";
    pill.className = "rdm-pill";
    note.innerHTML = "10개 표본 학교 동일 모수 · 공통 제외 · 2023.05.04~ · 전체 신고율 <b>0.018%</b> · 조치 기준 <b>0.1%</b>";
  } else {
    pill.textContent = "모수 불일치 원본";
    pill.className = "rdm-pill rdm-pill--warn";
    note.innerHTML = "전체 3,196개교 신고 ÷ 10개교 투표(과대계상 비교용) · 미제외 · 조치 기준 <b>5%</b>";
  }

  function switchMode(next) {
    if (next === mode) return;
    const u = new URL(location.href);
    u.searchParams.set("mode", next);
    location.href = u.toString();
  }
  btnC.addEventListener("click", () => switchMode("corrected"));
  btnR.addEventListener("click", () => switchMode("raw"));

  const modal = document.getElementById("rd-audit-modal");
  document.getElementById("rdm-info-open").addEventListener("click", () => modal.classList.add("open"));
  document.getElementById("rdm-info-close").addEventListener("click", () => modal.classList.remove("open"));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.remove("open"); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") modal.classList.remove("open"); });

  // GitHub Pages / 정적 호스팅용 로컬 스토리지 + 브라우저 CSV 다운로드 어댑터
  const STORAGE_KEY = "rd-static-tracking-v1-" + mode;
  function getLimit() {
    return {
      impressions: 100,
      reportRate: mode === "raw" ? 0.05 : 0.001,
      earlyImpressions: 30,
      ab: { controlRatio: 0.2, maxConcurrent: 10, severeReason: "불쾌한 질문 내용", severeShare: 0.3, alpha: 0.05 }
    };
  }
  function loadItems() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch { return []; }
  }
  function saveItems(items) {
    items.sort((a, b) => String(a.rq).localeCompare(String(b.rq)));
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(items)); } catch {}
    return { items, limit: getLimit() };
  }
  function kstNow() {
    const d = new Date(Date.now() + 9 * 3600 * 1000);
    return d.toISOString().slice(0, 19).replace("T", " ");
  }
  function abId(rq, at) {
    return "AB-" + rq + "-" + String(at).slice(0, 10).replace(/-/g, "");
  }
  function downloadCsv(filename, text) {
    const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 200);
  }
  window.__RD_STATIC_API = async function(path, body, ErrClass) {
    const clean = String(path).split("?")[0].replace(/^\/+/, "");
    if (clean === "llm") {
      return { enabled: { claude: false, gpt: false, gemini: false, grok: false } };
    }
    if (clean === "settings") {
      return { saveDir: "브라우저 다운로드 폴더 (GitHub Pages 정적 모드)" };
    }
    if (clean === "save-csv") {
      const stem = body && body.ab ? "신고-조치-실험결과-" : "신고-조치-";
      downloadCsv(stem + (body?.day || "export") + ".csv", body?.text || "");
      return { saved: true };
    }
    if (clean === "tracking") {
      if (!body) return { items: loadItems(), limit: getLimit() };
      const ab = Boolean(body.ab);
      const others = loadItems().filter((i) => i.rq !== body.rq);
      const limit = getLimit();
      if (ab && others.filter((i) => i.ab && i.state === "실험 중").length >= limit.ab.maxConcurrent) {
        throw new ErrClass(`동시에 진행할 수 있는 A/B 실험은 ${limit.ab.maxConcurrent}개까지예요.`, 409);
      }
      const next = ab
        ? { rq: body.rq, at: body.at, before: body.before, after: body.after, state: "실험 중", ab: true, abId: abId(body.rq, body.at) }
        : { rq: body.rq, at: body.at, before: body.before, after: body.after, state: "추적 중", ab: false };
      return saveItems([...others, next]);
    }
    if (clean === "tracking/state") {
      const items = loadItems();
      const idx = items.findIndex((i) => i.rq === body.rq && (i.state === "추적 중" || i.state === "실험 중"));
      if (idx < 0) throw new ErrClass("추적 중인 기록이 아니에요.", 400);
      items[idx] = { ...items[idx], state: body.state, endedAt: body.endedAt };
      if (body.reason) items[idx].reason = body.reason;
      if (body.abDays) items[idx].abDays = body.abDays;
      if (body.abNote) items[idx].abNote = String(body.abNote).trim();
      return saveItems(items);
    }
    if (clean === "tracking/delete") {
      return saveItems(loadItems().filter((i) => i.rq !== body.rq));
    }
    if (clean === "tracking/confirm") {
      const items = loadItems();
      const idx = items.findIndex((i) => i.rq === body.rq && i.state === "끝남" && !i.confirmedAt);
      if (idx < 0) throw new ErrClass("확인할 수 있는 추적 종료 기록이 아니에요.", 400);
      items[idx] = { ...items[idx], confirmedAt: kstNow() };
      return saveItems(items);
    }
    if (clean === "tracking/reflect") {
      const text = String(body?.text || "").replace(/^\ufeff/, "");
      const lines = text.split(/\r?\n/).filter((l) => l.trim());
      const times = {};
      for (let i = 0; i < lines.length; i++) {
        const parts = lines[i].split(/[,\t]/).map((s) => s.trim());
        if (i === 0 && parts[0] === "ID") continue;
        if (!parts[0]) continue;
        times[parts[0]] = parts[1] ? (parts[1].includes(" ") ? parts[1] : parts[1] + " 00:00:00") : null;
      }
      const items = loadItems();
      let saved = 0, auto = 0;
      const found = new Set();
      for (const item of items) {
        if (Object.prototype.hasOwnProperty.call(times, item.rq)) {
          found.add(item.rq);
          if (times[item.rq]) { item.reflectedAt = times[item.rq]; saved++; }
          else { delete item.reflectedAt; auto++; }
        }
      }
      const reply = saveItems(items);
      return { ...reply, saved, auto, skipped: Object.keys(times).length - found.size };
    }
    if (clean === "env" || clean === "env/delete" || clean === "suggest") {
      throw new ErrClass("LLM 문장 추천과 API 키 설정은 보안상 로컬 서버(대시보드-열기.cmd)에서만 사용할 수 있어요.", 400);
    }
    throw new ErrClass("정적 모드에서는 지원하지 않는 요청이에요.", 404);
  };
})();
</script>"""

REPLACEMENTS = [
    (
        '<body>\n<div id="root">',
        f'<body>\n{MODE_BAR_HTML}\n<div id="root">',
    ),
    (
        'Je=(o,h=1)=>`${(o*100).toFixed(h)}%`',
        'Je=(o,h=1)=>{const p=o*100;if(p>0&&p<1)return `${p.toFixed(p<0.1?3:2)}%`;return `${p.toFixed(h)}%`}',
    ),
    (
        'ja=o=>`${o>0?"+":""}${o.toFixed(1)}%p`',
        'ja=o=>{const a=Math.abs(o),d=a>0&&a<0.1?3:a>0&&a<1?2:1;return `${o>0?"+":""}${o.toFixed(d)}%p`}',
    ),
    (
        'Jl=100,qi=.05,Wi=3',
        'Jl=100,qi=window.__RD_MODE==="raw"?.05:.001,Wi=3',
    ),
    (
        'bn="month"',
        'bn=window.__RD_MODE==="raw"?"month":"quarter"',
    ),
    (
        'const a4=location.protocol==="file:"?l4():s4("activity.json")',
        'const a4=location.protocol==="file:"?l4():s4(window.__RD_MODE==="raw"?"activity-raw.json":"activity.json")',
    ),
    (
        'async function tt(o,h){const u=await fetch(o,h&&{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(h)}).catch(w=>{throw w instanceof TypeError?new Br(E5):w});if(!u.ok&&!u.headers.get("Content-Type")?.startsWith("application/json"))throw new Br(`서버가 요청을 거절했어요(${u.status})`);const m=await u.json();if(!u.ok)throw new Br(m.error,u.status);return m}',
        'async function tt(o,h){const url=(o==="tracking"||o.startsWith("tracking/"))?`${o}?mode=${window.__RD_MODE}`:o;if(window.__RD_STATIC_API&&window.__RD_IS_STATIC){return window.__RD_STATIC_API(o,h,Br)}try{const u=await fetch(url,h&&{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(h)});const isJson=u.headers.get("Content-Type")?.startsWith("application/json");if(!u.ok&&!isJson){if(window.__RD_STATIC_API&&(u.status===404||u.status===405||u.status===501)){window.__RD_IS_STATIC=true;return window.__RD_STATIC_API(o,h,Br)}throw new Br(`서버가 요청을 거절했어요(${u.status})`)}if(!isJson&&window.__RD_STATIC_API){window.__RD_IS_STATIC=true;return window.__RD_STATIC_API(o,h,Br)}const m=await u.json();if(!u.ok)throw new Br(m.error,u.status);return m}catch(w){if(w instanceof Br)throw w;if(window.__RD_STATIC_API&&w instanceof TypeError){window.__RD_IS_STATIC=true;return window.__RD_STATIC_API(o,h,Br)}throw w instanceof TypeError?new Br(E5):w}}',
    ),
]


def patch_html(src_path: Path, out_paths: list[Path]) -> None:
    html = src_path.read_text(encoding="utf-8")
    for idx, (target, replacement) in enumerate(REPLACEMENTS, 1):
        cnt = html.count(target)
        if cnt != 1:
            raise RuntimeError(f"Replacement #{idx} matched {cnt} times (expected 1): {target[:80]!r}")
        html = html.replace(target, replacement, 1)
    for out in out_paths:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8", newline="\n")
        print(f"Wrote {out} ({len(html):,} chars)")


if __name__ == "__main__":
    src = Path(sys.argv[1])
    outs = [Path(p) for p in sys.argv[2:]]
    patch_html(src, outs)
