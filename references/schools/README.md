# 학교 가정통신문 양식 보관 폴더

이 폴더에 본인 학교의 가정통신문 HWPX 파일을 그대로 떨어뜨리고
`scripts/register_from_references.py` 를 실행하면 학교가 자동으로 등록됩니다.

> **사진 파일 불필요** — 이 폴더에는 `.hwpx` 하나만 있으면 됩니다.
> 학교 로고는 HWPX 내부의 BinData 이미지에서 자동 추출되며,
> 이미 등록된 학교도 매 실행마다 최신 HWPX 로 서식이 덮어써집니다.
> (이전 기록 유지를 원하면 `--no-overwrite` 옵션 사용)

## 사용법

1. 본인 학교의 가정통신문 한 개를 `.hwpx` 형식으로 저장 (한글에서 "다른 이름으로 저장" → HWPX)
2. 이 폴더(`references/schools/`)에 파일 복사
3. 한 번만 실행:
   ```bash
   python scripts/register_from_references.py
   ```
4. 자동으로 다음이 만들어집니다:
   - `profiles/<학교명>.json` — 학교 헤더 정보 (자동 감지)
   - `templates/schools/<학교명>/scaffold.hwpx` — 영구 양식 보관
   - `templates/schools/<학교명>/logo.<ext>` — 로고 이미지 (BinData에서 추출)

## 학교명 결정 규칙

1. HWPX 본문에서 자동 감지된 학교명 사용 (예: "○○초등학교", "○○중학교")
2. 자동 감지가 실패하면 HWPX 파일명을 학교명으로 사용

## 다음 단계

등록이 끝나면 `scripts/make_letter.py --school <학교명>` 으로 가정통신문 생성 가능.

## 파일 추가 규칙

- **한 학교당 1개**면 충분 (헤더/로고/표 구조만 추출하니 어떤 안내문이든 OK)
- 여러 학교를 한 번에 등록하려면 학교당 1개씩 모두 떨어뜨리고 한 번만 실행
- 같은 학교 파일 여러 개 = 마지막 파일이 scaffold로 덮임 (`--overwrite` 옵션 시)
- 추천: 본인 학교에서 회신란/표 구조가 풍부한 안내문 1개를 고르면 다양한 본문 작성에 유리

## 본문 작성 팁

scaffold가 표 중심이면 한 셀 안에 본문 hp:t가 N개 있을 수 있다. `make_letter.py --inspect`로 N과 순서를 확인하고, 새 본문도 같은 N줄로 작성하면 셀 안 텍스트가 깔끔하게 정렬된다.
