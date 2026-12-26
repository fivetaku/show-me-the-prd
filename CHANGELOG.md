# Changelog

## 0.13.1 — 2026-12-27
- **작업 폴더의 파이썬 파일을 첫 실행 설정이 실행하던 문제 수정.** `setup.sh`가 파이썬을 `-I -X utf8`로 띄워 작업 폴더의 `json.py` 같은 파일을 부르지 않는다. 레퍼런스 수집 안내의 검색 명령도 검색 스킬 폴더에서 띄우게 적었다.
- **윈도우 Git Bash에서 기존 레포로 기획서를 만드는 도구(`reverse_prd.py`)가 멈추던 문제 수정.** 한글 윈도우에서는 `✓`·`—`·이모지에서, 영어 윈도우에서는 한글에서 멈췄다(클로드의 Bash 도구는 윈도우 파이썬의 출력 방식을 정해 주지 않는다). 이제 입출력과 파일을 늘 UTF-8로 읽고 쓴다.

## 0.13.0 — 2026-12-04
- 기존 레포 역PRD 모드: 레포 경로를 주면 사실표(`PRD/.reverse-draft/facts.json`, 행마다 `file:line`)를 먼저 만들고 PRD 사실 문장은 `[FACT-###]`로 인용, 코드로 알 수 없는 의도·KPI·대상은 `[추정]` + 가정 원장. 초안은 `PRD/.reverse-draft/`에, 승인 시 초안 sha256을 원장에 남기고 정식 위치로. 도우미 `scripts/reverse_prd.py`(facts·lint·sample·approve, 표준 라이브러리)
- 모호성 스캔(Turn 3.5): 초안 뒤 가정 원장 항목마다 영향(1~3)×불확실성(1~3) 점수를 매겨 상위 최대 5개만 확인 카드 후보로 쓴다. 원장 표에 `영향`·`불확실성`·`점수`·`카드 선정` 열 추가. 질문 예산은 그대로(카드 ≤4문항, 첫 옵션은 추천안)

## 0.12.0 — 2026-11-23
- 같은 스킬로 Codex에서도 동작: 실제 절차를 SKILL.md로 옮기고 명령은 얇게 정리, `references/codex.md`에 Codex 질문 도구 순서·프리뷰 처리 추가
- 선초안 흐름 문서 정합: interview-guide를 Turn 기준으로 정리, 납품 완성도 점수와 기존 기획 보강(Enhancement) 모드를 SKILL.md에 반영


## 0.11.0 — 2026-11-22
- Feature IDs with Given/When/Then acceptance criteria
- Single assumption ledger
- Phase exit checks
- Human-only tasks
- One-page PRD short path

## 0.10.2 — 2026-10-13
- **Routed through gptaku-core.** Declares `gptaku-core` as a dependency and adds `routing.json`, so requests that match this plugin's skills are pointed to them before Claude handles the work itself or reaches for native tools. Existing users: run `/reload-plugins` after updating, or reinstall the plugin, so gptaku-core gets installed. Opt out with `GPTAKU_ROUTER=off`.

## 0.10.1 — 2026-08-24

- **Fix: first-run setup could wipe `settings.json`** — if the file was corrupted or contained comments (JSONC), the shared update-notifier installer re-wrote it as an empty object plus the hook, silently destroying all user settings. It now refuses to write when parsing fails and writes atomically (tmp + rename). Marketplace-wide propagation of the fix found in the ddiring v0.1.1 external review; reproduction-verified.

## 0.10.0 — 2026-07-09

### Added — 디자인 레퍼런스 수집 (UI 게이트 기반)

