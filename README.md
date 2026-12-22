# 학교업무 통합 콘솔 (School Console)

> **English summary**
>
> School Console is a Windows desktop tool I built to cut down my own administrative work as a middle school teacher in Seoul. It brings the separate national school administration systems (NEIS, K-Edufine, e-Alimi, the school notice board, and the timetable program) into one window, and keeps the teacher's own logged-in browser sessions alive so they are not dropped during class.
>
> - **How it works:** it drives an already-logged-in Chrome through the Chrome DevTools Protocol (CDP). Instead of storing passwords and logging in on the teacher's behalf, it keeps alive and reads the sessions the teacher logged into. Screens are read through DOM selectors instead of screen coordinates, so it survives changes in resolution and window size.
> - **Other parts:** it decodes the timetable program's local cache files without a server, drafts recurring K-Edufine documents up to the point just before submission, and sends a call to a classroom whiteboard through [Classroom Call](https://github.com/gurrb20111111-crypto/classroom-call).
> - **Privacy:** documents that contain student information are processed only on the teacher's PC and are never sent outside.
> - **Status:** started in June 2026 and in daily use at my school since July 2026. I presented it to colleagues at an in-school teaching workshop on July 4, 2026.
>
> I designed the tool and its features; the code was implemented with AI coding assistants. The rest of this README is in Korean.


중학교 교사가 자기 업무를 줄이려고 만든 윈도우 데스크톱 도구입니다.
나이스·K-에듀파인·E알리미·알림장·컴시간을 **하나의 창**에서 보고, 로그인 세션이 끊기지 않게 지켜 줍니다.

**2026년 6월에 만들기 시작해 7월부터 매일 쓰고 있고, 지금도 학교에서 돌아가고 있습니다.**
만들어진 과정과 날짜는 [개발 연혁](HISTORY.md)에, 왜 만들었는지는 아래 블로그 연재글에 적어 두었습니다.

> 담임인데 우리 반 학생이 왜 결석인지 몰랐습니다. 체험학습 신청서는 며칠 전에 이미 올라와 있었고요.
> 볼 곳이 너무 많았습니다 — 에듀파인 결재, 에듀파인 공람, 나이스 미결·협조, E알리미 출결신고서.
> 전부 다른 사이트고, 수업 들어갔다 오면 다 튕겨 있습니다. 그래서 만들었습니다.

## 기능

