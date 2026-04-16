---
name: hwpx
description: "한글(HWPX) 문서 생성/읽기/편집 스킬. .hwpx 파일, 한글 문서, Hancom, OWPML 관련 요청 시 사용."
---

# HWPX 문서 스킬 — 레퍼런스 복원 우선(XML-first) 워크플로우

한글(Hancom Office)의 HWPX 파일을 **XML 직접 작성** 중심으로 생성, 편집, 읽기할 수 있는 스킬.
HWPX는 ZIP 기반 XML 컨테이너(OWPML 표준)이다. python-hwpx API의 서식 버그를 완전히 우회하며, 세밀한 서식 제어가 가능하다.

## ⭐⭐ 1-커맨드 통합 엔트리포인트 (2026-04-17 확정) — `apply_school.py`

**한 학교당 HWPX 1개만 드롭**하면 끝. 사진 파일 불필요.

```bash
# 1) C:\Users\a\.claude\skills\hwpxskill\references\schools\ 에 학교 HWPX 1개 드롭
# 2) 아래 한 줄
python scripts/apply_school.py --body body.txt --output 결과.hwpx --open
```

**내부 4단계 자동 실행:**
1. `register_from_references.py` — 프로파일 + scaffold + BinData 전체 이미지 자동 갱신
2. `merge_school_template.py` — 헤더(로고/색상/슬로건/학교장/회신란) 100% 보존 + 본문 주입 + **Hybrid paraPr 패치** (원본 들여쓰기·줄간격 유지, JUSTIFY 양쪽 정렬만 강제)
3. `auto_fix_alignment.py` — 캡쳐 기반 좌·우 어긋남 검증 + 자동 재통일 루프 (최대 3회)
4. 한글로 결과 HWPX 자동 열기 (`--open`)

**핵심 옵션:**
- `--school 소일초` : 학교명 부분 일치로 HWPX 선택 (생략 시 references 최신)
- `--strict-align` : 본문 intent/left/right=0 + lineSpacing=125 까지 강제 (기본은 Hybrid)
- `--no-align` : 정렬 루프 스킵 (캡쳐 환경 없을 때)

**새 학교 교체**: 기존 등록 학교(예: 소일초)가 아닌 다른 학교 HWPX를 `references/schools/` 에 떨어뜨리고 `apply_school.py` 를 다시 실행하면 그 학교 서식으로 즉시 전환된다.

---

## ⭐ 모범 워크플로우 (2026-04-16 확정) — `merge_school_template.py`

**가장 단순하고 정렬 완벽한 방식**: 학교 가정통신문 hwpx 1개 + 본문 txt → 헤더 디자인 100% 보존 + 본문만 모범 정렬 적용.

```bash
python scripts/merge_school_template.py \
  --school-hwpx 학교_가정통신문.hwpx \
  --body body.txt \
  --output 결과.hwpx
```

**자동 처리:**
- 본문 셀 자동 식별 (nested table 없는 셀 중 paragraph 수 max)
- 본문 paraPr/charPr 강제 통일 (학교 본문 mode ID)
- 그 paraPr 정의 패치: `intent=0`, `left=0`, `right=0`, `align=JUSTIFY`, `lineSpacing=125%`
- 본문 부족 시 마지막 paragraph 복제 추가
- `<hp:linesegarray>` 전부 제거 (뷰어 재계산)
- 학교 hwpx 자체로 패킹 (헤더/로고/회신란/학교장 모두 그대로)

**body.txt 작성 가이드:**
- 긴 단락 (여러 문장 합쳐 wrap 유발 → JUSTIFY 양쪽 정렬 효과)
- 소제목 (■) 다음 빈 줄 → 본문
- 짧은 헤딩(가/나/다)은 짧은 줄 OK
- 샘플: `templates/body_sample_wrap.txt`

**검증:**
- 캡쳐: `scripts/capture_clean.py` (Windows 한글 자동 열기 + 1쪽/2쪽 캡쳐)
- 정렬 검증: `scripts/align_by_capture.py` (modal X 어긋난 행 검출)

---

## 자동 라우팅 — 사용자 명령별 스크립트 매핑

사용자가 아래 표현을 쓰면 **지정된 스크립트를 읽고 자동 실행**한다.
(Claude Code · Antigravity 등 모든 AI 어시스턴트가 이 매핑을 따를 것)

| 사용자 표현 | 실행 스크립트 | 설명 |
|-----------|-------------|------|
| **"가정통신문 만들어줘" · "○○초 서식으로" · "새 학교 서식 교체"** ⭐⭐ | **`scripts/apply_school.py`** | **2026-04-17 확정: 1-커맨드 통합 (등록+merge+정렬 자동화)** |
| **"학교 양식 그대로 + 본문" · "헤더 보존하고 본문만"** ⭐ | **`scripts/merge_school_template.py`** | 모범 (2026-04-16): 학교 hwpx base + 본문 셀 자동 식별 + Hybrid paraPr 패치 |
| "정렬 자동으로 맞춰줘" · "첫열 어긋남 수정" | `scripts/auto_fix_alignment.py` | 캡쳐 기반 좌·우 JUSTIFY 검증 + paraPr 재통일 루프 |
| **"이력서 채워줘" · "경력서 자동 기입" · "인적사항 넣어줘"** | **`scripts/fill_resume.py`** | `references/resume/templates/*.hwpx` 에 `profile.txt` 값을 {키} 플레이스홀더로 자동 치환 |
| "references 폴더에 양식 넣었어" · "한 번에 자동 등록" · "여러 학교 일괄 등록" | `scripts/register_from_references.py` | `references/schools/*.hwpx` 자동 등록 (헤더+로고 추출) |
| "학교 양식 등록해줘" · "템플릿 등록" · "우리 학교 가정통신문 양식이야" | `scripts/register_school.py` | 단일 HWPX → 프로파일 + scaffold 영구 등록 |
| "이 서식으로 바꿔줘" · "우리 학교용으로" · "헤더 교체" · "학교 바꿔줘" · "양식 적용" | `scripts/swap_school_header.py` | 외부 HWPX → 본인 학교 헤더 자동 교체 (scaffold 모드 자동) |
| "가정통신문 만들어줘" · "본문 채워줘" · "○○ 안내문 만들어줘" | `scripts/make_letter.py` (또는 `tests/make_*.py` 패턴) | 등록된 학교 scaffold + 본문/치환 dict로 가정통신문 생성 |
| "서식 캡쳐" · "`{키}` 치환" | `scripts/fill_form.py` | 레퍼런스 HWPX에 JSON 데이터 주입 |
| "검증해줘" · "점검해줘" | `scripts/verify_agents.py` | 3-에이전트 구조/드리프트/내용 검증 |

---

## 빠른 사용법 — 폴더 드롭으로 학교 자동 등록 (`register_from_references.py`)

