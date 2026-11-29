"""나이스 복무(근무상황) 신청 창 채우기 — '승인요청'은 선생님이 누른다.

흐름: 나이스 [복무 > 개인근무상황관리] → [신청] → '근무상황신청' 창의
      대분류·소분류 → 신청기간(시작·종료일) → 시작·종료 시각 → 연락처 → 사유 (→ 육아시간이면 자녀)
      를 채우고, 나이스가 계산한 '신청시간'을 읽어 돌려준다. [승인요청]·[저장]·[상신]은 누르지 않는다.

칸 이름(aria-label)과 함정은 공개 도구의 실측 기록을 따랐다 (둘 다 MIT):
  - workcalmkite-hue/neis-automation-kit  main_bokmu.py
  - Engccer/school-work-automation        neis-automation/references/근무상황-신청.md
  · 대분류 기본값은 '연가'. 조퇴·외출·지각은 연가 아래, 병조퇴 등은 병가 아래, 육아시간은 특별휴가 아래.
  · 소분류는 목록을 열어 '눌러서' 골라야 아래 칸과 사용현황 표가 바뀐다.
  · 시·분 목록은 가상 스크롤(현재값 근처만 그려짐) → 목록 안에서 휠을 굴려 찾는다. 분은 5분 단위.
  · 시작일을 바꾸면 종료일이 같은 날로 따라온다 → 시작일 먼저, 잠깐 쉬고 종료일.
  · 창 안에서 Esc가 눌리면 「윈도우창을 닫으시겠습니까?」가 떠 모든 클릭을 막는다 → 보이면 [취소].
  · 목록이 비어 있으면(Total 0) [행추가]를 눌러야 입력 칸이 살아난다.
날짜칸은 키보드 대신 화면 부품(eXbuilder dateinput.putValue)에 넣는다 — 키보드로 넣으면 마스크가 깨진다(2026-11-24 출결 화면 실측).
2026-11-29 실제 나이스에서 조퇴·병외출·41조 연수(3일)·육아시간을 채워 보고 저장 없이 닫아 확인했다.
  · 메뉴는 왼쪽 '기본 메뉴'의 a 글자 '복무 0단계 메뉴항목' → '개인근무상황관리 1단계'.
  · [신청] 뒤 창이 '로딩 중'으로 10초 넘게 걸리기도 한다.
  · 탭이 숨김(창이 뒤/최소화)이면 콤보 목록이 안 그려진다 → Page.bringToFront 후 visible 확인.
"""
import json
import time

# 종류 → (대분류, 소분류)
KINDS = {
    "조퇴": ("연가", "조퇴"),
    "외출": ("연가", "외출"),
    "지각": ("연가", "지각"),
    "연가(하루)": ("연가", "연가"),
    "병조퇴": ("병가", "병조퇴"),
    "병외출": ("병가", "병외출"),
    "병지각": ("병가", "병지각"),
    "병가(하루)": ("병가", "병가"),
    "육아시간": ("특별휴가", "육아시간"),
    "41조 연수": ("연수", "교육공무원법제41조연수"),
}
CHILD_KINDS = {"육아시간"}

# 새로 고를 때 넣어 줄 기본 시각 (우리 학교 근무 08:00~16:00 — 지난 신청 기록 기준, 선생님이 고쳐 씀)
DEFAULT_TIMES = {
    "조퇴": ("15:00", "16:00"), "병조퇴": ("15:00", "16:00"),
    "외출": ("10:00", "11:00"), "병외출": ("10:00", "11:00"),
    "지각": ("08:00", "09:00"), "병지각": ("08:00", "09:00"),
    "연가(하루)": ("08:00", "16:00"), "병가(하루)": ("08:00", "16:00"),
    "41조 연수": ("08:00", "16:00"), "육아시간": ("15:00", "16:00"),
}