| 탭 | 하는 일 |
|---|---|
| **오늘** | 결재·공람·나이스 미결·E알리미 건수를 한눈에 보고, 그 아래에서 **세션 유지**(나이스·K-에듀파인이 30분마다 끊기는 걸 자동 연장)와 **결재 관제**(건수가 바뀌면 알림)를 켜고 끕니다 |
| **기안 도우미** | 반복해서 올리는 K-에듀파인 기안을 **결재올림 직전까지** 만들어 둡니다. ①을 누르면 에듀파인 [기안한문서] 화면을 알아서 열어 읽고, 예전 기안을 [재작성]으로 열어 바뀌는 값(사안번호·날짜 등)만 바꾸고, 붙임 파일을 새 파일로 바꿔 끼우고, 기안 종류별 **표준**(결재선·과제카드·공개 여부·열람제한·수신·첨부·본문 문장)과 대조합니다. **사안 카드**는 학교폭력 사안처럼 단계가 이어지는 기안을 사안번호별로 모아, 다음 단계 초안의 '관련' 문서번호까지 미리 채웁니다. 결재올림은 코드가 누르지 않습니다 |
| **컴시간 시간표** | 컴시간 알림이의 **로컬 캐시 파일(`.kim`)을 직접 해독**해 서버 없이 시간표를 읽습니다. 주차별 날짜는 `주간일자.kim`에서 읽어 수업교환이 그 주에 맞게 보입니다 |
| **알림장** | 학교 알림장 전달사항을 프로그램을 띄우지 않고 읽어 부서별로 정리 (접속 정보는 직접 설정). **🖨 출력**: 고른 프린터로 바로 인쇄 — 제목·날짜·쪽 번호, 종이 폭 줄바꿈 (`text_print.py`, pywin32 없이 GDI) |
| **할 일 찾기** | 쿨메신저가 PC에 저장한 받은 메시지(하루·일주일·한 달)에서 날짜가 적힌 줄을 할 일 후보로 뽑아, 고른 것만 바탕화면 캘린더(DesktopCal)의 그날 칸에 한 줄씩 넣음. 넣은 기록·중복 방지·되돌리기. 외부 AI 없이 PC 안에서 규칙으로 찾음 (`todo_finder.py`) |
| **급식·일정** | 나이스 오픈 API로 급식·학사일정 조회 |
| **교실 호출** | 교무실에서 반을 골라 그 교실 전자칠판에 호출을 띄웁니다. **📡 연결 확인**으로 호출 전에 반마다 받을 수 있는 상태인지 미리 봅니다 → 받는 쪽은 별도 저장소 [classroom-call](https://github.com/gurrb20111111-crypto/classroom-call) |
| **나이스 업무** | 나이스 화면 조회·입력 보조 (eXbuilder6 DOM 자동화). **복무 신청**: 조퇴·외출·지각·병조퇴 등·연가·병가·육아시간·41조 연수를 골라 나이스 '근무상황신청' 창을 채우고 나이스가 계산한 신청시간을 보여 줌([승인요청]·상신은 사람이, `bokmu_fill.py`). **출결 마감**: 특이사항 있는 학생만 구분·종류·교시(지각 ~N교시, 조퇴 N교시~, 결과 A~B)·사유를 지정하고 [✅ 출결 마감하기] 한 번 — 출결 화면 열기(메뉴) → 조회 → 입력 → 나이스 교시 표시 확인 → 저장 → 출결마감. 하나라도 이상하면 저장 전에 멈추고, 화면 날짜가 맞을 때만 누름(마감 후 '☞ 일출결마감완료'로 확인). **수행평가 누락 확인**: 수행평가성적관리 화면에서 수행평가마다 점수·결시·학적변동이 모두 빈 학생을 이름까지 찾음(읽기만) |
| **조회 대시보드** | 열려 있는 결재·문서 목록 읽기, **출결 미마감 점검**(우리 반 일일출결관리 화면을 오늘·최근 5일 날짜별로 조회해 담임 출결마감 여부와 교과 미마감 교시를 보여 주고, 기준시각이 지나면 알림. 읽기만) |
| **마감 D-Day** | 공문·업무 마감일 관리 |

함께 들어 있는 것:
- `session_keeper.py` — 콘솔 없이 세션 유지만 돌리는 가벼운 버전
- `evpn_login.py`, `portal_cert.py`, `scripts/*.ahk` — 인증서 로그인 자동화 보조 (본인 정보는 직접 입력)
- `비번_설치.py` — 비밀번호를 눈으로 보지 않고 클립보드에서 그대로 옮겨 넣는 도우미
  (전각·룩얼라이크 문자 때문에 로그인이 깨지는 일을 겪고 만들었습니다)
- `docs/나이스_세션연장팝업_샘플.html` — 나이스 세션 연장 팝업의 실제 DOM 구조 (선택자 만들 때 참고용)
- `docs/수업나눔_발표자료_2026-07-04.md`, `docs/수업나눔_발표_2026-07-04.pptx` —
  2026년 7월 4일 교내 수업나눔에서 동료 교사들에게 이 도구를 소개할 때 쓴 자료

## 어떻게 동작하나

크롬을 **디버그 포트(CDP)** 로 띄워 두고, 이미 로그인된 그 브라우저를 그대로 조종합니다.
비밀번호를 저장해 두고 대신 입력해 주는 방식이 아니라, **선생님이 직접 로그인한 세션을 유지·조회**하는 구조입니다.

- 세션 연장: 나이스는 사이트가 쓰는 `/sessionExtension.do` 를 그대로 호출, 에듀파인은 연장 버튼을 신뢰 클릭
- 탭 지킴이: 크롬은 메모리가 모자라면 안 보는 탭을 버립니다(discard). 버려진 탭은 대답이 없어 세션을 연장할 수 없으므로, 대상 탭에 계속 붙어 있다가 멈추면 새로고침으로 되살립니다
- 나이스 접속시간(60분): 화면을 새로고침하지 않고, 나이스의 [연장] 버튼과 같은 동작으로 되돌립니다(작성 중인 화면이 날아가지 않음)
- 화면 조회: 좌표 클릭이 아니라 **DOM 선택자**로 찾습니다 (해상도·창 크기가 바뀌어도 안 깨짐)
  - 나이스 그리드는 칸 번호가 아니라 **머리글과 가로 위치가 겹치는 칸**으로 짝짓습니다(학생 줄에만 숨은 칸이 끼는 화면이 있음).
    창이 좁아 화면 밖에 있는 버튼은 먼저 화면 안으로 끌어온 뒤 누르고, 보이는 칸만 그리는 표는 읽는 동안만 화면을 크게 해서 전부 읽습니다
  - 나이스 날짜칸은 키보드로 넣으면 입력 마스크가 깨져서, 화면 부품(eXbuilder6 dateinput)에 값을 직접 넣습니다
  - 나이스 탭이 가려지거나 최소화되면 크롬이 그리기를 멈춰 목록 팝업이 안 열립니다. 채우기 전에 탭을 앞으로 가져오고, 디버그 크롬은 '가림 감지'를 끈 채(`CalculateNativeWinOcclusion`) 띄웁니다
  - 할 일 찾기: 쿨메신저 메시지 파일(`%LOCALAPPDATA%\CoolMessenger\Memo\*.udb`, SQLite)은 사본으로만 읽고 바로 지웁니다. 캘린더는 DesktopCal이 제공하는 공식 AI 통로(`desktopcal-mcp.exe`, '줄 추가/줄 삭제')만 쓰고 캘린더 파일을 직접 고치지 않습니다 — 캘린더 맨 위 아이콘 줄 맨 왼쪽 'AI 작업 플랫폼'을 켜 두어야 합니다
  - 복무 신청 칸 이름과 함정은 공개 도구 [neis-automation-kit](https://github.com/workcalmkite-hue/neis-automation-kit)·[school-work-automation](https://github.com/Engccer/school-work-automation)(MIT)의 실측 기록을 참고했습니다
- 기안 도우미: K-에듀파인 기안기는 크롬이 아니라 별도 프로그램(WXSClient, IE 엔진)으로 뜹니다. 그 창의 문서에 COM으로 붙어
  제목·본문(한글 컨트롤의 '모두 바꾸기')·첨부 목록을 다룹니다. 과거 기안의 결재선·공개 여부·본문은 창을 열지 않고 서버에서 읽기만 합니다.
  학생 정보가 든 기안이 많아서, 모든 처리는 PC 안에서만 하고 외부로 보내지 않습니다 (`gian_draft.py`)
- 외부 의존성 최소화: 표준 라이브러리 + `websocket-client` 정도

## 설치

```bash
pip install -r requirements.txt
python school_console.py
```

1. `school_console_config.example.json` 을 `school_console_config.json` 으로 복사
2. 학교 코드(`neis_open.atpt`, `scode`), 경로, 교실 호출 채널 등을 본인 환경에 맞게 채우기
3. `scripts/프로필_최초설정.bat` 로 크롬 디버그 프로필을 한 번 만든 뒤 `scripts/디버그크롬_실행.bat` 로 크롬 실행
4. 콘솔 실행 → [① 로그인 자동화 실행] → 이후 탭 사용

> ⚠️ **비밀번호·인증서 암호는 코드에 넣지 마세요.** 공개본에는 모두 빈 값으로 두었습니다.
> 본인 PC에서만 쓰는 설정 파일에 넣거나, 매번 직접 입력하시길 권합니다.

## 쓰기 전에 알아 두실 것

- **서울시교육청 환경(`sen.*`) 기준**으로 만들었습니다. 다른 시도는 주소·화면이 달라 수정이 필요합니다.
- 학교 내부 시스템(알림장 DB 등) 접속 정보는 **일부러 비워 두었습니다.** 본인 학교 환경을 직접 넣으셔야 합니다.
- 이 도구는 **본인 계정으로 본인 업무를 빠르게 하기 위한 보조 도구**입니다. 학교·교육청의 정보보안 규정을
  먼저 확인하고, 규정에 맞는 범위에서만 쓰시기 바랍니다. 남의 계정·남의 자료에 쓰라고 만든 게 아닙니다.
- 나이스·에듀파인 화면이 개편되면 선택자가 깨집니다. 그때는 고쳐 써야 합니다.

## 연재글 (제작기)

1. [나이스·에듀파인 인증서 로그인을 CDP로 자동화하기 (1편) — 좌표를 버리고 DOM으로](https://blog.naver.com/useryim/224414643484) (2026-09-17)
2. [어제는 되던 로그인이 오늘 안 됨 — 범인은 유니코드 한 글자 (2편)](https://blog.naver.com/useryim/224415050000) (2026-09-17)
3. [담임인데, 우리 반 학생이 왜 결석인지 몰랐습니다 (3편) — 학교업무 통합 콘솔 제작기](https://blog.naver.com/useryim/224418883167) (2026-09-21)

## 관련 연구: M5Stack CoreS3

[CoreS3 — Physical AI and classroom-tool exploration (Part 1)](docs/core-s3/README.md): 수업용 피지컬 컴퓨팅과 GPT·Claude 인터페이스, 무음 Desk Alert 프로토타입을 탐색한 별도 연구 기록(국문 + English summary). 테스트 메일 알림 반응까지 확인했으며 실제 School Console 연동 및 추가 모듈 검증은 아직 진행하지 않았습니다.

## 라이선스

[GPL-3.0](LICENSE). 자유롭게 쓰고 고치실 수 있지만, 이 코드를 가져다 만든 것도 소스를 공개해야 합니다.

만든이: 권혁규 (중학교 교사)