**가장 쉬운 등록 방법** — 다른 학교 선생님이 본인 학교 가정통신문 한 개를 `references/schools/` 폴더에 그대로 떨어뜨리고 한 번 실행하면 끝.

```bash
# 1) 본인 학교 가정통신문 HWPX 한 개를 아래 경로에 복사
#    skills/hwpxskill/references/schools/우리학교_무엇이든.hwpx
# 2) 한 번 실행
python scripts/register_from_references.py [--overwrite]
```

**자동 처리:**
- 학교명 감지 (`○○초등학교`/`○○중학교`/`○○고등학교` 패턴)
- 헤더 정보 9필드 감지 (학교명·축약·슬로건·URL·전화·배너·배너2·배너2_축약·학교장)
- BinData 첫 이미지를 `templates/schools/<학교>/logo.<ext>` 로 추출 + 프로파일에 `로고_파일` 등록
- scaffold HWPX 영구 보관

이미 등록된 학교는 자동 스킵. `--overwrite` 로 강제 갱신.

---

## 빠른 사용법 — 단일 HWPX 등록 (`register_school.py`)

**목적:** 새 학교의 가정통신문 HWPX 한 개를 받아, 헤더 정보를 자동 감지해 `profiles/<학교>.json` 으로 저장하고, 원본 HWPX는 `templates/schools/<학교>/scaffold.hwpx` 로 복사해 영구 템플릿화. 이후 `swap_school_header.py --to profiles/<학교>.json` 호출 시 scaffold 모드가 자동 활성된다.

```bash
python scripts/register_school.py \
    --input "우리학교 가정통신문 원본.hwpx" \
    --name 우리학교 \
    [--overwrite]
```

**자동 감지 필드:** 학교명·학교명_축약·슬로건·URL·전화번호·배너·배너2·배너2_축약·학교장 (감지 실패 필드는 빈 문자열)

**등록 후 후속 작업:**
- 빈 필드는 손으로 보충 (예: 소일초 URL이 자동 감지 안 되면 직접 입력)
- 로고 이미지 교체가 필요하면 프로파일에 `"로고_파일": "templates/.../image.JPG"` 추가

---

## 빠른 사용법 — 가정통신문 본문 생성 (`make_letter.py`)

**목적:** 등록된 학교 scaffold를 base로, 본문 줄 리스트(또는 치환 dict)와 제목/날짜/학교장 변수만 받아 완성된 가정통신문 HWPX를 생성. 학교별 make_*.py를 새로 만들 필요 없이 공통 스크립트로 처리.

### 권장 모드: `--inspect` → `--auto-body` (모든 학교 양식 공통)
```bash
# 1) scaffold의 본문 후보 hp:t 목록 확인 (헤더·법령 안내 제외)
python scripts/make_letter.py --school 한빛중학교 --output _.hwpx --inspect

# 2) 같은 줄 수로 새 본문 작성 (body.txt) → 1:1 자동 치환
python scripts/make_letter.py --school 한빛중학교 \
    --output 결과.hwpx --auto-body --body-file body.txt
```

**셀 분포 가이드 (중요):** scaffold가 표 중심이면 한 표 셀 안에 hp:t가 N개 있을 수 있다. 새 본문도 같은 위치에 같은 줄 수로 작성해야 셀 안 텍스트가 압축·줄바꿈 깨짐 없이 깔끔하게 정렬된다. `--inspect` 출력에서 줄 #1~N 순서가 곧 scaffold의 hp:t 순서.

### 모드 2: 본문 주입 (paraPrIDRef='24' 빈 문단 채우기) — 이음초 패턴
```bash
python scripts/make_letter.py \
    --school 인천이음초등학교 \
    --output "C:/Users/a/Desktop/이음_안내문.hwpx" \
    --title-from "녹색어머니회 모집 안내" --title "동아리 밴드부 모집 안내" \
    --body-file body.txt
```

### 모드 3: 치환 dict (REPLACEMENTS 적용)
```bash
python scripts/make_letter.py \
    --school 소일초등학교 \
    --output "C:/Users/a/Desktop/소일_안내문.hwpx" \
    --replace-json replacements.json
```

`replacements.json` 형식: `{"옛 문장": "새 문장", ...}`

### 옵션 요약
- `--auto-body`: scaffold 본문 hp:t를 자동 식별해 `--body`/`--body-file` 줄과 1:1 치환 (헤더·회신 라벨 보존)
- `--inspect`: 본문 후보를 출력하고 종료 (작성할 줄 수 확인용)
- `--body-file`: 본문 텍스트 파일 (UTF-8, 줄바꿈으로 구분)
- `--replace-json`: 옛→새 치환 dict (`{"옛":"새"}`)
- `--title` + `--title-from`: 제목 한 줄 치환 (둘 다 필수, `--title-from` 누락 시 경고 후 무시)
- `--date` + `--date-from`: 발송일 치환
- `--no-validate`: 빌드 후 validate.py 호출 생략

### 자동 동작
- 프로파일에 `로고_파일` 키가 있으면 BinData 첫 이미지를 그 파일로 자동 교체
- 빌드 후 자동으로 `validate.py` 호출 (PASS 메시지 출력)

---

## 빠른 사용법 — 학교 헤더 자동 교체 (`swap_school_header.py`)

**목적:** 다른 학교 선생님이 만든 가정통신문 HWPX를 받아, 본인 학교 프로파일 하나만으로 학교명·슬로건·URL·전화·배너·학교장·로고 이미지를 **자동 감지·일괄 교체**. 양방향(이음↔타학교) 모두 지원.

### 기본 실행 (자동 감지)
```bash
python scripts/swap_school_header.py \
    --input "외부학교 가정통신문.hwpx" \
    --to profiles/본인학교.json \
    --output "결과.hwpx"
```

- `--from` 미지정 시 **외부 HWPX 내의 학교명/전화/URL/슬로건/배너/학교장 자동 감지**
- 로고 이미지: `profiles/본인학교.json` 의 `로고_파일` 경로를 BinData 내 첫 이미지에 덮어씀

### 프로파일 JSON 형식 (`profiles/본인학교.json`)
```json
{
  "학교명": "인천이음초등학교",
  "학교명_축약": "이음학교",
  "슬로건": "함께 걷고 나누는 꿈키움 행복 이음학교",
  "URL": "http://ieum.icees.kr",
  "전화번호": "032) 870-8400",
  "배너": "배움·이해·실천·공감",
  "배너2": "INCHEON IEUM ELEMENTARY SCHOOL",
  "배너2_축약": "이음교육",
  "학교장": "인천이음초등학교장",
  "로고_파일": "templates/가정통신문/BinData/image1.JPG"
}
```

