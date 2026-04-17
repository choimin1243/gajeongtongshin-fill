#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.stderr.reconfigure(encoding="utf-8", errors="replace")
"""서식 캡쳐 → 데이터 입력 도구 (fill_form.py)

Mac '서식 캡쳐' 방식을 한글(HWP)에 적용:
  - 기존 HWPX에서 서식(header.xml + section0.xml + 이미지 등)을 그대로 보존
  - section0.xml 안의 {플레이스홀더}를 JSON 데이터로 치환
  - 원본 구조 그대로 재조립

사용법:
    # 레퍼런스 HWPX 기반 (권장)
    # ① 한글에서 문서를 열고 원하는 위치에 {학생명}, {날짜} 등 입력 후 저장
    # ② 아래 명령 실행
    python fill_form.py --reference my_form.hwpx --data data.json --output result.hwpx

    # 내장 템플릿 기반 (가정통신문 양식 포함)
    python fill_form.py --template 가정통신문 --data data.json --output result.hwpx

    # 특정 텍스트 직접 치환 (플레이스홀더 없이)
    python fill_form.py --reference ref.hwpx --data data.json --output result.hwpx --literal

데이터 JSON 예시 (placeholder 방식):
    {
      "문서제목": "2026학년도 현장체험학습 안내",
      "날짜": "2026. 4. 16.",
      "학교장": "인천이음초등학교장"
    }

데이터 JSON 예시 (literal 방식 - 원문 텍스트 → 교체 텍스트):
    {
      "불법찬조금 및 촌지 수수 근절 안내": "2026학년도 현장체험학습 안내",
      "2025. 11. 28.": "2026. 4. 16.",
      "인천이음초등학교장": "인천이음초등학교장"
    }
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from lxml import etree

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
TEMPLATES_DIR = SKILL_DIR / "templates"

AVAILABLE_TEMPLATES = ["gonmun", "report", "minutes", "가정통신문"]


# ─────────────────────────────────────────────
# 핵심 로직
# ─────────────────────────────────────────────

def replace_placeholders(xml_bytes: bytes, data: dict, literal: bool = False) -> tuple[bytes, list, list]:
    """XML 바이트에서 플레이스홀더를 데이터로 치환.

    Args:
        xml_bytes: section0.xml 원본 바이트
        data: 치환 딕셔너리
        literal: True면 {키} 형태 없이 키 자체를 텍스트로 검색

    Returns:
        (치환된 바이트, 성공 키 목록, 실패 키 목록)
    """
    content = xml_bytes.decode("utf-8")
    replaced = []
    not_found = []

    for key, value in data.items():
        if literal:
            search = key
        else:
            search = "{" + key + "}"

        if search in content:
            content = content.replace(search, str(value))
            replaced.append(key)
        else:
            not_found.append(key)

    return content.encode("utf-8"), replaced, not_found


def fill_from_reference(hwpx_path: Path, data: dict, output_path: Path, literal: bool) -> None:
    """레퍼런스 HWPX에서 서식 캡쳐 → 데이터 치환 → 재조립."""

    print(f"[캡쳐] 레퍼런스 서식 추출: {hwpx_path}")

    try:
        src_zip = ZipFile(hwpx_path, "r")
    except BadZipFile:
        print(f"오류: 유효하지 않은 HWPX 파일: {hwpx_path}", file=sys.stderr)
        sys.exit(1)

    with src_zip:
        names = src_zip.namelist()

        # section0.xml 치환
        if "Contents/section0.xml" not in names:
            print("오류: Contents/section0.xml 없음", file=sys.stderr)
            sys.exit(1)

        section_bytes = src_zip.read("Contents/section0.xml")
        filled_bytes, replaced, not_found = replace_placeholders(section_bytes, data, literal)

        mode = "직접치환" if literal else "플레이스홀더"
        print(f"[치환({mode})] 성공: {replaced}")
        if not_found:
            print(f"[치환({mode})] 미발견 (원본 유지): {not_found}")

        # 새 HWPX 작성 (구조·이미지 모두 보존)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output_path, "w", ZIP_DEFLATED) as dst_zip:
            # mimetype 반드시 첫 번째, ZIP_STORED
            if "mimetype" in names:
                dst_zip.writestr(
                    "mimetype",
                    src_zip.read("mimetype"),
                    compress_type=ZIP_STORED,
                )

            for name in names:
                if name == "mimetype":
                    continue
                if name == "Contents/section0.xml":
                    dst_zip.writestr(name, filled_bytes, compress_type=ZIP_DEFLATED)
                else:
                    dst_zip.writestr(
                        name,
                        src_zip.read(name),
                        compress_type=ZIP_DEFLATED,
                    )

    print(f"[완료] {output_path}")


def fill_from_template(template_name: str, data: dict, output_path: Path, literal: bool) -> None:
    """내장 템플릿에서 서식 사용 → 데이터 치환 → build_hwpx.py 호출."""

    import subprocess

    template_dir = TEMPLATES_DIR / template_name
    section_file = template_dir / "section0.xml"
    header_file = template_dir / "header.xml"

    # 내장 템플릿 section0.xml이 없으면 base 사용
    if not section_file.exists():
        base_dir = TEMPLATES_DIR / "base" / "Contents"
        section_file = base_dir / "section0.xml"
        header_file = base_dir / "header.xml"

    section_bytes = section_file.read_bytes()
    header_bytes = header_file.read_bytes() if header_file.exists() else None

    filled_bytes, replaced, not_found = replace_placeholders(section_bytes, data, literal)

    mode = "직접치환" if literal else "플레이스홀더"
    print(f"[치환({mode})] 성공: {replaced}")
    if not_found:
        print(f"[치환({mode})] 미발견 (원본 유지): {not_found}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        tmp_section = tmp_dir / "section0.xml"
        tmp_section.write_bytes(filled_bytes)

        cmd = [sys.executable, str(SCRIPT_DIR / "build_hwpx.py")]
        cmd += ["--template", template_name]
        cmd += ["--section", str(tmp_section)]
        if header_bytes is not None:
            tmp_header = tmp_dir / "header.xml"
            tmp_header.write_bytes(header_bytes)
            cmd += ["--header", str(tmp_header)]
        cmd += ["--output", str(output_path)]

        result = subprocess.run(cmd)
        if result.returncode != 0:
            print("빌드 오류: build_hwpx.py 실패", file=sys.stderr)
            sys.exit(1)

    print(f"[완료] {output_path}")


# ─────────────────────────────────────────────
# 진입점
# ─────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="서식 캡쳐 → 데이터 입력 도구",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--reference", type=Path,
        metavar="HWPX",
        help="레퍼런스 HWPX (한글에서 {필드명} 입력 후 저장한 파일)",
    )
    source.add_argument(
        "--template",
        choices=AVAILABLE_TEMPLATES,
        help="내장 템플릿 사용",
    )
    parser.add_argument(
        "--data", type=Path, required=True,
        metavar="JSON",
        help="데이터 JSON 파일",
    )
    parser.add_argument(
        "--output", type=Path, required=True,
        metavar="HWPX",
        help="출력 HWPX 경로",
    )
    parser.add_argument(
        "--literal", action="store_true",
        help="플레이스홀더({키}) 대신 키 텍스트 자체를 직접 검색·치환",
    )
    args = parser.parse_args()

    # 데이터 로드
    if not args.data.exists():
        print(f"오류: 데이터 파일 없음: {args.data}", file=sys.stderr)
        sys.exit(1)

    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)

    print(f"[데이터] {len(data)}개 필드: {list(data.keys())}")

    if args.reference:
        if not args.reference.exists():
            print(f"오류: 레퍼런스 파일 없음: {args.reference}", file=sys.stderr)
            sys.exit(1)
        fill_from_reference(args.reference, data, args.output, args.literal)
    else:
        fill_from_template(args.template, data, args.output, args.literal)


if __name__ == "__main__":
    main()
