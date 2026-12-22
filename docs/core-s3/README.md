# M5Stack CoreS3 — Physical AI and classroom-tool exploration (Part 1)

**연구 기록 | 2026-12-10–22 | Status: exploratory prototype, not deployed**

[네이버 블로그 원문: M5Stack CoreS3 탐구 ① — 교실용 IoT 교구에서 GPT·Claude 데스크 어시스턴트까지](https://blog.naver.com/useryim/224526744026)

## English summary

As a middle-school technology teacher, I explored whether a small embedded device could add value to classroom activities and teachers' everyday workflows beyond what a PC or smartphone already provides. I inspected the M5Stack CoreS3's factory Wi-Fi scanning interface, installed UiFlow2 and tried an automatically launched `main.py` application. I also developed a silent desktop-alert prototype and observed the device respond to a test email notification while connected by USB.

The project is not a deployed AI assistant or an integrated extension of School Console. Live GPT/Claude inference through the device, ongoing email monitoring, school system integration, a CoreS3 game controller, and student-facing use have not been validated. The next phase will characterize three received but untested add-on modules and evaluate sensor-to-output interactions.

The project documents practical design trade-offs and negative results rather than claiming novelty or demonstrated educational impact. AI coding assistants helped with ideation and prototyping; the observations and decisions are separated from untested proposals.

## 1. 연구 배경 및 질문

기술교육에서 사용하는 교구를 단순한 프로그래밍 실습 장치가 아니라, 물리적 입력과 디지털 시스템의 처리·출력 사이를 관찰할 수 있는 인터페이스로 활용할 수 있을까? 동시에 교무실에서는 스마트폰과 PC를 이미 쓰고 있으므로, 별도 임베디드 장치가 추가적인 가치를 제공하는 상황이 무엇인지 검토했다.

- 수업: 입력 → 처리 → 출력의 인과관계를 학생들이 관찰하는 피지컬 컴퓨팅 활동.
- 업무: 다른 업무 창을 열지 않고도 필요한 알림 상태를 파악하는 무음 단말.
- AI: 외부 LLM 서비스를 호출하는 물리적 인터페이스. 보드 자체에서 대규모 모델을 실행한다는 뜻은 아니다.
- 일상: 물리 입력 또는 센서 이벤트에 반응하는 소형 컨트롤러, 상시 상태 표시 장치.

## 2. 탐색 연혁

| 시기 | 활동 | 관측 또는 상태 |
|---|---|---|
| 2026-12-10 전후 | 장비 수령, 출고 화면과 Wi-Fi 메뉴 탐색 | 주변 AP 스캔 화면을 관찰했다. 스캔과 실제 접속 성공은 별개의 상태다. |
| 2026-12-13 전후 | TideBox 모션/타이밍 게임 프로젝트 구상 | 별도 브라우저 기반 게임 및 micro:bit 입력 인터페이스를 설계했다. CoreS3 연동은 구현 확인되지 않았다. |
| 2026-12-17 전후 | UiFlow2 펌웨어와 자동 실행 애플리케이션, AI 연동 후보 검토 | `main.py` 자동 실행을 확인했다. 설정 화면 복구 문제가 남았다. Muse 계정/SDK 토큰 발급 단계에서 막혀 페어링을 확인하지 못했다. |
| 2026-12-18 전후 | Desk Alert 초기 펌웨어 제작 및 USB 테스트 | 테스트 메일 알림에 대한 장치 반응을 확인했다. 실제 메일 수집·업무 시스템 연동 및 장시간 운용은 미검증이다. |
| 2026-12-22 | 1차 공개 기록 정리 | 네이버 블로그 및 본 문서. 추가 모듈 3종은 수령했으나 미연결 상태다. |

※ 날짜는 당시 대화 및 제작 기록에 따른 탐색 시점이다. 개별 실행의 정밀 타임스탬프나 원시 계측 로그를 대신하지 않는다.

## 3. 초기 개발 환경: Wi-Fi scanning과 application boot

출고 테스트 화면에서는 Wi-Fi AP 검색이 가능했으나 원하는 네트워크에 접속하는 메뉴를 찾기 어려웠다. UiFlow2로 원하는 애플리케이션 실행 환경을 준비하고 `main.py` 자동 실행을 확인했다. 이후 자동 실행 때문에 설정 메뉴로 돌아가기 어려운 문제가 나타났다.

설계상의 교훈:

- AP 발견, AP 접속, IP 획득, 애플리케이션 통신은 서로 다른 검증 단계다.
- 자동 시작과 설정 복구 경로를 독립적으로 설계해야 한다.
- 학교와 가정처럼 서로 다른 네트워크에서 운용할 경우, 네트워크 변경 시 복구 가능성과 권한을 설계에 포함해야 한다.

배터리 지속시간이나 통신 안정성은 정량적으로 측정하지 않았다.

## 4. Desk Alert: 무음 시각 알림 프로토타입

### 문제 정의

교무실에서는 음성 호출의 활용 범위가 좁다. PC나 스마트폰의 기존 알림만으로 충분한지 먼저 평가하고, 별도 장치가 유용하다면 화면 전환 없이 중요한 상태를 읽을 수 있어야 한다.

### Proposed architecture (설계안)

```text
Authorized event source
        |
        v
Local relay / event filter  (proposed)
        |
        v
CoreS3 visual display
        |
        v
Human acknowledgment / review  (proposed)
```

실험에서 확인한 범위는 초기 펌웨어의 USB 연결 상태 및 테스트 메일 알림에 대한 장치 반응이다. 위 전체 구조, 상시 모니터링 및 실제 메일 서비스의 종단 간 이벤트 전달을 검증한 것은 아니다.

| 기능 후보 | 상태 |
|---|---|
| USB 연결 상태에서 테스트 이메일 알림 표시 | 사용자 관측 확인 |
| 중요 이메일 자동 선별 및 실제 수신 | 미검증 |
| 쿨메신저, 나이스, K-에듀파인 상태 알림 | 설계 후보; 실연동 미검증 |
| GPT/Claude 사용량 또는 작업 상태 표시 | 설계 후보; 데이터 원천 및 정확도 미검증 |
| Wi-Fi 변경 후 자동 복구, 재부팅, 장시간 동작 | 미검증 |

School Console과의 관계: 본 문서는 학교업무 통합 콘솔의 목적과 이어지는 별도 임베디드 연구 기록이다. 이 저장소의 기존 Windows 애플리케이션에 CoreS3 기능이 추가되어 있거나 실제 기관 업무에 배포되었다는 뜻이 아니다.

## 5. 교육적 응용 및 TideBox

피지컬 컴퓨팅 관점에서 학생들이 시스템을 다음 세 부분으로 나누어 이해하는 것을 목표로 한다.

```text
Input (button / motion / sensor) -> Process (state + rule) -> Output (display / LED / network event)
```

예를 들어 센서 입력을 관찰하고, 상태 전이 조건을 수정하며, 화면 또는 RGB LED의 출력이 달라지는 원인을 설명하는 활동을 설계할 수 있다.

별도의 TideBox 브라우저 게임 프로토타입에는 micro:bit 입력 인터페이스와 가상 CPU의 레지스터·실행 기록을 보는 기능이 포함되었다. 이를 CoreS3 기반 무선 게임 컨트롤러나 교사용 경기 제어 단말로 확장하는 것은 후속 아이디어다. 게임의 CoreS3 연동, 학생 대상 수업 실험 및 학습 성과는 확인하지 않았다.

## 6. AI 인터페이스 검토

OpenAI Voice Assistant 계열 펌웨어, ESP-Claw, Muse Gadgets 등은 후보로 검토했다. Muse의 계정 및 SDK 토큰 발급 문제가 해결되지 않아 페어링을 완료하지 못했다. GPT나 Claude와 실제 대화하거나 업무 알림을 자동으로 처리한다는 확인 결과도 없다.

AI 서비스를 연동한다면 사용자 동의에 따른 최소 권한, 자격 증명 분리, 오류와 연결 상태의 명시 및 정보 최소화가 요구된다. 공개 코드나 기록에는 API 키, 접근 토큰, Wi-Fi 자격 증명, 업무 시스템의 비공개 접속 정보 및 학생 개인정보를 포함하지 않는다.

## 7. 증거 수준과 미해결 문제

| 확인 항목 | 증거 수준 |
|---|---|
| 출고 Wi-Fi 스캔 화면 및 설정 접근 문제 | 과거 장치 조작 기록 |
| UiFlow2 및 `main.py` 자동 실행 | 과거 설정 기록 |
| Desk Alert USB 및 테스트 메일 반응 | 사용자 보고에 의한 초기 동작 확인 |
| 실제 이메일/교육행정 시스템/AI 서비스 연결 | 미검증 |
| 추가 센서 및 LED 동작 | 미검증 |
| 수업 효과·업무 절감량 | 측정하지 않음 |

이 문서는 과거 대화, 제작 산출물 설명 및 사용자의 테스트 보고를 종합해 작성했다. 원시 실행 로그, 동영상, 전력 측정, 실험 반복 횟수는 확보하지 못했다. 검증 가능한 자료를 추가 수집하면 별도 기록으로 업데이트한다.

실제 차별성이 아직 확립되지 않았다는 점도 중요한 결과다. 스마트폰과 PC가 이미 제공하는 기능을 복제하는 것보다 물리 입력, 상시 상태 표시, 독립 센서 처리처럼 별도 장치의 의미가 있는 상황에 집중한다. 관련 선행 사례의 부재나 최초 발명 여부를 조사해 입증하지는 않았다.

## 8. Part 2 — 확장 모듈 실험 계획

수령했지만 아직 연결하지 않은 모듈:

| 모듈 | 검토 항목 | 계획한 검증 |
|---|---|---|
| Neo HEX 37 RGB LED Board | 전원·전류 요구량, 제어 인터페이스, CoreS3 호환성 | 단일 RGB 상태 및 색상 변경 관찰 |
| 음성 인식 모듈 | 동작 전압, 인터페이스, 지원 명령 및 인식 결과 형식 | 합성/비민감 테스트 명령의 이벤트 수신 여부 확인 |
| PIR 동작 감지 센서 | 전원, 출력 형식, 검출 상태 및 안정화 시간 | 감지/비감지 상태 반복 관찰, 화면/LED 출력 연계 |

다음 실험에서는 제품별 공식 자료 및 실제 연결 조건을 먼저 확인하고, 모듈 단독 테스트 → 입력 이벤트 로그 → 출력 제어 → 통합 프로토타입 순으로 진행한다. 테스트 데이터만 사용하고 실제 학교망이나 학생 데이터는 승인된 범위에서만 다룬다. 지연 시간, 오검출, 재현성, 전력 및 복구 동작을 기록할 예정이다.

## 9. Repository status

- 본 문서는 Part 1의 연구·제작 기록이다.
- 펌웨어 원본은 검증 및 비밀정보 점검 없이 공개하지 않았다.
- 기존 School Console 실행 코드와 설정에는 변경 사항이 없다.
- 사용자의 실험 및 설계 의도를 바탕으로 AI 보조를 받아 정리했다.