### 자동 감지 규칙
| 필드 | 감지 방법 |
|-----|---------|
| 학교장 | `[가-힣]+(초등\|중\|고등)학교장` |
| 학교명 | 학교장의 base 또는 `[가-힣]+(초등\|중\|고등)학교` 첫 매칭 |
| 전화번호 | `0\d{1,2}\)\s*\d{3,4}-\d{4}` 또는 `0\d{1,2}-\d{3,4}-\d{4}` |
| URL | `https?://...(kr\|com\|net\|org)` |
| 슬로건 | 앞쪽 20개 `<hp:t>` 중 8~30자 한글 문장 (학교명·이메일·URL 제외) |
| 학교명_축약 | `[가-힣]+교육` 패턴 |
| 배너 | 영문 5~40자 또는 `·` 포함 4~20자 한글 |
| 배너2_축약 | 4자 한글 중 고유문자 ≤2종 (하하호호 패턴) |

### 실제 라우팅 시 AI 어시스턴트의 동작 순서
사용자가 HWPX를 첨부하며 **"이 서식으로 바꿔줘"** 류 명령을 내리면:

1. **이 SKILL.md 파일을 읽고** 위 라우팅 테이블 참조
2. 기본 타깃 프로파일: `profiles/인천이음초등학교.json` (사용자가 다른 학교 지정 시 그 프로파일)
3. `swap_school_header.py --input <첨부> --to <프로파일> --output "C:\Users\a\Desktop\<결과>.hwpx"` 실행
4. 실행 로그에서 자동 감지된 8개 필드 확인
5. `validate.py` 로 구조 검증 (PASS 필수)
6. **`os.startfile()`로 결과 HWPX 열기** (시각 확인 원칙)
7. 임시 캡쳐 파일 있으면 삭제

---

## 빠른 사용법 — 서식 캡쳐 → 데이터 입력 (Mac 스타일 워크플로우)

### `fill_form.py` — 레퍼런스 HWPX에 임의 데이터 채우기

한글에서 원하는 위치에 `{학생명}`, `{날짜}` 등 플레이스홀더를 입력 후 저장하면, JSON 데이터로 자동 치환.

```bash
# 1) 한글에서 my_form.hwpx 준비 — 바꾸고 싶은 텍스트 대신 {키} 입력
# 2) JSON 데이터 작성 (예: person.json)
python scripts/fill_form.py --reference my_form.hwpx --data person.json --output result.hwpx

# 또는 텍스트 자체를 직접 찾아 교체 (플레이스홀더 없이)
python scripts/fill_form.py --reference original.hwpx --data mapping.json --output result.hwpx --literal
```

- 레퍼런스의 header.xml, 이미지(BinData), 모든 구조를 100% 보존
- section0.xml의 `{키}` 텍스트만 치환
- `_` 접두사 키는 JSON 주석용으로 무시됨

### `verify_agents.py` — Agent Teams 3단계 자동 검증

세 개의 전문 에이전트가 결과 HWPX를 교차 검증.

```bash
python scripts/verify_agents.py --output result.hwpx --data person.json \
  [--reference original.hwpx] [--report verify_report.json]
```

| 에이전트 | 역할 | 사용 스크립트 |
|---------|------|-------------|
| 1 | 구조 검증 (ZIP/XML 무결성) | `validate.py` |
| 2 | 서식 드리프트 검증 (페이지/표) | `page_guard.py` (레퍼런스 필요) |
| 3 | 치환 데이터 존재 확인 | section0.xml `<hp:t>` 직접 파싱 |

- 최종 PASS/FAIL + 상세 리포트 JSON 저장
- 에이전트 2는 `--reference`가 있을 때만 실행

### 테스트 실행

```bash
# 1) 가정통신문 양식 HWPX 생성 (플레이스홀더 포함)
python tests/make_test_form.py
# → tests/form_template.hwpx

# 2) 임의 인물 데이터로 채우기
python scripts/fill_form.py --reference tests/form_template.hwpx \
  --data tests/sample_person.json --output tests/result_test.hwpx

# 3) Agent Teams 검증
python scripts/verify_agents.py --output tests/result_test.hwpx \
  --data tests/sample_person.json --report tests/verify_report.json
```

---

## 기본 동작 모드 (필수): 첨부 HWPX 분석 → 고유 XML 복원(99% 근접) → 요청 반영 재작성

사용자가 `.hwpx`를 첨부한 경우, 이 스킬은 아래 순서를 **기본값**으로 따른다.

1. **레퍼런스 확보**: 첨부된 HWPX를 기준 문서로 사용
2. **심층 분석/추출**: `analyze_template.py`로 `header.xml`, `section0.xml` 추출
3. **구조 복원**: header 스타일 ID/표 구조/셀 병합/여백/문단 흐름을 최대한 동일하게 유지
4. **요청 반영 재작성**: 사용자가 요구한 텍스트/데이터만 교체하고 구조는 보존
5. **빌드/검증**: `build_hwpx.py` + `validate.py`로 결과 산출 및 무결성 확인
6. **쪽수 가드(필수)**: `page_guard.py`로 레퍼런스 대비 페이지 드리프트 위험 검사

### 99% 근접 복원 기준 (실무 체크리스트)

- `charPrIDRef`, `paraPrIDRef`, `borderFillIDRef` 참조 체계 동일
- 표의 `rowCnt`, `colCnt`, `colSpan`, `rowSpan`, `cellSz`, `cellMargin` 동일
- 문단 순서, 문단 수, 주요 빈 줄/구획 위치 동일
- 페이지/여백/섹션(secPr) 동일
- 변경은 사용자 요청 범위(본문 텍스트, 값, 항목명 등)로 제한

### 쪽수 동일(100%) 필수 기준

- 사용자가 레퍼런스를 제공한 경우 **결과 문서의 최종 쪽수는 레퍼런스와 동일해야 한다**
- 쪽수가 늘어날 가능성이 보이면 먼저 텍스트를 압축/요약해서 기존 레이아웃에 맞춘다
- 사용자 명시 요청 없이 `hp:p`, `hp:tbl`, `rowCnt`, `colCnt`, `pageBreak`, `secPr`를 변경하지 않는다
- `validate.py` 통과만으로 완료 처리하지 않는다. 반드시 `page_guard.py`도 통과해야 한다
- `page_guard.py` 실패 시 결과를 완료로 제출하지 않고, 원인(길이 과다/구조 변경)을 수정 후 재빌드한다
- 가능하면 한글(또는 사용자의 확인) 기준 최종 쪽수 값을 확인하고 레퍼런스와 일치 여부를 재확인한다

### 기본 실행 명령 (첨부 레퍼런스가 있을 때)