DIALOG = '[role="dialog"][aria-label="근무상황신청"]'
CLOSE_CONFIRM_TEXT = "윈도우창을 닫으시겠습니까?"
FORBIDDEN = ("승인요청", "상신", "저장", "삭제", "결재")    # 이 글자의 버튼은 절대 누르지 않는다

HELPER_JS = r"""
(function(){
  var DLG = %DLG%;
  function vis(el){
    if(!el) return false;
    var r = el.getBoundingClientRect();
    if(r.width < 2 || r.height < 2 || !el.getClientRects().length) return false;
    var s = getComputedStyle(el);
    return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0';
  }
  function t(el){ return ((el && (el.innerText || el.textContent)) || '').replace(/\s+/g, ' ').trim(); }
  function xy(el){
    var r = el.getBoundingClientRect();
    if(r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight){
      try { el.scrollIntoView({block: 'center', inline: 'center'}); } catch(e) {}
      r = el.getBoundingClientRect();
    }
    return {x: Math.round(r.left + r.width/2), y: Math.round(r.top + r.height/2)};
  }
  function dlg(){
    var ds = document.querySelectorAll(DLG);
    for(var i=ds.length-1;i>=0;i--) if(vis(ds[i])) return ds[i];
    return null;
  }
  function exact(scope, label, sel){
    var els = scope.querySelectorAll(sel || 'a,button,[role=button],div,span');
    var best = null, area = 1e12;
    for(var i=0;i<els.length;i++){
      var e = els[i];
      if(((e.innerText || e.textContent || '').trim()) !== label || !vis(e)) continue;
      var r = e.getBoundingClientRect(), a = r.width * r.height;
      if(a < area){ area = a; best = e; }
    }
    return best;
  }
  function overlay(){
    var n = 0;
    document.querySelectorAll(".isloading-overlay, [class*='isloading'], [class*='loading-overlay'], .blockUI").forEach(function(e){
      var s = getComputedStyle(e);
      if(s.display === 'none' || s.visibility === 'hidden' || s.pointerEvents === 'none') return;
      if(parseFloat(s.opacity === '' ? '1' : s.opacity) === 0) return;
      var r = e.getBoundingClientRect(); if(r.width > 0 && r.height > 0) n++;
    });
    return n;
  }
  function closeConfirm(){
    var els = document.querySelectorAll('[role=dialog],[role=alertdialog],.cl-dialog');
    for(var i=els.length-1;i>=0;i--){
      if(vis(els[i]) && t(els[i]).indexOf(%CLOSECONF%) >= 0){
        var b = exact(els[i], '취소', 'a,button,[role=button],div,span');
        return b ? xy(b) : {err: 'nocancel'};
      }
    }
    return null;
  }
  function combo(prefix){
    var d = dlg(); if(!d) return null;
    var cs = d.querySelectorAll('[role="combobox"]');
    for(var i=0;i<cs.length;i++){
      var a = cs[i].getAttribute('aria-label') || '';
      if(a.indexOf(prefix) === 0 && vis(cs[i])) return cs[i];
    }
    return null;
  }
  function input(label){
    var d = dlg(); if(!d) return null;
    var es = d.querySelectorAll('input[aria-label="' + label + '"]');
    for(var i=0;i<es.length;i++) if(vis(es[i])) return es[i];
    return null;
  }
  function listbox(){
    var ls = document.querySelectorAll('.cl-combobox-list[role="listbox"]');
    for(var i=ls.length-1;i>=0;i--) if(vis(ls[i])) return ls[i];
    return null;
  }
  function comboText(c){
    var v = c.getAttribute('aria-valuetext') || '';
    return (v || t(c)).trim();
  }
  // eXbuilder 부품 중 화면 위치가 el과 겹치는 것
  function cprFor(el, type){
    if(typeof cpr === 'undefined' || !el) return null;
    var r = el.getBoundingClientRect(), cx = r.left + r.width/2, cy = r.top + r.height/2, hit = null;
    cpr.core.Platform.INSTANCE.getAllRunningAppInstances().forEach(function(a){
      try { a.getContainer().getAllRecursiveChildren().forEach(function(c){
        if(hit || c.type !== type || !c.visible || !c.getActualRect) return;
        var q = c.getActualRect();
        if(q.width > 2 && cx >= q.left && cx <= q.left + q.width && cy >= q.top && cy <= q.top + q.height) hit = c;
      }); } catch(e) {}
    });
    return hit;
  }

  window.__bk = {
    state: function(){
      var d = dlg();
      var title = '';
      document.querySelectorAll('h1,h2,h3,.cl-text,[class*=title]').forEach(function(e){
        if(!title && vis(e) && t(e) === '개인근무상황관리') title = 'y';
      });
      return JSON.stringify({dialog: !!d, screen: !!title, overlay: overlay(), confirm: !!closeConfirm(),
                             apply: !!(!d && exact(document, '신청', 'a,button,[role=button]'))});
    },
    overlay: function(){ return String(overlay()); },
    closeConfirmXY: function(){ return JSON.stringify(closeConfirm() || {none: true}); },
    // 메뉴: '개인근무상황관리' 항목이 보이면 그것, 아니면 '복무' 상위 메뉴
    menuXY: function(){
      // 왼쪽 '기본 메뉴'의 a 글자: '복무 0단계 메뉴항목' / '개인근무상황관리 1단계' (aria-label 없음, 2026-11-29 실측)
      var as = document.querySelectorAll('a'), best = null, up = null;
      for(var i=0;i<as.length;i++){
        if(!vis(as[i])) continue;
        var a = (as[i].getAttribute('aria-label') || t(as[i]));
        if(!best && /^개인근무상황관리\s*1단계/.test(a)) best = as[i];
        if(!up && /^복무\s*0단계/.test(a)) up = as[i];
      }
      if(best) return JSON.stringify(Object.assign(xy(best), {which: 'leaf'}));
      if(up) return JSON.stringify(Object.assign(xy(up), {which: 'top'}));
      return JSON.stringify({err: 'nomenu'});
    },
    applyXY: function(){
      if(dlg()) return JSON.stringify({err: 'dialog-open'});
      var b = exact(document, '신청', 'a,button,[role=button]') || exact(document, '신청');
      return JSON.stringify(b ? xy(b) : {err: "'신청' 버튼을 못 찾았습니다"});
    },
    addRowXY: function(){
      var d = dlg(); if(!d) return JSON.stringify({err: 'nodialog'});
      var b = exact(d, '행추가', 'a,button,[role=button]') || exact(d, '행추가');
      return JSON.stringify(b ? xy(b) : {err: 'noaddrow'});
    },
    formLive: function(){
      var c = combo('근무상황대분류');
      if(!c) return '0';
      return (c.getAttribute('aria-disabled') === 'true' || c.classList.contains('cl-disabled')) ? '0' : '1';
    },
    comboXY: function(prefix){
      var c = combo(prefix);
      if(!c) return JSON.stringify({err: "'" + prefix + "' 칸을 못 찾았습니다"});
      return JSON.stringify(Object.assign(xy(c), {text: comboText(c)}));
    },
    comboText: function(prefix){ var c = combo(prefix); return c ? comboText(c) : ''; },
    // 열린 목록에서 글자가 정확히 같은 항목. 안 보이면 목록 위치와 보이는 첫·끝 항목을 돌려준다(휠 방향 판단용)
    optionXY: function(label){
      var l = listbox();
      if(!l) return JSON.stringify({err: 'nolist'});
      var its = l.querySelectorAll('.cl-combobox-item[role="option"]'), shown = [];
      for(var i=0;i<its.length;i++){
        if(!vis(its[i])) continue;
        var tx = t(its[i]); shown.push(tx);
        if(tx === label){
          var r = its[i].getBoundingClientRect(), lr = l.getBoundingClientRect();
          if(r.top >= lr.top - 1 && r.bottom <= lr.bottom + 1) return JSON.stringify(xy(its[i]));
        }
      }
      var lr2 = l.getBoundingClientRect();
      return JSON.stringify({err: 'notshown', lx: Math.round(lr2.left + lr2.width/2), ly: Math.round(lr2.top + lr2.height/2),
                             first: shown[0] || '', last: shown[shown.length-1] || '', n: shown.length});
    },
    listOpen: function(){ return listbox() ? '1' : '0'; },
    inputXY: function(label){
      var e = input(label);
      if(!e) return JSON.stringify({err: "'" + label + "' 칸을 못 찾았습니다"});
      return JSON.stringify(xy(e));
    },
    inputVal: function(label){ var e = input(label); return e ? (e.value || '') : ''; },
    setDate: function(label, v){
      var e = input(label);
      if(!e) return JSON.stringify({err: "'" + label + "' 칸을 못 찾았습니다"});
      var c = cprFor(e, 'dateinput');
      if(!c) return JSON.stringify({err: "'" + label + "' 날짜 부품을 못 찾았습니다"});
      if(String(c.value) === v) return JSON.stringify({ok: true, same: true});
      try { c.focus(); } catch(x) {}
      c.putValue(v);
      return JSON.stringify({ok: String(c.value) === v, value: String(c.value)});
    },
    checkbox: function(label, want){
      var d = dlg(); if(!d) return JSON.stringify({err: 'nodialog'});
      var b = d.querySelector('[role="checkbox"][aria-label="' + label + '"]');
      if(!b || !vis(b)) return JSON.stringify({err: 'nobox'});
      var on = b.getAttribute('aria-checked') === 'true';
      return JSON.stringify(on === want ? {same: true} : xy(b));
    },
    // 다 채운 뒤 읽어서 보여 줄 값
    read: function(){
      var d = dlg(); if(!d) return JSON.stringify({err: 'nodialog'});
      var out = {};
      ['근무상황대분류', '근무상황소분류', '시작 시', '시작 분', '종료 시', '종료 분', '자녀명', '연가종류'].forEach(function(p){
        var c = combo(p); if(c) out[p] = comboText(c);
      });
      ['신청기간 시작일자', '신청기간 종료일자', '연락처', '사유 또는 용무'].forEach(function(p){
        var e = input(p); if(e) out[p] = e.value || '';
      });
      // '신청시간' — 나이스가 계산해 넣는 일·시간·분 칸 (2026-11-29 실측: input aria-label '일'/'시간'/'분')
      var dd = input('일'), hh = input('시간'), mm = input('분');
      out['신청시간'] = (dd && hh && mm) ? (dd.value + '일 ' + hh.value + '시간 ' + mm.value + '분') : '';
      var rep = d.querySelector('[role="checkbox"][aria-label="일반복"]');
      if(rep && rep.getAttribute('aria-checked') === 'true') out['신청시간'] = '매일 ' + out['신청시간'];
      return JSON.stringify(out);
    },
    alertText: function(){
      var els = document.querySelectorAll('[role=dialog],[role=alertdialog],.cl-dialog');
      for(var i=els.length-1;i>=0;i--){
        if(!vis(els[i])) continue;
        var a = els[i].getAttribute('aria-label') || '';
        if(a === '근무상황신청') continue;
        var tx = t(els[i]);
        if(tx.length < 200) return JSON.stringify({text: tx, aria: a});
      }
      return JSON.stringify({});
    },
    alertOkXY: function(){
      var els = document.querySelectorAll('[role=dialog],[role=alertdialog],.cl-dialog');
      for(var i=els.length-1;i>=0;i--){
        if(!vis(els[i])) continue;
        if((els[i].getAttribute('aria-label') || '') === '근무상황신청') continue;
        var tx = t(els[i]);
        if(tx.length >= 200 || tx.indexOf('취소') >= 0) continue;     // 묻는 창은 건드리지 않는다
        var b = exact(els[i], '확인', 'a,button,[role=button],div,span');
        if(b) return JSON.stringify(xy(b));
      }
      return JSON.stringify({err: 'none'});
    }
  };
})(); '__bk_v1'
""".replace("%DLG%", json.dumps(DIALOG)).replace("%CLOSECONF%", json.dumps(CLOSE_CONFIRM_TEXT, ensure_ascii=False))