- **Turn 2.5 신설**: UI 산출물(웹/앱/랜딩/대시보드) 기획일 때만 `{서비스 도메인}+{스타일}` 쿼리로 Dribbble/Cosmos 등에서 레퍼런스 이미지를 회수 → **비전 스크리닝**(Read로 직접 판정, 6~8장 중 3~5장 keep) → `PRD/references/` + `sources.json` 저장.
- **UI 게이트**: 백엔드/CLI/라이브러리 기획은 스타일 문항·수집 전체를 자동 생략 (Turn 0에서 판정, 질문 추가 없음). 부분 UI는 사용자가 디자인을 먼저 언급한 경우만 발동.
- Turn 2 카드에 **조건부 디자인 스타일 문항** (4문항 한도 유지 — 초과 시 플랫폼 확인을 원장으로).
- `PRD/01_PRD.md`에 `## 디자인 방향` 섹션 — 스타일 키워드 + 레퍼런스 경로/출처 + 참고 포인트.
- 사용자가 레퍼런스 URL을 직접 준 경우 수집 대신 기록, insane-design 설치 시 `/insane-design:analysis` 연계 안내.
- 저작권 가드: 수집 이미지는 로컬 참고 전용, 산출물 재게시 금지 — sources.json `license_note` + PRD 명시.
- 신규 참조: `skills/show-me-the-prd/references/design-reference-guide.md` (게이트 기준, 스타일 어휘 매핑, 소스 어댑터, 수집 절차, 스키마, 실패 처리).

## 0.9.0 — 2026-07-07

### Changed — 인터뷰 구조를 선초안(Draft-First)으로 전면 재설계

- **응답 5~6회 직렬 인터뷰 → 3회(열린 탐침 1 + 카드 2콜)로 축소.** 질문으로 사양을 다 채운 뒤 쓰는 게 아니라, 핵심 문제만 깊게 묻고 → 방향 결정 1콜(≤4문항 배치) → **즉시 4종 문서 초안** → 확인 카드 1콜로 간다.
- 데이터 모델·Phase 분리는 **묻지 않고 설계해서 초안에 반영** — 확인은 초안 preview로 받는다 (백지 질문보다 구체물 교정이 정확하다는 A/B 검증 결과 반영).
- **가정 원장(assumption ledger) 신설**: 미확정 지점은 시장 관행 기본값 채택 + `> ⚠️ 가정:` 블록 표시 + `01_PRD.md` 말미 `## 가정 원장` 목록. 확인 못 받은 항목은 납품 시 잔여 가정 목록으로 노출. `/goaljaby` 연계 시 검증 문서가 참조 가능.
- **질문 예산 명문화**: 탐침 1회(재탐침 +1) + AskUserQuestion 2콜(콜당 ≤4문항). Turn 1 Mom Test 탐침과 §2a 조기 종료 금지는 그대로 유지.
- 근거: gjc deep-interview 분석 + 히든 트루스 A/B 검증(사전 등록 기준 4/4 통과 — 포착 6.0 vs 5.0, 잔존오류 0.67 vs 2.0, 응답수 3.33 vs 5.33, 앵커링 미검출). 정책: shared/questioning-policy.md §6.

### Added
- README 5개 언어(en/ko/ja/zh/es) + 히어로 이미지 (0.8.5 이후 서브모듈에 선반영됨)

## 0.8.4 — 2026-06-21

- The GitHub-star prompt is shown in the user's current language; on a fresh session with no language signal yet, it falls back to the language detected from your recent Claude sessions (else English).
- GitHub star is now **opt-in** — on first run the command asks once via AskUserQuestion (`네, ⭐ 눌러주기` / `아니요`) instead of auto-starring. The star logic moved into `setup.sh` and records the choice (`~/.gptaku-setup/<plugin>.star.json`) so it never re-asks. `setup.sh` no longer stars anything automatically.

## [0.7.4] - 2026-05-04

### Changed
- `references/domain-doc-sets.md`: 카탈로그(메뉴)에서 **동적 생성 가이드 + 참고 예시**로 프레이밍 전환
  - 도메인 8개 enum 라벨 → 패턴 학습용 예시
  - "동적 생성 절차" 섹션 강조 (4 차원: 요구사항 / 구조 / 도메인 특화 / AI 행동 규칙)
  - "이 문서를 메뉴로 사용 금지" 명시
- `references/document-templates.md` 사용 안내를 "선택/대체"에서 "예시 보고 즉석 정의"로 변경

### Why
v0.7.3의 domain-doc-sets.md 8 도메인 enum이 새 fossil 패턴이 됨.
사용자 지적: 카탈로그에 없는 도메인은 fallback으로 강제 → 예시 + 동적 생성으로 전환.

## [0.7.3] - 2026-05-04

### Added
- `references/domain-doc-sets.md` 신설 — 도메인별 4종 문서 카탈로그 (기본/B2B SaaS/1인 도구/이커머스/데이터/헬스케어/교육/콘텐츠 8 도메인)

### Changed
- `references/document-templates.md` 출력 구조 — 4종 floor는 사용자 예측가능성 본질로 유지, 문서 정의는 도메인별 가변 명시