```bash
source "$VENV"

# 1) 레퍼런스 분석 + XML 추출
python3 "$SKILL_DIR/scripts/analyze_template.py" reference.hwpx \
  --extract-header /tmp/ref_header.xml \
  --extract-section /tmp/ref_section.xml

# 2) /tmp/ref_section.xml을 복제해 /tmp/new_section0.xml 작성
#    (구조 유지, 텍스트/데이터만 요청에 맞게 수정)

# 3) 복원 빌드
python3 "$SKILL_DIR/scripts/build_hwpx.py" \
  --header /tmp/ref_header.xml \
  --section /tmp/new_section0.xml \
  --output result.hwpx

# 4) 검증
python3 "$SKILL_DIR/scripts/validate.py" result.hwpx

# 5) 쪽수 드리프트 가드 (필수)
python3 "$SKILL_DIR/scripts/page_guard.py" \
  --reference reference.hwpx \
  --output result.hwpx
```

## 환경

```
# SKILL_DIR는 이 SKILL.md가 위치한 디렉토리의 절대 경로로 설정
SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"   # 스크립트 내에서
# 또는 Claude Code가 자동으로 주입하는 base directory 경로를 사용

# Python 가상환경 (프로젝트에 맞게 설정)
VENV="<프로젝트>/.venv/bin/activate"
```

모든 Python 실행 시:
```bash
# 프로젝트의 .venv를 활성화 (pip install lxml 필요)
source "$VENV"
```

## 디렉토리 구조

```
.claude/skills/hwpx/
├── SKILL.md                              # 이 파일
├── scripts/
│   ├── office/
│   │   ├── unpack.py                     # HWPX → 디렉토리 (XML pretty-print)
│   │   └── pack.py                       # 디렉토리 → HWPX
│   ├── build_hwpx.py                     # 템플릿 + XML → .hwpx 조립 (핵심)
│   ├── analyze_template.py               # HWPX 심층 분석 (레퍼런스 기반 생성용)
│   ├── validate.py                       # HWPX 구조 검증
│   ├── page_guard.py                     # 레퍼런스 대비 페이지 드리프트 위험 검사
│   └── text_extract.py                   # 텍스트 추출
├── templates/
│   ├── base/                             # 베이스 템플릿 (Skeleton 기반)
│   │   ├── mimetype, META-INF/*, version.xml, settings.xml, Preview/*
│   │   └── Contents/ (header.xml, section0.xml, content.hpf)
│   ├── gonmun/                           # 공문 오버레이 (header.xml, section0.xml)
│   ├── report/                           # 보고서 오버레이
│   ├── minutes/                          # 회의록 오버레이
│   ├── proposal/                         # 제안서/사업개요 오버레이 (색상 헤더바, 번호 배지)
│   └── 가정통신문/                        # 가정통신문 오버레이 (학교 서식, 이중테두리 프레임)
│       ├── header.xml                    # 55개 charPr + 45개 paraPr + 13개 borderFill
│       ├── section0.xml                  # 본문 (헤더표 + 본문프레임표)
│       └── 예시 가정통신문.hwpx           # 레퍼런스 원본
└── references/
    └── hwpx-format.md                    # OWPML XML 요소 레퍼런스
```

---

## 워크플로우 1: XML-first 문서 생성 (보조 워크플로우, 레퍼런스 파일이 없을 때만)

### 흐름

1. **템플릿 선택** (base/gonmun/report/minutes/proposal)
2. **section0.xml 작성** (본문 내용)
3. **(선택) header.xml 수정** (새 스타일 추가 필요 시)
4. **build_hwpx.py로 빌드**
5. **validate.py로 검증**

> 원칙: 사용자가 레퍼런스 HWPX를 제공한 경우에는 이 워크플로우 대신 상단의 "기본 동작 모드(레퍼런스 복원 우선)"를 사용한다.

### 기본 사용법

```bash
source "$VENV"

# 빈 문서 (base 템플릿)
python3 "$SKILL_DIR/scripts/build_hwpx.py" --output result.hwpx

# 템플릿 사용
python3 "$SKILL_DIR/scripts/build_hwpx.py" --template gonmun --output result.hwpx

# 커스텀 section0.xml 오버라이드
python3 "$SKILL_DIR/scripts/build_hwpx.py" --template gonmun --section my_section0.xml --output result.hwpx

# header도 오버라이드
python3 "$SKILL_DIR/scripts/build_hwpx.py" --header my_header.xml --section my_section0.xml --output result.hwpx

# 메타데이터 설정
python3 "$SKILL_DIR/scripts/build_hwpx.py" --template report --section my.xml \
  --title "제목" --creator "작성자" --output result.hwpx
```

### 실전 패턴: section0.xml을 인라인 작성 → 빌드

```bash
# 1. section0.xml을 임시파일로 작성
SECTION=$(mktemp /tmp/section0_XXXX.xml)
cat > "$SECTION" << 'XMLEOF'
<?xml version='1.0' encoding='UTF-8'?>
<hs:sec xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"
        xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section">
  <!-- secPr 포함 첫 문단 (base/section0.xml에서 복사) -->
  <!-- ... -->
  <hp:p id="1000000002" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
    <hp:run charPrIDRef="0">
      <hp:t>본문 내용</hp:t>
    </hp:run>
  </hp:p>
</hs:sec>
XMLEOF

# 2. 빌드
python3 "$SKILL_DIR/scripts/build_hwpx.py" --section "$SECTION" --output result.hwpx

# 3. 정리
rm -f "$SECTION"
```

---

## section0.xml 작성 가이드

### 필수 구조

section0.xml의 첫 문단(`<hp:p>`)의 첫 런(`<hp:run>`)에 반드시 `<hp:secPr>`과 `<hp:colPr>` 포함:

```xml
<hp:p id="1000000001" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
  <hp:run charPrIDRef="0">
    <hp:secPr ...>
      <!-- 페이지 크기, 여백, 각주/미주 설정 등 -->
    </hp:secPr>
    <hp:ctrl>
      <hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/>
    </hp:ctrl>
  </hp:run>
  <hp:run charPrIDRef="0"><hp:t/></hp:run>
</hp:p>
```

**Tip**: `templates/base/Contents/section0.xml` 의 첫 문단을 그대로 복사하면 된다.

### 문단

```xml
<hp:p id="고유ID" paraPrIDRef="문단스타일ID" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
  <hp:run charPrIDRef="글자스타일ID">
    <hp:t>텍스트 내용</hp:t>
  </hp:run>
</hp:p>
```

### 빈 줄

```xml
<hp:p id="고유ID" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
  <hp:run charPrIDRef="0"><hp:t/></hp:run>
</hp:p>
```

### 서식 혼합 런 (한 문단에 여러 스타일)

```xml
<hp:p id="고유ID" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
  <hp:run charPrIDRef="0"><hp:t>일반 텍스트 </hp:t></hp:run>
  <hp:run charPrIDRef="7"><hp:t>볼드 텍스트</hp:t></hp:run>
  <hp:run charPrIDRef="0"><hp:t> 다시 일반</hp:t></hp:run>
</hp:p>
```