class Stop(Exception):
    pass


def round5(hm):
    h, m = map(int, hm.split(":"))
    m = int(round(m / 5.0) * 5)
    if m == 60:
        h, m = (h + 1) % 24, 0
    return "{:02d}:{:02d}".format(h, m)


def check_request(req):
    """요청값 검사 → (정리된 요청, 오류 문구)."""
    kind = req.get("kind")
    if kind not in KINDS:
        return None, "종류를 고르세요"
    d = (req.get("date") or "").strip()
    d2 = (req.get("date_end") or d).strip()
    for v in (d, d2):
        if not (v.isdigit() and len(v) == 8):
            return None, "날짜는 YYYYMMDD 8자리로 넣으세요 (예: 20261130)"
    if d2 < d:
        return None, "끝나는 날이 시작하는 날보다 앞입니다"
    try:
        s, e = round5(req.get("start", "")), round5(req.get("end", ""))
    except Exception:
        return None, "시각은 HH:MM 으로 넣으세요 (예: 15:30)"
    if d == d2 and e <= s:
        return None, "끝나는 시각이 시작 시각보다 앞이거나 같습니다"
    reason = (req.get("reason") or "").strip()
    if not reason:
        return None, "사유를 넣으세요"
    contact = "".join(ch for ch in (req.get("contact") or "") if ch.isdigit())
    out = dict(req, date=d, date_end=d2, start=s, end=e, reason=reason, contact=contact)
    return out, None


