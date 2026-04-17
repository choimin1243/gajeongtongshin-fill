# HWPX 가정통신문 스킬 — 세션 진행 현황 (2026-04-17, 5차 갱신)

## ⭐⭐ 2026-04-17 5차 갱신 — `apply_school.py` 1-커맨드 통합 + Hybrid 정렬 + AI 자동 수정 루프

### 변경 요약

1. **`scripts/apply_school.py` (신규)** — 사용자가 알아야 할 유일한 명령
   ```bash
   python scripts/apply_school.py --body body.txt --output 결과.hwpx --open
   ```
   내부 4단계: register → merge → auto_fix_alignment → 한글 열기

2. **`scripts/merge_school_template.py` 패치 보강 (Option B Hybrid)**
   - `patch_header_paraPr()` 정규식 → **lxml 기반**으로 재작성
   - 기본 동작: 원본 paraPr 의 `intent/left/right/lineSpacing/border` 보존, **정렬(`horizontal="JUSTIFY"`)만 강제**
   - `--strict-align` 플래그로 기존 공격적 패치(수치 0 + lineSpacing=125) 선택 가능
   - charPr spacing / cellMargin 은 원본 보존 (사용자 결정: 학교 원본 디자인 존중)

3. **`scripts/align_by_capture.py` — 우측 검증 추가**
   - `detect_right_misaligned_rows()` : 각 행의 마지막 검정 픽셀 X → 우측 modal_x 비교
   - `detect_both()` : 좌·우 동시 리포트 dict 반환

4. **`scripts/auto_fix_alignment.py` (신규)** — 자동 수정 루프
   - 캡쳐 → 좌·우 검증 → 어긋남 시 `paraPrIDRef` mode 재통일 + `linesegarray` 제거 → 재캡쳐
   - 최대 3회, 수렴 실패 시 JSON 리포트 저장

