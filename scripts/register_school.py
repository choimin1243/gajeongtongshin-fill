#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""register_school.py — 특정 학교의 가정통신문 HWPX를 영구 템플릿으로 등록.

사용법:
    python scripts/register_school.py \
        --input "부천FC...가정통신문.hwpx" \
        --name 소일초등학교

결과:
    profiles/<name>.json          — 헤더 정보 자동 감지 + scaffold_hwpx 경로
    templates/schools/<name>/scaffold.hwpx  — 원본 HWPX 복사본 (영구 템플릿)

이후 사용:
    swap_school_header.py --to profiles/<name>.json   (스캐폴드 모드로 자동 전환)
"""
from __future__ import annotations
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import argparse
import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

# swap_school_header의 auto_detect_source 재사용
sys.path.insert(0, str(Path(__file__).resolve().parent))
from swap_school_header import auto_detect_source


SKILL_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description="학교 가정통신문 템플릿 등록")
    ap.add_argument("--input", required=True, help="등록할 HWPX (원본 가정통신문)")
    ap.add_argument("--name", required=True, help="학교명 (파일명 key, 예: 소일초등학교)")
    ap.add_argument("--overwrite", action="store_true", help="기존 프로파일/스캐폴드 덮어쓰기")
    args = ap.parse_args()

    input_path = Path(args.input).resolve()
    if not input_path.exists():
        print(f"[오류] 입력 파일 없음: {input_path}"); sys.exit(1)

    profile_path = SKILL_ROOT / "profiles" / f"{args.name}.json"
    scaffold_dir = SKILL_ROOT / "templates" / "schools" / args.name
    scaffold_path = scaffold_dir / "scaffold.hwpx"

    if profile_path.exists() and not args.overwrite:
        print(f"[경고] 이미 등록된 프로파일: {profile_path}")
        print("       --overwrite 옵션으로 덮어쓰기 가능"); sys.exit(2)

    # 1. 원본 HWPX의 section0.xml 읽어 자동 감지
    with ZipFile(input_path, "r") as z:
        xml = z.read("Contents/section0.xml").decode("utf-8")
    detected = auto_detect_source(xml)

    # 2. scaffold 디렉토리 생성 및 HWPX 복사
    scaffold_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(input_path, scaffold_path)
    print(f"[스캐폴드] 복사: {scaffold_path}")

    # 3. 프로파일 JSON 구성
    scaffold_rel = scaffold_path.relative_to(SKILL_ROOT).as_posix()
    profile = {
        "_설명": f"{args.name} 가정통신문 템플릿. {input_path.name} 에서 자동 감지.",
        "_등록일": _today(),
        "_원본파일": input_path.name,
        "학교명": detected.get("학교명", ""),
        "학교명_축약": detected.get("학교명_축약", ""),
        "슬로건": detected.get("슬로건", ""),
        "URL": detected.get("URL", ""),
        "전화번호": detected.get("전화번호", ""),
        "배너": detected.get("배너", ""),
        "배너2": detected.get("배너2", ""),
        "배너2_축약": detected.get("배너2_축약", ""),
        "학교장": detected.get("학교장", ""),
        "scaffold_hwpx": scaffold_rel,
    }

    # 4. 저장
    profile_path.parent.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[프로파일] 저장: {profile_path}")

    # 5. 요약 출력
    print()
    print("=== 자동 감지된 헤더 정보 ===")
    for k, v in detected.items():
        print(f"  {k}: {v!r}")
    print()
    missing = [k for k in ("학교명", "슬로건", "전화번호") if not detected.get(k)]
    if missing:
        print(f"[주의] 미감지 필드: {missing}")
        print(f"       수동 보정: {profile_path} 직접 편집")
    print()
    print("=== 다음 단계 ===")
    print(f"  python scripts/swap_school_header.py \\")
    print(f"      --input 외부학교.hwpx \\")
    print(f"      --to profiles/{args.name}.json \\")
    print(f"      --output 결과.hwpx")


def _today() -> str:
    from datetime import date
    return date.today().isoformat()


if __name__ == "__main__":
    main()