### 표 작성법

```xml
<hp:p id="고유ID" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">
  <hp:run charPrIDRef="0">
    <hp:tbl id="고유ID" zOrder="0" numberingType="TABLE" textWrap="TOP_AND_BOTTOM"
            textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" pageBreak="CELL"
            repeatHeader="0" rowCnt="행수" colCnt="열수" cellSpacing="0"
            borderFillIDRef="3" noAdjust="0">
      <hp:sz width="42520" widthRelTo="ABSOLUTE" height="전체높이" heightRelTo="ABSOLUTE" protect="0"/>
      <hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0"
              holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP"
              horzAlign="LEFT" vertOffset="0" horzOffset="0"/>
      <hp:outMargin left="0" right="0" top="0" bottom="0"/>
      <hp:inMargin left="0" right="0" top="0" bottom="0"/>
      <hp:tr>
        <hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="1" borderFillIDRef="4">
          <hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="CENTER"
                     linkListIDRef="0" linkListNextIDRef="0" textWidth="0" textHeight="0"
                     hasTextRef="0" hasNumRef="0">
            <hp:p paraPrIDRef="21" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0" id="고유ID">
              <hp:run charPrIDRef="9"><hp:t>헤더 셀</hp:t></hp:run>
            </hp:p>
          </hp:subList>
          <hp:cellAddr colAddr="0" rowAddr="0"/>
          <hp:cellSpan colSpan="1" rowSpan="1"/>
          <hp:cellSz width="열너비" height="행높이"/>
          <hp:cellMargin left="0" right="0" top="0" bottom="0"/>
        </hp:tc>
        <!-- 나머지 셀... -->
      </hp:tr>
    </hp:tbl>
  </hp:run>
</hp:p>
```

### 표 크기 계산

- **A4 본문폭**: 42520 HWPUNIT = 59528(용지) - 8504×2(좌우여백)
- **열 너비 합 = 본문폭** (42520)
- 예: 3열 균등 → 14173 + 14173 + 14174 = 42520
- 예: 2열 (라벨:내용 = 1:4) → 8504 + 34016 = 42520
- **행 높이**: 셀당 보통 2400~3600 HWPUNIT

### ID 규칙

- 문단 id: `1000000001`부터 순차 증가
- 표 id: `1000000099` 등 별도 범위 사용 권장
- 모든 id는 문서 내 고유해야 함

---

## header.xml 수정 가이드

### 커스텀 스타일 추가 방법

1. `templates/base/Contents/header.xml` 복사
2. 필요한 charPr/paraPr/borderFill 추가
3. 각 그룹의 `itemCnt` 속성 업데이트

### charPr 추가 예시 (볼드 14pt)

```xml
<hh:charPr id="8" height="1400" textColor="#000000" shadeColor="none"
           useFontSpace="0" useKerning="0" symMark="NONE" borderFillIDRef="2">
  <hh:fontRef hangul="1" latin="1" hanja="1" japanese="1" other="1" symbol="1" user="1"/>
  <hh:ratio hangul="100" latin="100" hanja="100" japanese="100" other="100" symbol="100" user="100"/>
  <hh:spacing hangul="0" latin="0" hanja="0" japanese="0" other="0" symbol="0" user="0"/>
  <hh:relSz hangul="100" latin="100" hanja="100" japanese="100" other="100" symbol="100" user="100"/>
  <hh:offset hangul="0" latin="0" hanja="0" japanese="0" other="0" symbol="0" user="0"/>
  <hh:bold/>
  <hh:underline type="NONE" shape="SOLID" color="#000000"/>
  <hh:strikeout shape="NONE" color="#000000"/>
  <hh:outline type="NONE"/>
  <hh:shadow type="NONE" color="#C0C0C0" offsetX="10" offsetY="10"/>
</hh:charPr>
```

### 폰트 참조 체계

- `fontRef` 값은 `fontfaces`에 정의된 font id
- `hangul="0"` → 함초롬돋움 (고딕)
- `hangul="1"` → 함초롬바탕 (명조)
- 7개 언어 모두 동일하게 설정

### paraPr 추가 시 주의

- 반드시 `hp:switch` 구조 포함 (`hp:case` + `hp:default`)
- `hp:case`와 `hp:default`의 값은 보통 동일 (또는 default가 2배)
- `borderFillIDRef="2"` 유지

---

## 템플릿별 스타일 ID 맵

### base (기본)

| ID | 유형 | 설명 |
|----|------|------|
| charPr 0 | 글자 | 10pt 함초롬바탕, 기본 |
| charPr 1 | 글자 | 10pt 함초롬돋움 |
| charPr 2~6 | 글자 | Skeleton 기본 스타일 |
| paraPr 0 | 문단 | JUSTIFY, 160% 줄간격 |
| paraPr 1~19 | 문단 | Skeleton 기본 (개요, 각주 등) |
| borderFill 1 | 테두리 | 없음 (페이지 보더) |
| borderFill 2 | 테두리 | 없음 + 투명배경 (참조용) |

### gonmun (공문) — base + 추가

| ID | 유형 | 설명 |
|----|------|------|
| charPr 7 | 글자 | 22pt 볼드 함초롬바탕 (기관명/제목) |
| charPr 8 | 글자 | 16pt 볼드 함초롬바탕 (서명자) |
| charPr 9 | 글자 | 8pt 함초롬바탕 (하단 연락처) |
| charPr 10 | 글자 | 10pt 볼드 함초롬바탕 (표 헤더) |
| paraPr 20 | 문단 | CENTER, 160% 줄간격 |
| paraPr 21 | 문단 | CENTER, 130% (표 셀) |
| paraPr 22 | 문단 | JUSTIFY, 130% (표 셀) |
| borderFill 3 | 테두리 | SOLID 0.12mm 4면 |
| borderFill 4 | 테두리 | SOLID 0.12mm + #D6DCE4 배경 |

### report (보고서) — base + 추가

| ID | 유형 | 설명 |
|----|------|------|
| charPr 7 | 글자 | 20pt 볼드 (문서 제목) |
| charPr 8 | 글자 | 14pt 볼드 (소제목) |
| charPr 9 | 글자 | 10pt 볼드 (표 헤더) |
| charPr 10 | 글자 | 10pt 볼드+밑줄 (강조 텍스트) |
| charPr 11 | 글자 | 9pt 함초롬바탕 (소형/각주) |
| charPr 12 | 글자 | 16pt 볼드 함초롬바탕 (1줄 제목) |
| charPr 13 | 글자 | 12pt 볼드 함초롬돋움 (섹션 헤더) |
| paraPr 20~22 | 문단 | CENTER/JUSTIFY 변형 |
| paraPr 23 | 문단 | RIGHT 정렬, 160% 줄간격 |
| paraPr 24 | 문단 | JUSTIFY, left 600 (□ 체크항목 들여쓰기) |
| paraPr 25 | 문단 | JUSTIFY, left 1200 (하위항목 ①②③ 들여쓰기) |
| paraPr 26 | 문단 | JUSTIFY, left 1800 (깊은 하위항목 - 들여쓰기) |
| paraPr 27 | 문단 | LEFT, 상하단 테두리선 (섹션 헤더용), prev 400 |
| borderFill 3 | 테두리 | SOLID 0.12mm 4면 |
| borderFill 4 | 테두리 | SOLID 0.12mm + #DAEEF3 배경 |
| borderFill 5 | 테두리 | 상단 0.4mm 굵은선 + 하단 0.12mm 얇은선 (섹션 헤더) |