def _bk(cdp, call):
    try:
        raw = cdp.eval_value("__bk." + call)
        if raw is None:
            return {"err": "화면이 응답하지 않습니다"}
        return json.loads(raw)
    except Exception as e:
        return {"err": str(e)}


def _a(*vals):
    return ", ".join(json.dumps(v, ensure_ascii=False) for v in vals)


def _wait_overlay(cdp, limit=30):
    t0 = time.time()
    while time.time() - t0 < limit:
        if cdp.eval_value("__bk.overlay()") in ("0", 0, None):
            return
        time.sleep(0.3)


def _click(cdp, pos, settle=0.4):
    cdp.trusted_click(pos["x"], pos["y"])
    time.sleep(settle)


def _clear_close_confirm(cdp, say):
    c = _bk(cdp, "closeConfirmXY()")
    if c.get("x"):
        _click(cdp, c, 0.6)
        say("  · 「윈도우창을 닫으시겠습니까?」 → [취소] (창은 그대로 둠)")


def _wheel(cdp, x, y, dy):
    cdp.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": dy})
    time.sleep(0.12)


def pick_combo(cdp, prefix, label, say, settle=0.5):
    """콤보를 열어 글자가 label인 항목을 '눌러서' 고른다(가상 스크롤이면 휠로 찾음)."""
    if label in FORBIDDEN:
        raise Stop("이상한 항목 이름: " + label)
    _clear_close_confirm(cdp, say)
    _wait_overlay(cdp)
    cur = _bk(cdp, "comboXY({})".format(_a(prefix)))
    if cur.get("err"):
        raise Stop(cur["err"])
    if (cur.get("text") or "").strip() == label and prefix not in ("근무상황소분류",):
        return
    _click(cdp, cur, 0.5)
    if cdp.eval_value("__bk.listOpen()") != "1":
        _click(cdp, cur, 0.6)                          # 첫 클릭이 포커스만 가져가는 경우
    up_done = 0
    for i in range(40):
        o = _bk(cdp, "optionXY({})".format(_a(label)))
        if o.get("x"):
            _click(cdp, o, settle)
            got = cdp.eval_value("__bk.comboText({})".format(_a(prefix))) or ""
            if got.strip() != label:
                raise Stop("'{}'에 '{}'를 골랐는데 화면에는 '{}'".format(prefix, label, got))
            return
        if o.get("err") == "nolist":
            raise Stop("'{}' 목록이 열리지 않았습니다".format(prefix))
        # 숫자(시·분)는 방향을 안다. 글자는 맨 위로 올렸다가 아래로 훑는다.
        lx, ly = o.get("lx"), o.get("ly")
        first, last = o.get("first", ""), o.get("last", "")
        if label.isdigit() and first.isdigit() and last.isdigit():
            _wheel(cdp, lx, ly, -120 if int(label) < int(first) else 120)
        elif up_done < 8:
            _wheel(cdp, lx, ly, -400); up_done += 1
        else:
            _wheel(cdp, lx, ly, 120)
    raise Stop("'{}' 목록에서 '{}'를 못 찾았습니다".format(prefix, label))


