#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.stderr.reconfigure(encoding="utf-8", errors="replace")
"""Agent Teams HWPX 검증 도구 (verify_agents.py)

3개 전문 에이전트를 순차 실행해 HWPX 파일의 무결성을 자동 검증:

  에이전트 1 - 구조 검증   : validate.py  (ZIP 구조, 필수 파일, XML 문법)
  에이전트 2 - 서식 드리프트 : page_guard.py (문단/표 구조, 텍스트 길이 편차)
  에이전트 3 - 내용 확인   : text_extract.py (치환된 데이터 값 존재 여부)

사용법:
    # 기본 (구조 + 내용 확인)
    python verify_agents.py --output result.hwpx --data data.json

    # 레퍼런스 포함 (서식 드리프트 검증까지)
    python verify_agents.py --output result.hwpx --reference original.hwpx --data data.json

    # 리포트 저장 경로 지정
    python verify_agents.py --output result.hwpx --data data.json --report report.json
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

# 서브프로세스가 항상 UTF-8로 출력하도록 환경변수 설정
_UTF8_ENV = os.environ.copy()
_UTF8_ENV["PYTHONIOENCODING"] = "utf-8"


# ─────────────────────────────────────────────
# 공통 유틸
# ─────────────────────────────────────────────

def _banner(agent_num: str, desc: str) -> None:
    print(f"\n{'='*54}")
    print(f"  [에이전트 {agent_num}] {desc}")
    print(f"{'='*54}")


def _run_subprocess(cmd: list) -> tuple[int, str, str]:
    result = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=_UTF8_ENV
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


# ─────────────────────────────────────────────
# 에이전트 함수
# ─────────────────────────────────────────────

def agent1_structure(output_path: Path) -> dict:
    """에이전트 1: ZIP/XML 구조 검증 (validate.py)."""
    _banner("1", "구조 검증 (validate.py)")

    rc, stdout, stderr = _run_subprocess(
        [sys.executable, str(SCRIPT_DIR / "validate.py"), str(output_path)]
    )

    if stdout:
        print(stdout)
    if stderr:
        for line in stderr.splitlines():
            print(f"  {line}")

    passed = rc == 0
    print(f"\n→ {'PASS ✓' if passed else 'FAIL ✗'}")
    return {
        "agent": "1",
        "name": "구조 검증",
        "passed": passed,
        "stdout": stdout,
        "stderr": stderr,
    }


def agent2_page_guard(output_path: Path, reference_path: Path | None) -> dict:
    """에이전트 2: 서식 드리프트 검증 (page_guard.py)."""
    _banner("2", "서식 드리프트 검증 (page_guard.py)")

    if reference_path is None or not reference_path.exists():
        print("  레퍼런스 없음 → 건너뜀 (SKIP)")
        return {
            "agent": "2",
            "name": "서식 드리프트 검증",
            "passed": None,
            "skipped": True,
            "reason": "레퍼런스 HWPX 없음",
        }

    rc, stdout, stderr = _run_subprocess(
        [
            sys.executable,
            str(SCRIPT_DIR / "page_guard.py"),
            "--reference", str(reference_path),
            "--output", str(output_path),
        ]
    )

    if stdout:
        print(stdout)
    if stderr:
        for line in stderr.splitlines():
            print(f"  {line}")

    passed = rc == 0
    print(f"\n→ {'PASS ✓' if passed else 'FAIL ✗'}")
    return {
        "agent": "2",
        "name": "서식 드리프트 검증",
        "passed": passed,
        "stdout": stdout,
        "stderr": stderr,
    }


def _extract_text_from_hwpx(hwpx_path: Path) -> str:
    """HWPX의 section0.xml에서 <hp:t> 태그 텍스트를 직접 추출."""
    from zipfile import ZipFile
    from lxml import etree

    NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
    try:
        with ZipFile(hwpx_path, "r") as zf:
            if "Contents/section0.xml" not in zf.namelist():
                return ""
            data = zf.read("Contents/section0.xml")
        root = etree.fromstring(data)
        texts = root.findall(f".//{{{NS}}}t")
        return " ".join(t.text for t in texts if t.text)
    except Exception as e:
        return f"[추출 오류: {e}]"


def agent3_content(output_path: Path, data: dict) -> dict:
    """에이전트 3: 내용 확인 (section0.xml 직접 파싱 + 데이터 매칭)."""
    _banner("3", "내용 확인 (치환 데이터 검증)")

    extracted = _extract_text_from_hwpx(output_path)

    if not data:
        print("  데이터 없음 → 텍스트 추출만 수행")
        if extracted:
            preview = extracted[:300] + ("..." if len(extracted) > 300 else "")
            print(f"  추출 텍스트 미리보기:\n{preview}")
        passed = bool(extracted) and not extracted.startswith("[추출 오류")
        print(f"\n→ {'PASS ✓' if passed else 'FAIL ✗'}")
        return {
            "agent": "3",
            "name": "내용 확인",
            "passed": passed,
            "extract_preview": extracted[:200],
        }

    found = []
    missing = []
    for key, value in data.items():
        if key.startswith("_"):  # _ 접두사: 메타/주석 키, 검증 제외
            continue
        target = str(value)
        if target in extracted:
            found.append(f"{key}={value!r}")
        else:
            missing.append(f"{key}={value!r}")

    if found:
        print(f"  [OK] 발견: {found}")
    if missing:
        print(f"  [NG] 미발견: {missing}")

    passed = len(missing) == 0
    print(f"\n→ {'PASS ✓' if passed else 'FAIL ✗'}")
    return {
        "agent": "3",
        "name": "내용 확인",
        "passed": passed,
        "found": found,
        "missing": missing,
    }


# ─────────────────────────────────────────────
# 진입점
# ─────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Agent Teams HWPX 검증 도구",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--output", type=Path, required=True, help="검증할 HWPX 파일")
    parser.add_argument(
        "--reference", type=Path, default=None,
        help="레퍼런스 HWPX (에이전트 2 page_guard용, 선택)",
    )
    parser.add_argument(
        "--data", type=Path, default=None,
        help="입력 데이터 JSON (에이전트 3 내용 확인용, 선택)",
    )
    parser.add_argument(
        "--report", type=Path, default=Path("verify_report.json"),
        help="결과 리포트 저장 경로 (기본: verify_report.json)",
    )
    args = parser.parse_args()

    print(f"\n{'#'*54}")
    print(f"  Agent Teams 검증 시작")
    print(f"  대상: {args.output}")
    print(f"{'#'*54}")

    if not args.output.exists():
        print(f"오류: 파일 없음: {args.output}", file=sys.stderr)
        sys.exit(1)

    # 데이터 로드
    data: dict = {}
    if args.data and args.data.exists():
        with open(args.data, encoding="utf-8") as f:
            data = json.load(f)
        print(f"[데이터] {len(data)}개 필드 로드")

    # 3개 에이전트 순차 실행
    results = [
        agent1_structure(args.output),
        agent2_page_guard(args.output, args.reference),
        agent3_content(args.output, data),
    ]

    # ── 최종 요약 ──────────────────────────────
    print(f"\n{'#'*54}")
    print("  [Agent Teams 최종 결과]")
    print(f"{'#'*54}")

    overall = True
    for r in results:
        if r.get("skipped"):
            label = "SKIP  (레퍼런스 없음)"
        elif r["passed"] is True:
            label = "PASS ✓"
        else:
            label = "FAIL ✗"
            overall = False
        print(f"  에이전트 {r['agent']} [{r['name']}]: {label}")

    final_label = "PASS ✓" if overall else "FAIL ✗"
    print(f"\n  최종 결과: {final_label}")

    # JSON 리포트 저장
    report = {
        "output": str(args.output),
        "reference": str(args.reference) if args.reference else None,
        "data_file": str(args.data) if args.data else None,
        "overall": overall,
        "agents": results,
    }
    # Path 객체 직렬화 처리
    def _default(obj):
        if isinstance(obj, Path):
            return str(obj)
        raise TypeError(f"직렬화 불가: {obj!r}")

    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=_default)
    print(f"\n  리포트: {args.report}")
    print(f"{'#'*54}\n")

    sys.exit(0 if overall else 1)


if __name__ == "__main__":
    main()
