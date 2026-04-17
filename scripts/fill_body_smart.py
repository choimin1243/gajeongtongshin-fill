#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fill_body_smart.py — Smart Text Replace (서식 100% 보존 + AI 판단 본문 치환)

merge_school_template.py 의 본문 셀 식별 방식이 복잡 구조(동아고 등)에서 실패하는 문제 해결.
scaffold HWPX 의 ZIP 구조·BinData·이미지·표·borderFill 을 100% 그대로 복사하고,
section0.xml 안의 <hp:t> 텍스트 중 "본문/제목/날짜" 로 지정된 것만 치환.

워크플로우:
  Step 1) python fill_body_smart.py --scaffold 학교.hwpx --dump texts.json
          → 모든 hp:t 목록을 JSON 덤프
  Step 2) AI(Claude) 또는 사용자가 texts.json 을 보고 replace.json 작성
          형식: {"원문 텍스트": "새 텍스트", ...}
  Step 3) python fill_body_smart.py --scaffold 학교.hwpx --replace replace.json --output 결과.hwpx
          → fill_form.py --literal 경로 호출해서 텍스트 치환
          → validate.py 로 구조 검증

주의: 치환은 section0.xml 의 단순 문자열 치환 (`str.replace`) 이므로
  - 동일 텍스트가 여러 위치에 있으면 모두 교체됨
  - 빈 문자열("") 이나 공백만 있는 텍스트를 키로 두면 안 됨
"""
from __future__ import annotations
import sys, os, argparse, json, subprocess, tempfile, shutil
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent


def dump_texts(scaffold: Path, out_json: Path) -> int:
    """scaffold HWPX 의 section0.xml 에서 모든 <hp:t> 를 JSON 덤프.
    analyze_template.py --dump-texts 경로를 서브프로세스로 재사용."""
    cmd = [sys.executable, str(SCRIPT_DIR / "analyze_template.py"),
           str(scaffold), "--dump-texts", str(out_json)]
    rc = subprocess.call(cmd)
    if rc != 0:
        raise SystemExit(f"[오류] analyze_template.py 실패 (rc={rc})")
    with open(out_json, encoding="utf-8") as f:
        items = json.load(f)
    return len(items)


def validate_replace_map(replace: dict[str, str]) -> list[str]:
    """치환 맵 사전 검증. 반환: 경고 메시지 리스트."""
    warnings: list[str] = []
    for src, dst in replace.items():
        if not src or not src.strip():
            warnings.append(f"[경고] 빈 문자열 키 발견 (치환 대상 과도할 위험): {src!r}")
        if src == dst:
            warnings.append(f"[경고] 동일한 src/dst: {src!r}")
        if len(src) <= 2 and len(dst) > 5:
            warnings.append(f"[경고] 짧은 키({len(src)}자) → 긴 값({len(dst)}자) 치환 — 의도치 않은 매칭 위험: {src!r}")
    return warnings


def apply_replace(scaffold: Path, replace: dict[str, str], output: Path) -> int:
    """fill_form.py --literal 경로를 재사용하여 section0.xml 치환."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8",
                                      delete=False) as f:
        json.dump(replace, f, ensure_ascii=False, indent=2)
        replace_json = f.name
    try:
        cmd = [sys.executable, str(SCRIPT_DIR / "fill_form.py"),
               "--reference", str(scaffold),
               "--data", replace_json,
               "--output", str(output),
               "--literal"]
        rc = subprocess.call(cmd)
        return rc
    finally:
        try:
            os.unlink(replace_json)
        except Exception:
            pass


def validate_output(output: Path) -> bool:
    """validate.py 로 결과 HWPX 구조 검증."""
    cmd = [sys.executable, str(SCRIPT_DIR / "validate.py"), str(output)]
    return subprocess.call(cmd) == 0


def diff_structure(original: Path, result: Path) -> dict:
    """원본 대 결과 ZIP 엔트리 차이 계산.
    정상이면 Contents/section0.xml 만 달라야 함.
    """
    with ZipFile(original) as zo, ZipFile(result) as zr:
        oset = {n: zo.getinfo(n).file_size for n in zo.namelist()}
        rset = {n: zr.getinfo(n).file_size for n in zr.namelist()}
    only_in_o = sorted(set(oset) - set(rset))
    only_in_r = sorted(set(rset) - set(oset))
    changed = sorted(n for n in set(oset) & set(rset) if oset[n] != rset[n])
    return {
        "only_in_original": only_in_o,
        "only_in_result": only_in_r,
        "size_changed": changed,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Smart Text Replace — 서식 보존 + 본문 치환")
    ap.add_argument("--scaffold", type=Path, required=True, help="학교 원본 HWPX (base)")
    sub = ap.add_mutually_exclusive_group(required=True)
    sub.add_argument("--dump", type=Path, help="hp:t 목록 JSON 으로 덤프 후 종료")
    sub.add_argument("--replace", type=Path, help="치환 맵 JSON (원문→새 텍스트)")
    ap.add_argument("--output", type=Path, help="--replace 와 함께 사용 — 결과 HWPX 경로")
    ap.add_argument("--no-validate", action="store_true")
    args = ap.parse_args()

    if not args.scaffold.exists():
        raise SystemExit(f"[오류] scaffold 없음: {args.scaffold}")

    if args.dump:
        n = dump_texts(args.scaffold, args.dump)
        print(f"[덤프] {n}개 hp:t → {args.dump}")
        print(f"       다음: AI/사용자가 replace.json 작성 후")
        print(f"       python {sys.argv[0]} --scaffold {args.scaffold.name} --replace replace.json --output out.hwpx")
        return

    # --replace 경로
    if args.output is None:
        raise SystemExit("[오류] --replace 사용 시 --output 필수")

    with open(args.replace, encoding="utf-8") as f:
        replace = json.load(f)
    if not isinstance(replace, dict):
        raise SystemExit("[오류] replace.json 은 객체({}) 이어야 함")
    # _ 접두사 키는 주석 취급 (fill_form.py 규약과 동일)
    replace = {k: v for k, v in replace.items() if not k.startswith("_")}
    print(f"[치환 맵] {len(replace)}개 항목")

    warnings = validate_replace_map(replace)
    for w in warnings:
        print(w)

    rc = apply_replace(args.scaffold, replace, args.output)
    if rc != 0:
        raise SystemExit(f"[오류] fill_form.py 실패 (rc={rc})")

    if not args.no_validate:
        if not validate_output(args.output):
            raise SystemExit("[오류] validate.py FAIL")

    diff = diff_structure(args.scaffold, args.output)
    print("\n[구조 diff]")
    if diff["only_in_original"] or diff["only_in_result"]:
        print(f"  [경고] 엔트리 추가/삭제됨 — only_in_original={diff['only_in_original']}, only_in_result={diff['only_in_result']}")
    print(f"  size_changed: {diff['size_changed']}  (정상: ['Contents/section0.xml'] 만)")

    print(f"\n[완료] {args.output}")


if __name__ == "__main__":
    main()