### Preserved
- 4종 문서 강제 + README (사용자 예측가능성)
- AskUserQuestion Other 자동 제공 (자유 escape hatch)
- [NEEDS CLARIFICATION] 명시 (정직한 빈 칸)
- Phase 1/2/3 골격 (워크플로우 일관성)

## [0.7.2] - 2026-03-15

### Fixed
- Step 3/4/5 AskUserQuestion markdown collapse ("N lines hidden") 문제 해결 — 긴 마크다운을 텍스트 출력 후 간단한 확인 AskUserQuestion으로 분리

## [0.7.1] - 2026-03-14

### Fixed
- 크로스 플랫폼 경로 호환성 수정

## [0.7.0] - 2026-03-12

### Added
- Turn 1 동적 질문 생성 — 아이디어 분석 기반으로 맞춤형 인터뷰 질문 자동 생성

## [0.6.0] - 2026-03-10

### Fixed
- allowed-tools에서 AskUserQuestion 제거 — auto-approve로 UI가 렌더링되지 않던 버그 해결

## [0.5.1] - 2026-03-08

### Fixed
- Turn 1 아이디어 분석 기반 동적 질문 + 전체 간결화
- JSON 코드블록 제거, 자연어 Turn 기반 AskUserQuestion 패턴으로 전환

## [0.5.0] - 2026-03-06

### Changed
- 커맨드 파일에 전체 워크플로우 인라인 — Step 1-5 AskUserQuestion 동작 확인

## [0.4.1] - 2026-03-04

### Fixed
- AskUserQuestion JSON 코드블록 → 함수 호출 형식으로 변경

## [0.4.0] - 2026-03-03

### Fixed
- AskUserQuestion 도구 호출 보장 및 markdown preview UX 개선

## [0.3.3] - 2026-03-02

### Fixed
- AskUserQuestion 도구 호출 보장을 위한 SKILL.md 전면 개선 (7가지 근본 원인 해결)
  - 실행 앵커 강화: "WHEN TRIGGERED" 섹션을 구체적 실행 지시서(한국어)로 교체
  - 모든 AskUserQuestion 블록에 "EXECUTE:" 명령형 키워드 적용 (Step 1-5 전체)
  - Step 1 조건 분기 정리: "먼저 텍스트로 물어본 뒤" → Q0 주입 패턴으로 교체
  - Step 2 "먼저 텍스트로 기능 목록" 제거 → AskUserQuestion 옵션에 포함
  - Step 3 "텍스트로 데이터 구조 설명" 제거 → markdown 프리뷰로 대체
  - Step 4 "텍스트로 Phase 설명" 제거 → markdown 프리뷰로 대체
  - 모든 `{placeholder}` → `(동적: 설명)` 패턴으로 교체 (Step 2-5)
  - 질문 설계 규칙 테이블의 부정형 지시 → 긍정형 "EXECUTE:" 참조로 변경

## [0.3.2] - 2026-03-02

### Fixed
- Command file Execute 섹션: "located at" 정보 제공 → 명시적 Read 지시로 변경
  - SKILL.md + interview-guide.md 파일을 반드시 Read하도록 번호 리스트 추가
  - AskUserQuestion 도구 호출 필수 규칙 명시
  - 이 변경으로 SKILL.md가 로드되지 않아 AskUserQuestion이 텍스트로 출력되던 문제 해결

## [0.3.1] - 2026-03-02

### Fixed
- AskUserQuestion pseudo-code 7개를 JSON 형식으로 전환 — 도구 호출 보장
  - Step 1-5 질문 블록 전부 JSON 변환 + markdown preview 필드 추가

## [0.3.0] - 2026-02-25

### Changed
- CCPS v2.0 플러그인 표준으로 전체 구조 리팩토링
- SKILL.md frontmatter 추가 (name, description + 트리거 키워드)
- README.md를 CCPS v2.0 템플릿에 맞게 재작성

## [0.2.0] - 2026-02-24

### Changed
- 인터뷰 흐름 개선
- 4종 디자인 문서 출력 형식 정리

## [0.1.0] - 2026-02-23

### Added
- 최초 릴리스
- 인터뷰 기반 PRD 생성 스킬
- 데이터 모델, Phase 분리, 프로젝트 스펙 자동 생성
