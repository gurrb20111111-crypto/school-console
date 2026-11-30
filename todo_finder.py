"""쿨메신저 받은 메시지 → 날짜가 적힌 할 일 찾기 → 바탕화면 캘린더(DesktopCal)에 한 줄씩 넣기.

1) 쿨메신저: %LOCALAPPDATA%\\CoolMessenger\\Memo\\<이름>.udb (암호화 없는 SQLite, WAL).
   앱이 잠그고 있어 -wal/-shm까지 임시 폴더로 복사해 읽고 곧바로 지운다(읽기만).
   표 구조는 공개 도구 Engccer/school-work-automation(MIT)의 실측 기록을 따랐다.
2) 날짜 찾기: 외부 AI 없이 PC 안에서 규칙으로. '12월 11일(금)', '11.27.(목)', '2026. 12. 8.', '12/11',
   '내일', '다음 주 수요일' 등. 연도가 없으면 받은 날짜에 가장 가까운 해로 본다. '~까지'는 마감으로 표시.
3) 캘린더: DesktopCal이 제공하는 공식 AI 통로(desktopcal-mcp.exe → \\\\.\\pipe\\DesktopCalAiMcp-v1)의
   items_append_line(날짜 칸에 한 줄 추가) / items_get / item_line_delete 만 쓴다. 캘린더 파일을 직접 고치지 않는다.
   캘린더 설정에서 'AI 접근'을 켜 둬야 한다. 쓰기가 확인 대기(pending_confirmation)로 오면
   선생님이 콘솔에서 이미 고르고 누른 것이므로 event_confirm(accept)으로 확정한다.
추가한 줄은 기록 파일(todo_added.json)에 남겨 같은 할 일을 두 번 넣지 않고, 되돌리기(그 줄 삭제)에 쓴다.
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import date, datetime, timedelta

CM_DIR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CoolMessenger", "Memo")
DCAL_MCP = os.path.join(os.environ.get("APPDATA", ""), "CalendarTask", "desktopcal-mcp.exe")
QUOTE_MARK = "님이 보낸글"
WEEK = "월화수목금토일"


# ───────────────────────── 1) 쿨메신저 읽기 ─────────────────────────

def find_cm_db(owner=None):
    """본인 DB: 이름이 owner면 그것, 아니면 가장 최근에 바뀐 .udb (옛 사용자 DB가 같이 있을 수 있음)."""
    if not os.path.isdir(CM_DIR):
        return None
    dbs = [os.path.join(CM_DIR, f) for f in os.listdir(CM_DIR) if f.endswith(".udb")]
    if owner:
        for p in dbs:
            if os.path.basename(p)[:-4] == owner:
                return p
    if not dbs:
        return None

    def mtime(p):
        return max(os.path.getmtime(x) for x in (p, p + "-wal") if os.path.exists(x))
    return max(dbs, key=mtime)


FORWARD_MARK = "보낸 메시지 전달 >>"


def strip_quote(text):
    """회신·전달에 붙은 원문('…님이 보낸글 >> 일시', '…님의 보낸 메시지 전달 >> 일시' 줄부터)을 잘라 낸다."""
    text = text or ""
    cut = [i for i in (text.find(QUOTE_MARK), text.find(FORWARD_MARK)) if i >= 0]
    if not cut:
        return text
    i = min(cut)
    return text[:text.rfind("\n", 0, i) + 1]


def read_messages(days, owner=None):
    """최근 days일 받은 메시지 → [{key, sender, when(datetime), title, text}] (오래된 것 먼저)."""
    src = find_cm_db(owner)
    if not src:
        raise RuntimeError("쿨메신저 메시지 파일을 못 찾았습니다 ({})".format(CM_DIR))
    since = (datetime.now() - timedelta(days=days)).strftime("%Y/%m/%d %H:%M")
    tmp = tempfile.mkdtemp(prefix="cm_")
    out = []
    try:
        base = os.path.join(tmp, "m.udb")
        for suf in ("", "-wal", "-shm"):
            if os.path.exists(src + suf):
                with open(src + suf, "rb") as f, open(base + suf, "wb") as o:
                    shutil.copyfileobj(f, o)
        con = sqlite3.connect(base)
        cur = None
        try:
            cur = con.execute("select MessageKey, Sender, ReceiveDate, Title, MessageText from tbl_recv "
                              "where ReceiveDate >= ? order by ReceiveDate", (since,))
            for key, sender, when, title, text in cur:
                m = re.match(r"(\d{4})/(\d{2})/(\d{2}) (\d{2}):(\d{2})", when or "")
                if not m:
                    continue
                dt = datetime(*map(int, m.groups()))
                out.append({"key": str(key), "sender": re.sub(r"\(.*\)$", "", sender or "").strip(),
                            "when": dt, "title": (title or "").strip(), "text": strip_quote(text)})
        finally:
            if cur is not None:
                cur.close()
            con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)       # 교직원 메시지 사본은 남기지 않는다
    return out


# ───────────────────────── 2) 날짜·할 일 찾기 ─────────────────────────

WD = r"\(\s*(?:월|화|수|목|금|토|일)\s*\)"
P_FULL = re.compile(r"(20\d\d)\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})\s*[.일]?\s*(?:" + WD + r")?")
P_KOR = re.compile(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*(?:" + WD + r")?")
P_SLASH = re.compile(r"(?<![\d/.])(\d{1,2})\s*/\s*(\d{1,2})(?![\d/])\s*(?:" + WD + r")?")
# 11.27.(목) / 11. 27.(목) / 11.27(목) / 11.27.까지 — '1.2' 같은 번호와 헷갈리지 않게 요일이나 '까지·부터·~'가 붙어야 날짜로 본다
P_DOT = re.compile(r"(?<![\d.])(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?\s*(?=" + WD + r"|\s*(?:까지|부터|~|∼|-\s*\d))(?:" + WD + r")?")
P_REL = re.compile(r"(오늘|내일|모레|(?:이번|다음)\s*주\s*(월|화|수|목|금|토|일)요일?)\s*(?:" + WD + r")?")
P_DEAD = re.compile(r"까지|마감|기한|제출")
RANGE_GAP = re.compile(r"^\s*(?:~|∼|-|부터)\s*")


def _year_for(m, d, ref):
    """연도 없는 날짜 → 받은 날에 가장 가까운 해."""
    best = None
    for y in (ref.year - 1, ref.year, ref.year + 1):
        try:
            c = date(y, m, d)
        except ValueError:
            continue
        if best is None or abs((c - ref).days) < abs((best - ref).days):
            best = c
    return best


def _find_dates(line, ref):
    """한 줄 → [(시작 위치, 끝 위치, date)]  (겹치는 표현은 앞의 규칙이 이긴다)"""
    found, taken = [], []

    def free(a, b):
        return all(b <= x or a >= y for x, y in taken)

    for pat, kind in ((P_FULL, "full"), (P_KOR, "md"), (P_DOT, "md"), (P_SLASH, "md")):
        for m in pat.finditer(line):
            if not free(m.start(), m.end()):
                continue
            try:
                if kind == "full":
                    dt = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                else:
                    mo, dd = int(m.group(1)), int(m.group(2))
                    if not (1 <= mo <= 12 and 1 <= dd <= 31):
                        continue
                    dt = _year_for(mo, dd, ref)
                    if dt is None:
                        continue
            except ValueError:
                continue
            found.append((m.start(), m.end(), dt)); taken.append((m.start(), m.end()))
    for m in P_REL.finditer(line):
        if not free(m.start(), m.end()):
            continue
        w = m.group(1)
        if w == "오늘":
            dt = ref
        elif w == "내일":
            dt = ref + timedelta(days=1)
        elif w == "모레":
            dt = ref + timedelta(days=2)
        else:
            target = WEEK.index(m.group(2))
            monday = ref - timedelta(days=ref.weekday())
            if "다음" in w:
                monday += timedelta(days=7)
            dt = monday + timedelta(days=target)
        found.append((m.start(), m.end(), dt)); taken.append((m.start(), m.end()))
    return sorted(found)


def _clean(s):
    s = re.sub(r"^[\s\-–·•*#>▶▷○●◎□■◆◇※☞👉✔✅]+", "", s)                # 머리 기호
    s = re.sub(r"^(?:\d{1,2}|[가-하])\s*[.)]\s*(?:\d{1,2}\s*\)\s*)?", "", s)   # 번호 '1.' '가.' '1)'
    s = re.sub(r"^[\s\-–·•*]+", "", s)
    s = re.sub(r"\s+", " ", s).strip(" :,-~∼")
    # 짝 안 맞는 괄호만 걷는다 — '초등] 15:30' → '초등 15:30', '208(변동)'의 닫는 괄호는 살림
    for op, cl in (("(", ")"), ("[", "]")):
        if s.count(op) < s.count(cl):
            s = s.replace(cl, " ", s.count(cl) - s.count(op))
        elif s.count(op) > s.count(cl):
            s = s[::-1].replace(op, " ", s.count(op) - s.count(cl))[::-1]
    return re.sub(r"\s+", " ", s).strip(" :,-~∼")


def _strip_dates(line, spans):
    out, last = "", 0
    for a, b, _d in spans:
        out += line[last:a] + " "
        last = b
    out += line[last:]
    out = re.sub(r"\(\s*\)", " ", out)
    out = re.sub(r"(?:^|\s)(?:~|∼|부터|까지)(?=\s|$)", " ", out)
    out = re.sub(r"(^|\s)(?:까지|부터)(?=[가-힣])", r"", out)          # '11월 30일(월)까지도장판을' → '도장판을'
    out = re.sub(r"\s+\.\s+", " ", out)
    out = re.sub(r"\s*(?:은|는|이|가)\s+(?:입니다|이에요|예요)\.?", "", out)      # '제출일은 (날짜)입니다' → '제출일'
    out = re.sub(r"\s+(?:에|에는|까지는)\s+", " ", out)
    out = re.sub(r"(?:마감\s*)?(?:날짜|일시|일자|기한)\s*[:：]?\s*$", "마감", out.strip()) if re.search(r"(?:날짜|일시|일자|기한)\s*[:：]?\s*$", out.strip()) else out
    return _clean(out)


# ── 요약: '주제 — 할 일' (2026-11-30) ──
#  쿨메신저 '제목'은 대개 본문 첫머리(인사말)라 주제가 아니다. 인사·자기소개·'알립니다' 줄을 건너뛴
#  첫 줄을 주제로 보고, 날짜 줄에서는 받는 사람·높임말을 걷어 할 일만 남겨 둘을 합친다.
GREET = re.compile(r"^(?:안녕하(?:세요|십니까)|좋은\s*아침|선생님(?:들)?[,!~.^ ]*$|감사합니다|고맙습니다|수고)")
BOILER = re.compile(r"(?:알립니다|알려\s*드립니다|안내\s*(?:해\s*)?드립니다|안내합니다|읽어\s*주세요|전달\s*드립니다|입니다)[.!~^ ]*$")
POLITE_END = re.compile(r"\s*(?:을|를)?\s*(?:부탁\s*드립니다|부탁\s*드려요|부탁해요|"
                        r"(?:해\s*)?주시면\s*(?:감사|고맙)하겠습니다|(?:해\s*)?주시기\s*(?:를\s*)?(?:바랍니다|부탁드립니다)|"
                        r"바랍니다|해\s*주세요|주세요|알려\s*드립니다|알립니다|안내\s*(?:해\s*)?드립니다|드립니다|입니다|합니다)"
                        r"[\s.!~^]*$")
ADDRESSEE = re.compile(r"^(?:[\d,\s학년]*(?:담임|교과|부장|전체|모든)?\s*선생님(?:들)?\s*(?:께서는|께서|께|은|는|들은)\s*)")
FILLER = re.compile(r"^(?:다름이\s*아니라|다름\s*아니오라|혹시|참고로)\s*,?\s*")


def _plain(s):
    return re.sub(r"[^가-힣A-Za-z0-9]", "", s or "")


def _tidy(s):
    s = re.sub(r"[\^~]{2,}|\^\^|ㅠ+|ㅜ+|ㅎ+|ㅋ+", " ", s or "")
    s = re.sub(r"\s+", " ", s).strip(" .,!~:")
    return s


def _topic_clean(s):
    s = _clean(s)
    s = re.sub(r"^[\[<【(]\s*|\s*[\]>】)]\s*$", "", s)
    s = FILLER.sub("", s)
    s = POLITE_END.sub("", _tidy(s))
    s = re.sub(r"\s*(?:관련(?:하여)?|에\s*대(?:해|한))\s*$", "", s)
    return _tidy(s)


DEPT_PREFIX = re.compile(r"^[가-힣A-Za-z0-9]+?(?:부|계|팀|실|과|위원회)?\s*(?:에서|에서는)\s+")


def _topic_from_line(raw):
    """한 줄 → 주제 후보. 인사·자기소개·부서 이름·받는 사람만 있는 줄이면 ''."""
    raw = re.sub(r"\s*\((?![^()]*\)\s*\S)[^()]*\)?\s*$", "", raw).strip()   # 끝의 '(큰 창으로 보세요' 같은 덧말
    if re.search(r"안녕하(?:세요|십니까)", raw) and len(_plain(re.sub(r".*안녕하(?:세요|십니까)[?!.~^ ]*", "", raw))) < 4:
        return ""                                                   # '1,2,3학년 담임선생님들 안녕하세요?'
    if GREET.match(raw) or re.match(r"^\(.*\)$", raw) or "첨부" in raw:
        return ""
    if re.search(r"입니다[.!~^ ]*$", raw) and len(_plain(raw)) <= 20:   # '생활교육부 ○○○입니다.' 자기소개
        return ""
    if re.match(r"^[*\-=_#~]{5,}$", raw):
        return ""
    t = raw
    if BOILER.search(t):                                           # '학교평가 관련하여 안내드립니다' → '학교평가'
        t = BOILER.sub("", t)
        t = re.sub(r"\s*(?:관련(?:하여)?|에\s*대(?:하여|해))\s*$", "", t)
        t = re.sub(r"[가-힣]{2,4}\s*$", lambda m: "" if re.search(r"담당\s*[가-힣]{2,4}$", t) else m.group(0), t)
    if re.search(r"제가|저희가|메시지|보내\s*드리|드리고자|드렸습|하고자|성공적으로|덕분에|감사|수고|바쁘|도움이", raw):
        return ""                                                   # 인사·경위 문장은 주제가 아님
    t = DEPT_PREFIX.sub("", _clean(t))
    t = _topic_clean(t)
    if re.search(r"(?:습니다|었다|했다|해요|어요|네요|군요|고자|는데|지만)$", t):
        return ""
    if re.fullmatch(r"(?:앞으로의|이번\s*주|다음\s*주|몇\s*가지|주요)?\s*(?:일정|안내|공지|알림|사항|내용)(?:\s*사항)?", t):
        return ""                                                   # '앞으로의 일정', '몇 가지 일정' 같은 빈 주제
    if re.search(r"(?:에서|께|님|선생님들?|담당|부|계|팀)$", t) or len(_plain(t)) < 4:
        return ""                                                   # '고사계에서', '담임선생님께', '생활교육 담당 …'
    return t[:40]


def message_topic(msg, ref):
    """메시지의 주제 한 구절. 못 찾으면 ''.
       인사·부서 소개를 건너뛴 첫 줄이 날짜 줄이면(일정 목록 등) 주제를 두지 않고 줄마다 따로 쓴다."""
    title = (msg.get("title") or "").strip()
    text = msg.get("text") or ""
    auto = _plain(text).startswith(_plain(title)[:20]) if title else True     # 제목이 본문 첫머리면 자동 제목
    if title and not auto:
        t = _topic_from_line(re.sub(r"\s*\(.*$", "", title) or title)
        if t:
            return t
    for raw in [ln.strip() for ln in text.replace("\r", "").split("\n") if ln.strip()][:6]:
        if re.match(r"^\s*[\d가-하]?\s*[).]?\s*[^:：]{1,8}[:：]", raw):    # '제출 장소: …' 항목 줄
            continue
        if _find_dates(raw, ref):
            return ""
        t = _topic_from_line(raw)
        if t:
            return t
    return ""


def _action_clean(s):
    s = ADDRESSEE.sub("", _clean(s))
    s = FILLER.sub("", s)
    s = POLITE_END.sub("", _tidy(s))
    s = re.sub(r"\s*(?:이|가)\s*마감$", " 마감", s)
    return _tidy(s)


def _compose(topic, action, dead):
    a, t = action, topic
    if len(_plain(a)) < 4:
        a = ""
    if t and a:
        tt = [w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", t)]
        shared = sum(1 for w in tt if w in a)
        if tt and shared / len(tt) >= 0.5:            # 할 일 줄이 이미 주제를 담고 있음
            text = a
        else:
            tw, aw = t.split(), a.split()
            if tw and aw and tw[-1] == aw[-1]:         # '도장판 제출 — …생활교육부로 제출' → 끝말 한 번만
                a = " ".join(aw[:-1])
            text = "{} — {}".format(t, a) if a else t
    else:
        text = t or a
    if dead and text and "마감" not in text and "까지" not in text:
        text += " (마감)"
    return text


def find_todos(messages, include_past=False, today=None):
    """메시지들 → 할 일 후보 [{date, text, deadline, sender, when, key, line}] (날짜순)."""
    today = today or date.today()
    out, seen = [], set()
    for msg in messages:
        ref = msg["when"].date()
        topic = message_topic(msg, ref)
        lines = [ln for ln in (msg["text"] or "").replace("\r", "").split("\n")]
        for i, raw in enumerate(lines):
            line = raw.strip()
            if not line or len(line) > 300:
                continue
            spans = _find_dates(line, ref)
            if not spans:
                continue
            # '12월 8일 ~ 12월 10일' 같은 기간은 첫 날 하나로 묶고 끝 날을 글에 남긴다
            groups, j = [], 0
            while j < len(spans):
                a, b, d = spans[j]
                end = None
                if j + 1 < len(spans) and RANGE_GAP.match(line[b:spans[j + 1][0]] + " ") and \
                        len(line[b:spans[j + 1][0]].strip()) <= 3:
                    end = spans[j + 1][2]
                    j += 1
                groups.append((d, end))
                j += 1
            body = _action_clean(_strip_dates(line, spans))
            ctx = body
            if not topic and len(re.sub(r"[^가-힣A-Za-z]", "", ctx)) < 10:   # 주제가 없고 뜻이 짧으면 윗줄을 붙인다
                for k in range(i - 1, max(-1, i - 5), -1):
                    prev = _clean(lines[k]).strip()
                    # '제출 장소: …' 같은 항목 줄은 건너뛰고 제목 줄을 찾는다
                    if prev and not _find_dates(prev, ref) and not re.match(r"^[^:：]{1,8}[:：]", prev)                             and not re.search(r"감사|수고|바쁘|안녕|부탁", prev):
                        ctx = (prev + " " + body).strip()
                        break
            dead = bool(P_DEAD.search(line))
            ctx = _compose(topic, ctx, dead) if topic else (ctx or _topic_clean(msg["title"]))
            for d, end in groups:
                last = end or d
                if not include_past and last < today:
                    continue
                txt = ctx[:70]
                if len(_plain(txt)) < 4 or GREET.match(txt) or re.fullmatch(r"[\s\w]*안녕하(?:세요|십니까)[\s\w?!.~^]*", txt):
                    continue
                if end:
                    txt += " (~{}/{})".format(end.month, end.day)
                if dead and "마감" not in txt and "까지" not in txt and not topic:
                    txt += " 마감"
                key = (d.isoformat(), re.sub(r"\s+", "", txt))
                if key in seen:
                    continue
                seen.add(key)
                out.append({"date": d, "text": txt, "deadline": dead, "sender": msg["sender"],
                            "when": msg["when"], "key": msg["key"], "line": line[:160]})
    out.sort(key=lambda r: (r["date"], r["when"]))
    return out


# ───────────────────────── 3) 캘린더 (DesktopCal 공식 AI 통로) ─────────────────────────

class CalError(Exception):
    pass


DCAL_DB = os.path.join(os.environ.get("APPDATA", ""), "CalendarTask", "Db", "calendar.db")


def token_from_calendar_db(path=DCAL_DB):
    """캘린더가 'AI 작업 플랫폼'을 켤 때 만든 전용 자격 증명(setting_table.sys_aimcp_token)을 읽는다.
       캘린더 파일은 사본으로만 읽고 사본은 바로 지운다. 값은 어디에도 찍지 않는다."""
    if not os.path.exists(path):
        return ""
    tmp = tempfile.mkdtemp(prefix="dc_")
    try:
        base = os.path.join(tmp, "c.db")
        for suf in ("", "-wal", "-shm"):
            if os.path.exists(path + suf):
                with open(path + suf, "rb") as f, open(base + suf, "wb") as o:
                    shutil.copyfileobj(f, o)
        con = sqlite3.connect(base)
        try:
            row = con.execute("select st_sval from setting_table where st_name='sys_aimcp_token' "
                              "order by st_mdate desc limit 1").fetchone()
        finally:
            con.close()
        return (row[0] or "").strip() if row else ""
    except Exception:
        return ""
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class DesktopCal:
    """desktopcal-mcp.exe 를 띄워 MCP(JSON-RPC, 줄 단위)로 말한다."""

    def __init__(self, exe=DCAL_MCP, token=None):
        if not os.path.exists(exe):
            raise CalError("캘린더 프로그램(DesktopCal)의 desktopcal-mcp.exe를 못 찾았습니다: " + exe)
        flags = 0x08000000 if os.name == "nt" else 0              # CREATE_NO_WINDOW
        env = dict(os.environ)
        token = token or token_from_calendar_db()
        if token:                                                  # 'AI 작업 플랫폼 > 연결 설정 복사'에 든 전용 자격 증명
            env["DESKTOPCAL_AIMCP_TOKEN"] = token
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, creationflags=flags, env=env)
        self._id = 0
        self._rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                 "clientInfo": {"name": "school-console", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, obj):
        self.p.stdin.write(json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n")
        self.p.stdin.flush()

    def _rpc(self, method, params):
        self._id += 1
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise CalError("캘린더 연결이 끊겼습니다")
            try:
                msg = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            if msg.get("id") == self._id:
                if "error" in msg:
                    raise CalError(str(msg["error"].get("message")))
                return msg.get("result") or {}

    def call(self, name, args):
        res = self._rpc("tools/call", {"name": name, "arguments": args})
        text = "".join(c.get("text", "") for c in res.get("content") or [] if c.get("type") == "text")
        try:
            data = json.loads(text) if text else {}
        except ValueError:
            data = {"text": text}
        if isinstance(data, dict) and data.get("error"):
            e = data["error"]
            code = e.get("code", "") if isinstance(e, dict) else ""
            msg = e.get("message", "") if isinstance(e, dict) else str(e)
            hint = {"FEATURE_DISABLED": " — 캘린더 메뉴의 'AI 작업 플랫폼'에서 'AI 앱이 일정을 기록하도록 허용'을 켜 주세요",
                    "CALENDAR_NOT_RUNNING": " — 바탕화면 캘린더 프로그램을 켜 주세요",
                    "QUOTA_EXCEEDED": " — 캘린더 무료판의 하루 쓰기 한도를 다 썼습니다(자정에 초기화)"}.get(code, "")
            if not hint and "quota" in (msg or "").lower():
                hint = " — 캘린더 무료판의 하루 쓰기 한도를 다 썼습니다(자정에 초기화)"
            if not hint and "token" in (msg or "").lower():
                hint = " — 캘린더 'AI 작업 플랫폼'이 켜져 있는지 보세요"
            raise CalError("{}{}".format(msg or code, hint))
        # 쓰기가 확인 대기로 오면, 선생님이 콘솔에서 이미 고르고 누른 것이므로 확정한다
        if isinstance(data, dict) and (data.get("pending_confirmation") or data.get("confirm_token")):
            tok = data.get("confirm_token") or (data.get("pending_confirmation") or {}).get("confirm_token")
            if tok:
                return self.call("event_confirm", {"confirm_token": tok, "accept": True})
        return data

    def lines(self, d):
        r = self.call("items_get", {"date": d.isoformat()})
        ls = r.get("lines")
        if isinstance(ls, list):
            return [x if isinstance(x, str) else (x.get("text") or "") for x in ls]
        return [x for x in (r.get("text") or "").split("\n") if x.strip()]

    def append(self, d, text):
        text = re.sub(r"[\r\n]+", " ", text).strip()
        return self.call("items_append_line", {"date": d.isoformat(), "text": text})

    def delete_text(self, d, text):
        """그 날 칸에서 글자가 같은 줄을 찾아 지운다. → 지웠는지"""
        for i, ln in enumerate(self.lines(d)):
            if _norm_line(ln) == _norm_line(text):
                self.call("item_line_delete", {"date": d.isoformat(), "line_index": i})
                return True
        return False

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(3)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass


def token_from_config_text(text):
    """'AI 작업 플랫폼 > 연결 설정 복사'로 복사한 MCP 설정 글에서 전용 자격 증명만 꺼낸다."""
    m = re.search(r'DESKTOPCAL_AIMCP_TOKEN"?\s*[:=]\s*"?([A-Za-z0-9_\-.+/=]{8,})', text or "")
    return m.group(1) if m else ""


def _norm_line(s):
    s = re.sub(r"^\s*(?:[-*+]\s+|\d+\.\s+)?(?:\[[ xX]\]\s*)?", "", s or "")
    s = s.replace("~~", "")
    return re.sub(r"\s+", "", s)


# ───────────────────────── 기록 (중복 방지·되돌리기) ─────────────────────────

def load_log(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_log(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows[-2000:], f, ensure_ascii=False, indent=1)


def already(log, d, text):
    k = (d.isoformat(), _norm_line(text))
    return any((r.get("date"), _norm_line(r.get("text", ""))) == k and not r.get("undone") for r in log)