**들여쓰기 규칙**: 공백 문자가 아닌 반드시 paraPr의 left margin 사용. □ 항목은 paraPr 24, 하위 ①②③ 는 paraPr 25, 깊은 - 항목은 paraPr 26.

**섹션 헤더 규칙**: paraPr 27 + charPr 13 조합. 문단 테두리(borderFillIDRef="5")로 상단 굵은선 + 하단 얇은선 자동 표시.

### minutes (회의록) — base + 추가

| ID | 유형 | 설명 |
|----|------|------|
| charPr 7 | 글자 | 18pt 볼드 (제목) |
| charPr 8 | 글자 | 12pt 볼드 (섹션 라벨) |
| charPr 9 | 글자 | 10pt 볼드 (표 헤더) |
| paraPr 20~22 | 문단 | CENTER/JUSTIFY 변형 |
| borderFill 3 | 테두리 | SOLID 0.12mm 4면 |
| borderFill 4 | 테두리 | SOLID 0.12mm + #E2EFDA 배경 |

### proposal (제안서/사업개요) — base + 추가

시각적 구분이 필요한 공식 문서용. 색상 배경 헤더바와 번호 배지를 표(table) 기반 레이아웃으로 구현.

| ID | 유형 | 설명 |
|----|------|------|
| charPr 7 | 글자 | 20pt 볼드 함초롬바탕 (문서 제목) |
| charPr 8 | 글자 | 14pt 볼드 함초롬바탕 (소제목) |
| charPr 9 | 글자 | 10pt 볼드 함초롬바탕 (표 헤더) |
| charPr 10 | 글자 | 14pt 볼드 흰색 함초롬돋움 (대항목 번호, 녹색 배경) |
| charPr 11 | 글자 | 11pt 볼드 흰색 함초롬돋움 (소항목 번호, 파란 배경) |
| paraPr 20 | 문단 | CENTER, 160% 줄간격 |
| paraPr 21 | 문단 | CENTER, 130% (표 셀) |
| paraPr 22 | 문단 | JUSTIFY, 130% (표 셀) |
| borderFill 3 | 테두리 | SOLID 0.12mm 4면 |
| borderFill 4 | 테두리 | SOLID 0.12mm + #DAEEF3 배경 |
| borderFill 5 | 테두리 | 올리브녹색 배경 #7B8B3D (대항목 번호 셀) |
| borderFill 6 | 테두리 | 연한 회색 배경 #F2F2F2 + 회색 테두리 (대항목 제목 셀) |
| borderFill 7 | 테두리 | 파란색 배경 #4472C4 (소항목 번호 배지) |
| borderFill 8 | 테두리 | 하단 테두리만 #D0D0D0 (소항목 제목 영역) |

#### proposal 레이아웃 패턴

**대항목 헤더** (2셀 표: 번호 + 제목):
```xml
<!-- borderFillIDRef="5" + charPrIDRef="10" → 녹색배경 흰색 로마숫자 -->
<!-- borderFillIDRef="6" + charPrIDRef="8"  → 회색배경 검정 볼드 제목 -->
```

**소항목 헤더** (2셀 표: 번호배지 + 제목):
```xml
<!-- borderFillIDRef="7" + charPrIDRef="11" → 파란배경 흰색 아라비아숫자 -->
<!-- borderFillIDRef="8" + charPrIDRef="8"  → 하단선만 검정 볼드 제목 -->
```

### 가정통신문 — 인천이음초등학교 가정통신문 서식

**학교 정보**: 인천이음초등학교, 교훈 "함께 걷고 나누는 꿈키움 행복 이음학교", http://ieum.icees.kr, ☎ 032) 870-8400
**교표 이미지**: 헤더.hwpx에 포함 (BinData/image1.JPG, binaryItemIDRef="image1")

**페이지 설정**: A4, 좌우여백=4818(17mm), 상단여백=2834(10mm), 하단=0, 꼬리말=2834. 본문폭=49892

**전체 구조**: 1개의 `<hp:p>` 안에 모든 콘텐츠 포함 (표 2개가 순차 배치)
- **헤더표** (3열×2행, borderFill=4): 교표+이미지(col0, rowSpan=2) + 교훈(col1, row0) + 연락처(col2, rowSpan=2) + "가 정 통 신 문"(col1, row1)
- **본문프레임표** (1열×2행): 제목행(borderFill=9 이중선 상단) + 내용행(borderFill=10 이중선 하단)

#### 폰트 정의 (11종)
| ID | 폰트 |
|----|------|
| 0 | 굴림 |
| 1 | 돋움 |
| 2 | 맑은 고딕 |
| 3 | 함초롬돋움 |
| 4 | 함초롬바탕 |
| 5 | HY신명조 |
| 6 | 한양견고딕 |
| 7 | HY울릉도L |
| 8 | 산돌고딕 L |
| 9 | Yoon가변 윤고딕 340_TT |
| 10 | -윤고딕120 |

#### charPr (25개) — 전체 목록
| ID | 설명 | 용도 |
|----|------|------|
| 0 | 10pt 함초롬바탕 | 기본 |
| 1 | 10pt 함초롬바탕 | secPr 문단 기본 |
| 6 | 11pt 함초롬돋움 볼드 | 헤더 run |
| 9 | 24pt 굴림 | 제목행 내부 기준 |
| 11 | 13pt 함초롬돋움 | **날짜** |
| 13 | 11pt 맑은 고딕 | **본문 기본 텍스트** |
| 17 | 16pt 함초롬돋움 spacing=50 볼드 | **학교장 서명** |
| 18 | 19pt 함초롬돋움 볼드 | **문서 제목** (제목행 내부표) |
| 19 | 14pt 맑은 고딕 | 교표 셀 |
| 20 | 11pt 굴림 spacing=1 볼드 | **교훈** |
| 21 | 12pt 함초롬바탕 spacing=-4 볼드 | **교육목표** (배움·이해·실천·공감) |
| 22 | 11pt 함초롬돋움 볼드 | 연락처/하이퍼링크 컨텍스트 |
| 23 | 11pt 함초롬돋움 #0000FF 볼드+밑줄 | **하이퍼링크** |
| 24 | 27pt 함초롬돋움 볼드 | **"가 정 통 신 문" 타이틀** |