def type_into(cdp, label, text, keys=False):
    """일반 입력칸: 눌러서 전체 선택 후 넣기. keys=True면 한 글자씩(연락처 마스크용)."""
    pos = _bk(cdp, "inputXY({})".format(_a(label)))
    if pos.get("err"):
        raise Stop(pos["err"])
    _click(cdp, pos, 0.25)
    for tp in ("keyDown", "keyUp"):
        cdp.send("Input.dispatchKeyEvent", {"type": tp, "modifiers": 2, "key": "a", "code": "KeyA",
                                            "windowsVirtualKeyCode": 65})
    for tp in ("keyDown", "keyUp"):
        cdp.send("Input.dispatchKeyEvent", {"type": tp, "key": "Delete", "code": "Delete",
                                            "windowsVirtualKeyCode": 46})
    time.sleep(0.1)
    if keys:
        for ch in text:
            cdp.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": ch, "text": ch, "unmodifiedText": ch,
                                                "code": "Digit" + ch, "windowsVirtualKeyCode": 48 + int(ch)})
            cdp.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": ch, "code": "Digit" + ch,
                                                "windowsVirtualKeyCode": 48 + int(ch)})
            time.sleep(0.03)
    else:
        cdp.send("Input.insertText", {"text": text})
    time.sleep(0.2)
    for tp in ("keyDown", "keyUp"):                      # Tab으로 값 확정 (Esc는 절대 안 씀)
        cdp.send("Input.dispatchKeyEvent", {"type": tp, "key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9})
    time.sleep(0.3)


def _set_date(cdp, label, v8, say):
    r = _bk(cdp, "setDate({})".format(_a(label, v8)))
    if r.get("err"):
        raise Stop(r["err"])
    time.sleep(0.9)
    val = "".join(ch for ch in (cdp.eval_value("__bk.inputVal({})".format(_a(label))) or "") if ch.isdigit())
    if val[:8] != v8:
        raise Stop("'{}'가 {}로 안 바뀌었습니다(화면: {})".format(label, v8, val or "?"))
    _dismiss_notice(cdp, say)


def _dismiss_notice(cdp, say):
    """채우는 도중 뜨는 '알림'(확인 버튼 하나)은 닫고 글자를 기록한다. 묻는 창(취소 있음)은 안 건드림."""
    for _ in range(3):
        a = _bk(cdp, "alertText()")
        if not a.get("text"):
            return
        ok = _bk(cdp, "alertOkXY()")
        if ok.get("err"):
            raise Stop("나이스가 묻는 창을 띄웠습니다 — 직접 보세요: 「{}」".format(a["text"][:100]))
        say("  · 나이스 알림: 「{}」 → [확인]".format(a["text"][:80]))
        _click(cdp, ok, 0.6)


def _ensure_visible(port, cdp, target_id, CDP):
    """나이스 탭을 보이게 한다. 숨김이면 나이스 목록 팝업이 안 그려진다(2026-11-29 실측). → True/False
       ① 탭을 앞으로 ② 창이 최소화면 되살림. 다른 창에 완전히 가려진 경우는 크롬의 '가림 감지'를 끈
       디버그 크롬(로그인 자동화·디버그크롬_실행.bat이 CalculateNativeWinOcclusion 끔)이어야 보인다."""
    cdp.send("Page.bringToFront")
    time.sleep(0.6)
    if cdp.eval_value("document.visibilityState") == "visible":
        return True
    try:
        import urllib.request
        ver = json.loads(urllib.request.urlopen("http://127.0.0.1:{}/json/version".format(port), timeout=3).read())
        b = CDP(ver["webSocketDebuggerUrl"])
        try:
            w = b.send("Browser.getWindowForTarget", {"targetId": target_id})
            w = w.get("result") or w
            if (w.get("bounds") or {}).get("windowState") == "minimized":
                b.send("Browser.setWindowBounds", {"windowId": w["windowId"], "bounds": {"windowState": "normal"}})
        finally:
            b.close()
        cdp.send("Page.bringToFront")
        time.sleep(1.0)
    except Exception:
        pass
    return cdp.eval_value("document.visibilityState") == "visible"


def _attach(port, match, find_target_pages, CDP):
    """나이스 탭 중 '근무상황신청 창 > 개인근무상황관리 화면 > 아무 나이스' 순으로 고른다. → (cdp, target_id)"""
    best, rank, tid = None, -1, None
    for p in find_target_pages(port, match):
        if not p.get("webSocketDebuggerUrl"):
            continue
        c = CDP(p["webSocketDebuggerUrl"])
        try:
            c.send("Page.setWebLifecycleState", {"state": "active"})
            if c.eval_value(HELPER_JS) != "__bk_v1":
                c.close(); continue
            st = json.loads(c.eval_value("__bk.state()") or "{}")
            if c.eval_value("typeof cpr") == "undefined":
                c.close(); continue
            r = 2 if st.get("dialog") else 1 if (st.get("screen") or st.get("apply")) else 0
            if r > rank:
                if best:
                    best.close()
                best, rank, tid = c, r, p.get("id")
            else:
                c.close()
        except Exception:
            try:
                c.close()
            except Exception:
                pass
    return best, tid


def fill_request(port, match, req, find_target_pages, CDP, logf=None):
    """근무상황신청 창을 채운다(승인요청은 안 누름). → (ok, 메시지, 읽은 값 dict)"""
    def say(s):
        if logf:
            logf(s)

    req, why = check_request(req)
    if why:
        return False, why, {}
    big, small = KINDS[req["kind"]]
    cdp, tid = _attach(port, match, find_target_pages, CDP)
    if not cdp:
        return False, "나이스 탭이 없습니다 — 디버그 크롬에서 나이스에 로그인해 주세요", {}
    try:
        cdp.send("Page.enable")
        # 탭이 '숨김'(창이 뒤에 있음)이면 나이스 목록 팝업이 그려지지 않는다 → 앞으로 가져온다 (2026-11-29 실측)
        if not _ensure_visible(port, cdp, tid, CDP):
            return False, ("나이스 크롬 창이 다른 창에 가려져 있어 나이스 목록이 열리지 않습니다 — 크롬 창을 앞에 띄워 두고 "
                           "다시 눌러 주세요. (콘솔의 [① 로그인 자동화]나 새 디버그크롬_실행.bat으로 켠 크롬은 가려져도 됩니다)"), {}
        _clear_close_confirm(cdp, say)
        st = json.loads(cdp.eval_value("__bk.state()") or "{}")

        # 1) 신청 창 열기
        if not st.get("dialog"):
            if not (st.get("screen") or st.get("apply")):
                for _ in range(2):
                    m = _bk(cdp, "menuXY()")
                    if m.get("err"):
                        return False, ("나이스 메뉴에서 '복무 > 개인근무상황관리'를 못 찾았습니다 — "
                                       "그 화면을 한 번 열어 두고 다시 눌러 주세요"), {}
                    _click(cdp, m, 1.2)
                    _wait_overlay(cdp)
                    if m.get("which") == "leaf":
                        break
                time.sleep(1.0)
            ap = _bk(cdp, "applyXY()")
            if ap.get("err"):
                return False, "[신청] 버튼을 못 찾았습니다 — 나이스 '개인근무상황관리' 화면인지 보세요", {}
            _wait_overlay(cdp)
            _click(cdp, ap, 1.0)
            for _ in range(60):                               # 창이 '로딩 중'으로 10초 넘게 걸리기도 한다(실측)
                if json.loads(cdp.eval_value("__bk.state()") or "{}").get("dialog"):
                    break
                time.sleep(0.5)
            else:
                return False, "'근무상황신청' 창이 열리지 않았습니다", {}
            time.sleep(1.5)                                   # 위쪽 안내·표가 자리 잡을 시간
            say("  · 근무상황신청 창 열림")
        _wait_overlay(cdp)

        # 2) 입력 칸이 죽어 있으면 [행추가]
        if cdp.eval_value("__bk.formLive()") != "1":
            ad = _bk(cdp, "addRowXY()")
            if not ad.get("err"):
                _click(cdp, ad, 1.0)
                say("  · [행추가]")

        # 3) 대분류 → 소분류 (소분류는 같은 글자여도 다시 눌러 확정)
        if (cdp.eval_value("__bk.comboText('근무상황대분류')") or "").strip() != big:
            pick_combo(cdp, "근무상황대분류", big, say)
            time.sleep(1.2)
            _dismiss_notice(cdp, say)
        pick_combo(cdp, "근무상황소분류", small, say, settle=0.8)
        time.sleep(0.8)
        _dismiss_notice(cdp, say)
        say("  · 구분: {} > {}".format(big, small))

        # 4) 기간 (시작일 먼저 — 종료일이 따라온다)
        _set_date(cdp, "신청기간 시작일자", req["date"], say)
        _set_date(cdp, "신청기간 종료일자", req["date_end"], say)

        # 5) 시각
        sh, sm = req["start"].split(":")
        eh, em = req["end"].split(":")
        for pre, v in (("시작 시", sh), ("시작 분", sm), ("종료 시", eh), ("종료 분", em)):
            pick_combo(cdp, pre, v, say)
        _dismiss_notice(cdp, say)
        say("  · 시각: {}~{}".format(req["start"], req["end"]))

        # 6) 연락처·사유
        if req.get("contact"):
            cur = "".join(ch for ch in (cdp.eval_value("__bk.inputVal('연락처')") or "") if ch.isdigit())
            if cur != req["contact"]:
                type_into(cdp, "연락처", req["contact"], keys=True)
        type_into(cdp, "사유 또는 용무", req["reason"])
        _clear_close_confirm(cdp, say)

        # 7) 육아시간: 자녀
        if req["kind"] in CHILD_KINDS:
            child = (req.get("child") or "").strip()
            if child:
                pick_combo(cdp, "자녀명", child, say)
            else:
                say("  · 자녀명은 비워 둠 — 나이스 창에서 직접 고르세요")
            if req.get("over8"):
                b = _bk(cdp, "checkbox({})".format(_a("만8세초과,초등학교2학년이하", True)))
                if b.get("x"):
                    _click(cdp, b, 0.4)

        _dismiss_notice(cdp, say)
        got = _bk(cdp, "read()")
        return True, "채움 — 나이스 창에서 확인하고 [승인요청]은 직접 누르세요", got
    except Stop as e:
        got = _bk(cdp, "read()")
        return False, str(e), got if not got.get("err") else {}
    except Exception as e:
        return False, "멈춤: {}".format(e), {}
    finally:
        cdp.close()