5. **`scripts/register_from_references.py` — BinData 전체 이미지 보관**
   - `extract_all_images()` : HWPX 내부 BinData/* 전체를 scaffold 폴더에 복사
   - 프로파일에 `BinData_이미지: [...]` 목록 기록 (레거시 swap 경로에서 본문 사진 교체 활용)

6. **문서**: `SKILL.md` 최상단 ⭐⭐ 섹션 + 라우팅 테이블 `apply_school.py` 최우선 등록

### 해결한 이슈

| 이슈 | 원인 | 해결 |
|-----|------|------|
| 헤더 사진/형식 미반영 | 레거시 swap 경로의 첫 이미지만 교체 | `apply_school.py` → `merge_school_template.py` 경로로 통일 (학교 hwpx 자체가 base) |
| 본문 양쪽 정렬 미작동 | 기존 정규식 paraPr 패치가 `horizontal` 누락 케이스 못 잡음 | lxml 파싱 + `<hh:align>` 없으면 생성 삽입 |
| 새 학교 즉시 반영 안됨 | 사용자가 등록·머지 스크립트를 순서대로 알아야 함 | 1-커맨드 `apply_school.py` 로 통합 |
| 원본 본문 들여쓰기 날아감 | strict 패치가 수치까지 0으로 덮어씀 | **Hybrid 기본** — 원본 수치 보존, JUSTIFY 만 강제 |

---

# HWPX 가정통신문 스킬 — 세션 진행 현황 (2026-04-17, 4차 갱신)

## 목적
학교별 가정통신문 양식을 그대로 보존하면서, 본문만 모범 정렬 정책으로 자동 적용하는 시스템.

---

## ⭐ 모범 워크플로우 (2026-04-16 확정) — `merge_school_template.py`

### 사용법
```bash
# 방법 1: references/schools/ 폴더에 학교 hwpx 떨어뜨리고 실행
python scripts/merge_school_template.py --body body.txt --output 결과.hwpx

# 방법 2: 학교 hwpx 경로 직접 지정
python scripts/merge_school_template.py \
  --school-hwpx 학교.hwpx --body body.txt --output 결과.hwpx
```

### 자동 처리 알고리즘
1. 학교 hwpx 풀기 (work dir)
2. 본문 셀 자동 식별 (nested table 없는 + 직접 paragraph 수 max 셀)
3. 본문 paraPr/charPr mode ID 추출 (가장 흔한 ID)
4. header.xml 의 그 paraPr 강제 패치: `intent=0, left=0, right=0, align=JUSTIFY, lineSpacing=125`
5. 본문 셀 직접 paragraph 의 paraPrIDRef/charPrIDRef 통일
6. 본문 부족 시 마지막 paragraph 복제 추가
7. `<hp:linesegarray>` 전부 제거 (뷰어 재계산)
8. 학교 hwpx 자체로 패킹 (헤더/로고/회신란/학교장 모두 그대로)

### 결과
- 헤더 디자인 100% 보존 (로고/학교명/슬로건/전화/부제 등)
- 회신란/학교장/절취선 보존
- 본문 좌측 시작 X 완벽 일치 (어긋난 행 0)
- 양쪽 정렬(JUSTIFY) 우측 끝 도달 (긴 단락 wrap)

### body.txt 작성 가이드
- **긴 단락** (여러 문장 합쳐 wrap 유발 → JUSTIFY 양쪽 정렬)
- **소제목** (■) 다음 빈 줄 → 본문
- **짧은 헤딩** (가/나/다) 는 짧은 줄 OK
- 분량 주의: 본문 + 회신/학교장이 1쪽 안에 들어가도록 조절
- 샘플: `templates/body_sample_wrap.txt`

---

## 검증된 학교 (2026-04-16)

| 학교 | 원본 hwpx | 테스트 결과 |
|------|---------|---------|
| 인천이음초등학교 | 녹색어머니회_모집_가정통신문.hwpx | ✓ 양쪽 정렬 + 줄맞춤 100% |
| 인천이음초등학교 | 이음초_동아리_밴드부_안내.hwpx | ✓ 좌측 정렬 OK (scaffold 방식) |
| 소일초등학교 | 소일초_학부모설명회_안내.hwpx | ✓ 헤더 100% 보존 + 양쪽 정렬 + 회신란/학교장 보존 |

---

## 핵심 스크립트 (정리됨)

| 스크립트 | 역할 |
|---------|------|
| `scripts/merge_school_template.py` ⭐ | **모범**: 학교 hwpx base + 본문 셀 자동 식별 + paraPr 통일 + 패치 |
| `scripts/capture_clean.py` | Windows 한글 열기 + 1쪽/2쪽 캡쳐 |
| `scripts/align_by_capture.py` | 캡쳐 PNG → modal X 기반 어긋남 검출 |
| `scripts/auto_body.py` | (레거시) scaffold 본문 4중 패치 |
| `scripts/make_letter.py` | (레거시) scaffold + body.txt → 가정통신문 |
| `scripts/register_from_references.py` | references/schools/ 자동 등록 (프로파일+scaffold) |
| `scripts/build_hwpx.py` | 번들 템플릿 + header/section override → hwpx 패킹 |

---

## 번들 가정통신문 템플릿 (옵션 B — 번들 base 방식)

사용자가 보낸 `hwpx-skills-bundle-20260415.zip` 안의 `templates/가정통신문/`:
- paraPr 24 × 42 슬롯 본문 + 제목(paraPr 19) + 날짜(paraPr 25) + 학교장(paraPr 26)
- 이음초 헤더 디자인 고정 (텍스트/로고만 swap)
- `fill_bundle_template.py` + `swap_school_bundle.py` + `build_hwpx.py` 사용
- 정렬 완벽하지만 헤더 디자인이 이음초 고정 → 옵션 A(merge_school_template.py)로 대체

---

## 이전 방식 대비 개선

| 항목 | 이전 (scaffold 방식) | 현재 (merge 방식) |
|------|-------------------|-----------------|
| 헤더 보존 | 텍스트만 swap (디자인 이음초) | 100% 학교 원본 |
| 정렬 | paraPr 혼재 → 어긋남 발생 | paraPr 단일 통일 → 어긋남 0 |
| 양쪽 정렬 | 짧은 줄 → JUSTIFY 미작동 | 긴 단락 → JUSTIFY 양쪽 끝 |
| 회신/학교장 | scaffold 구조 의존 → 깨짐 가능 | 학교 원본 그대로 보존 |
| 사용법 | register + make_letter 2단계 | merge 1단계 |

---

## 다음 세션 재시작 시 복구

1. **이 md 파일 읽기** — 모범 워크플로우 복구
2. `SKILL.md` 읽기 (⭐ 모범 워크플로우 섹션 + 라우팅 테이블)
3. `references/schools/` 에 학교 양식 떨어뜨림
4. `python scripts/merge_school_template.py --body body.txt --output 결과.hwpx` 실행