#### paraPr (29개) — 주요
| ID | 설명 |
|----|------|
| 3 | CENTER 150% (교훈 셀 base) |
| 15 | JUSTIFY 160% (secPr 문단) |
| 16 | CENTER 130% (교표 셀) |
| 17 | CENTER 100% (교훈 가운데) |
| 18 | CENTER 160% (교육목표/연락처, 문서 제목) |
| 19 | CENTER 145% intent=-44612 (제목행 내부표) |
| 24 | JUSTIFY 125% intent=-4115 left=200 right=200 (**본문 내용**) |
| 25 | CENTER 180% left=200 right=200 (**날짜**) |
| 26 | CENTER 180% intent=-6515 left=200 right=200 (**학교장**) |
| 27 | CENTER 160% (연락처 셀) |
| 28 | CENTER 130% (**"가 정 통 신 문" 타이틀 셀**) |

#### borderFill (12개)
| ID | 설명 |
|----|------|
| 1 | 없음 (페이지 보더) |
| 2 | SOLID 0.12mm 4면 (내부표 기본) |
| 4 | SOLID 0.12mm 4면 (헤더표/본문프레임표 외곽) |
| 6 | 상단 0.6mm, 나머지 0.12mm (교훈 셀) |
| 7 | 하단 0.6mm, 나머지 0.12mm (가정통신문 타이틀 셀) |
| 8 | 우+상+하 0.6mm, 좌 0.12mm (연락처 셀) |
| 9 | DOUBLE_SLIM 0.5mm 좌+우+상, 하 없음 (본문 제목행) |
| 10 | DOUBLE_SLIM 0.5mm 좌+우+하, 상 없음 (본문 내용행) |
| 11 | 상+하 SOLID 0.12mm만 (제목 내부표 셀) |
| 12 | 좌 0.6mm, 나머지 0.6mm/0.12mm (교표 셀) |

#### 레이아웃 상세

**헤더표** (49038×7911, 3열×2행):
```
┌─────────┬──────────────────┬──────────┐
│ 교표     │ 교훈 (col1,row0) │ 교육목표  │
│ (rowSpan │ charPr=20        │ (rowSpan │
│  =2)     │ 25779×2199       │  =2)     │
│ image1   ├──────────────────┤ charPr=21│
│ 10781×   │ 가 정 통 신 문    │ 12478×   │
│ 7911     │ charPr=24        │ 7911     │
│          │ 25779×5712       │ ☎ 연락처 │
└─────────┴──────────────────┴──────────┘
```

**본문프레임표** (48946×68484, 1열×2행):
```
╔══════════════════════════════════════╗  ← borderFill 9 (이중선 상단)
║  [제목 내부표: borderFill=11]         ║
║  19pt 볼드 함초롬돋움 (charPr=18)     ║
╟──────────────────────────────────────╢
║  본문 내용 (charPr=13, 맑은 고딕)     ║
║  paraPr=24 (JUSTIFY 125% left=200)   ║
║                                       ║
║  날짜: paraPr=25, charPr=11           ║
║  학교장: paraPr=26, charPr=17         ║
╚══════════════════════════════════════╝  ← borderFill 10 (이중선 하단)
```

**본문 내용행 cellMargin**: left=850, right=850, top=850, bottom=850

#### 가정통신문 작성 시 사용법

```bash
# --template 가정통신문 사용 (교표 이미지 자동 포함)
python3 "$SKILL_DIR/scripts/build_hwpx.py" \
  --template 가정통신문 \
  --section /tmp/new_section0.xml \
  --output result.hwpx
```

**핵심 패턴**: 헤더표는 section0.xml에서 그대로 복제(교표 이미지 참조 포함). 본문프레임표의 내용행 안 문단만 교체. charPr=13(본문), charPr=18(제목), charPr=11(날짜), charPr=17(학교장) 사용.

**여백 채우기 원칙**: 가정통신문 본문 내용행에는 42개의 빈 문단(paraPr=24)이 있다. 내용이 적으면 하단에 여백이 과도하게 남으므로, **모든 문단에 의미 있는 내용을 채워 여백이 최소화되도록 작성**한다. 필요 시 안내 내용을 구체적으로 서술하거나, 관련 참고사항·유의사항·Q&A·회신란(절취선+신청서) 등을 추가하여 지면을 충분히 활용할 것.

**주의**: `--template 가정통신문` 지정 시 헤더.hwpx의 BinData/image1.JPG가 자동으로 포함됨. `--header` 직접 지정 시에는 이미지가 누락되므로 반드시 `--template` 사용.

---

## 워크플로우 2: 기존 문서 편집 (unpack → Edit → pack)

```bash
source "$VENV"

# 1. HWPX → 디렉토리 (XML pretty-print)
python3 "$SKILL_DIR/scripts/office/unpack.py" document.hwpx ./unpacked/

# 2. XML 직접 편집 (Claude가 Read/Edit 도구로)
#    본문: ./unpacked/Contents/section0.xml
#    스타일: ./unpacked/Contents/header.xml

# 3. 다시 HWPX로 패키징
python3 "$SKILL_DIR/scripts/office/pack.py" ./unpacked/ edited.hwpx

# 4. 검증
python3 "$SKILL_DIR/scripts/validate.py" edited.hwpx
```

---

## 워크플로우 3: 읽기/텍스트 추출

```bash
source "$VENV"

# 순수 텍스트
python3 "$SKILL_DIR/scripts/text_extract.py" document.hwpx

# 테이블 포함
python3 "$SKILL_DIR/scripts/text_extract.py" document.hwpx --include-tables

# 마크다운 형식
python3 "$SKILL_DIR/scripts/text_extract.py" document.hwpx --format markdown
```

### Python API

```python
from hwpx import TextExtractor
with TextExtractor("document.hwpx") as ext:
    text = ext.extract_text(include_nested=True, object_behavior="nested")
    print(text)
```

---

## 워크플로우 4: 검증

```bash
source "$VENV"
python3 "$SKILL_DIR/scripts/validate.py" document.hwpx
```

검증 항목: ZIP 유효성, 필수 파일 존재, mimetype 내용/위치/압축방식, XML well-formedness

---

## 워크플로우 5: 레퍼런스 기반 문서 생성 (첨부 HWPX가 있을 때 기본 적용)

사용자가 제공한 HWPX 파일을 분석하여 동일한 레이아웃의 문서를 생성하는 워크플로우.
이 스킬에서는 첨부 레퍼런스가 존재하면 본 워크플로우를 기본으로 사용한다.

### 흐름

1. **분석** — `analyze_template.py`로 레퍼런스 문서 심층 분석
2. **header.xml 추출** — 레퍼런스의 스타일 정의를 그대로 사용
3. **section0.xml 작성** — 분석 결과의 구조를 따라 새 내용으로 작성
4. **빌드** — 추출한 header.xml + 새 section0.xml로 빌드
5. **검증** — `validate.py`
6. **쪽수 가드** — `page_guard.py` (실패 시 재수정)

### 사용법

```bash
source "$VENV"

# 1. 심층 분석 (구조 청사진 출력)
python3 "$SKILL_DIR/scripts/analyze_template.py" reference.hwpx

# 2. header.xml과 section0.xml을 추출하여 참고용으로 보관
python3 "$SKILL_DIR/scripts/analyze_template.py" reference.hwpx \
  --extract-header /tmp/ref_header.xml \
  --extract-section /tmp/ref_section.xml

# 3. 분석 결과를 보고 새 section0.xml 작성
#    - 동일한 charPrIDRef, paraPrIDRef 사용
#    - 동일한 테이블 구조 (열 수, 열 너비, 행 수, rowSpan/colSpan)
#    - 동일한 borderFillIDRef, cellMargin

# 4. 추출한 header.xml + 새 section0.xml로 빌드
python3 "$SKILL_DIR/scripts/build_hwpx.py" \
  --header /tmp/ref_header.xml \
  --section /tmp/new_section0.xml \
  --output result.hwpx

# 5. 검증
python3 "$SKILL_DIR/scripts/validate.py" result.hwpx

# 6. 쪽수 드리프트 가드 (필수)
python3 "$SKILL_DIR/scripts/page_guard.py" \
  --reference reference.hwpx \
  --output result.hwpx
```

### 분석 출력 항목

| 항목 | 설명 |
|------|------|
| 폰트 정의 | hangul/latin 폰트 매핑 |
| borderFill | 테두리 타입/두께 + 배경색 (각 면별 상세) |
| charPr | 글꼴 크기(pt), 폰트명, 색상, 볼드/이탤릭/밑줄/취소선, fontRef |
| paraPr | 정렬, 줄간격, 여백(left/right/prev/next/intent), heading, borderFillIDRef |
| 문서 구조 | 페이지 크기, 여백, 페이지 테두리, 본문폭 |
| 본문 상세 | 모든 문단의 id/paraPr/charPr + 텍스트 내용 |
| 표 상세 | 행×열, 열너비 배열, 셀별 span/margin/borderFill/vertAlign + 내용 |

### 핵심 원칙

- **charPrIDRef/paraPrIDRef를 그대로 사용**: 추출한 header.xml의 스타일 ID를 변경하지 말 것
- **열 너비 합계 = 본문폭**: 분석 결과의 열너비 배열을 그대로 복제
- **rowSpan/colSpan 패턴 유지**: 분석된 셀 병합 구조를 정확히 재현
- **cellMargin 보존**: 분석된 셀 여백 값을 동일하게 적용
- **페이지 증가 금지**: 사용자 명시 승인 없이 결과 쪽수를 늘리지 말 것
- **치환 우선 편집**: 새 문단/표 추가보다 기존 텍스트 노드 치환을 우선할 것

---

## 스크립트 요약

| 스크립트 | 용도 |
|----------|------|
| `scripts/build_hwpx.py` | **핵심** — 템플릿 + XML → HWPX 조립 |
| `scripts/analyze_template.py` | HWPX 심층 분석 (레퍼런스 기반 생성의 청사진) |
| `scripts/office/unpack.py` | HWPX → 디렉토리 (XML pretty-print) |
| `scripts/office/pack.py` | 디렉토리 → HWPX (mimetype first) |
| `scripts/validate.py` | HWPX 파일 구조 검증 |
| `scripts/page_guard.py` | 레퍼런스 대비 페이지 드리프트 위험 검사 (필수 게이트) |
| `scripts/text_extract.py` | HWPX 텍스트 추출 |

## 단위 변환

| 값 | HWPUNIT | 의미 |
|----|---------|------|
| 1pt | 100 | 기본 단위 |
| 10pt | 1000 | 기본 글자크기 |
| 1mm | 283.5 | 밀리미터 |
| 1cm | 2835 | 센티미터 |
| A4 폭 | 59528 | 210mm |
| A4 높이 | 84186 | 297mm |
| 좌우여백 | 8504 | 30mm |
| 본문폭 | 42520 | 150mm (A4-좌우여백) |

## Critical Rules

1. **HWPX만 지원**: `.hwp`(바이너리) 파일은 지원하지 않는다. 사용자가 `.hwp` 파일을 제공하면 **한글 오피스에서 `.hwpx`로 다시 저장**하도록 안내할 것. (파일 → 다른 이름으로 저장 → 파일 형식: HWPX)
2. **secPr 필수**: section0.xml 첫 문단의 첫 run에 반드시 secPr + colPr 포함
3. **mimetype 순서**: HWPX 패키징 시 mimetype은 첫 번째 ZIP 엔트리, ZIP_STORED
4. **네임스페이스 보존**: XML 편집 시 `hp:`, `hs:`, `hh:`, `hc:` 접두사 유지
5. **itemCnt 정합성**: header.xml의 charProperties/paraProperties/borderFills itemCnt가 실제 자식 수와 일치
6. **ID 참조 정합성**: section0.xml의 charPrIDRef/paraPrIDRef가 header.xml 정의와 일치
7. **venv 사용**: 프로젝트의 `.venv/bin/python3` (lxml 패키지 필요)
8. **검증**: 생성 후 반드시 `validate.py`로 무결성 확인
9. **레퍼런스**: 상세 XML 구조는 `$SKILL_DIR/references/hwpx-format.md` 참조
10. **build_hwpx.py 우선**: 새 문서 생성은 build_hwpx.py 사용 (python-hwpx API 직접 호출 지양)
11. **빈 줄**: `<hp:t/>` 사용 (self-closing tag)
12. **레퍼런스 우선 강제**: 사용자가 HWPX를 첨부하면 반드시 `analyze_template.py` + 추출 XML 기반으로 복원/재작성할 것
13. **examples 폴더 미사용**: 작업 중 `.claude/skills/hwpx/examples/*` 파일은 읽기/참조/복사에 사용하지 말 것
14. **쪽수 동일 필수**: 레퍼런스 기반 작업에서는 최종 결과의 쪽수를 레퍼런스와 동일하게 유지할 것
15. **무단 페이지 증가 금지**: 사용자 명시 요청/승인 없이 쪽수 증가를 유발하는 구조 변경 금지
16. **구조 변경 제한**: 사용자 요청이 없는 한 문단/표의 추가·삭제·분할·병합 금지 (치환 중심 편집)
17. **page_guard 필수 통과**: `validate.py`와 별개로 `page_guard.py`를 반드시 통과해야 완료 처리
