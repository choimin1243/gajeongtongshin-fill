#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_school.py — 가정통신문 자동 생성 1-커맨드 통합 엔트리포인트.

사용자가 알아야 할 명령은 이것 하나:

  python scripts/apply_school.py --body body.txt --output 결과.hwpx

내부 동작:
  1) references/schools/ 의 최신 HWPX 자동 감지 (또는 --school / --school-hwpx 지정)
  2) register_from_references.py 실행 (프로파일 + scaffold + BinData 전체 갱신)
     → 같은 학교 재등록이든 새 학교든 --overwrite 기본 ON
  3) merge_school_template.py 실행 (헤더 100% 보존 + 본문 주입 + Hybrid JUSTIFY)
  4) auto_fix_alignment.py 실행 (좌·우 정렬 검증·수정 루프, --no-align 로 끄기)
  5) --open 옵션 시 한글로 결과 HWPX 자동 열기

기존 머지/자동 수정 파이프라인을 조합한 얇은 래퍼. 개별 스크립트는 단독 실행 가능.
"""
from __future__ import annotations
import sys, io, os, argparse, subprocess
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
REFS_DIR = SKILL_ROOT / "references" / "schools"


def pick_school_hwpx(arg_school: str | None, arg_hwpx: Path | None) -> Path:
    """대상 학교 HWPX 결정 우선순위: --school-hwpx > --school > references 최신."""
    if arg_hwpx is not None:
        if not arg_hwpx.exists():
            raise SystemExit(f"[오류] --school-hwpx 없음: {arg_hwpx}")
        return arg_hwpx

    if arg_school:
        # 이름과 가장 잘 맞는 references/schools/ hwpx 찾기 (부분 매칭)
        cands = [p for p in REFS_DIR.glob("*.hwpx") if arg_school in p.stem]
        if not cands:
            raise SystemExit(
                f"[오류] --school={arg_school} 과 매칭되는 HWPX를 {REFS_DIR} 에서 못 찾음"
            )
        cands.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return cands[0]

    # 기본: references/schools/ 의 최신 HWPX
    all_hwpx = sorted(REFS_DIR.glob("*.hwpx"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not all_hwpx:
        raise SystemExit(
            f"[오류] {REFS_DIR} 에 HWPX 가 없음.\n"
            f"       학교 가정통신문 HWPX 1개를 이 폴더에 떨어뜨린 후 다시 실행하세요."
        )
    return all_hwpx[0]


def run(cmd: list[str], label: str) -> int:
    print(f"\n━━━ {label} ━━━")
    print("$ " + " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd))
    rc = subprocess.call(cmd)
    if rc != 0:
        print(f"[경고] {label} 종료 코드 {rc}")
    return rc


def main() -> None:
    ap = argparse.ArgumentParser(
        description="가정통신문 자동 생성 1-커맨드 (references/schools/ 감지 → merge → 정렬)",
    )
    ap.add_argument("--body", type=Path, help="본문 텍스트 파일 (UTF-8) — merge 모드용")
    ap.add_argument("--output", type=Path, required=True, help="결과 HWPX 경로")
    ap.add_argument("--school", help="학교명 부분 일치로 HWPX 선택 (예: '소일초')")
    ap.add_argument("--school-hwpx", type=Path, help="학교 HWPX 직접 지정 (이 옵션이 최우선)")
    ap.add_argument("--mode", choices=["merge", "smart"], default="merge",
                    help="merge=본문 셀 주입 방식(단일 본문 구조), "
                         "smart=서식 100%% 복제 + 텍스트 치환(복잡 구조). 기본 merge.")
    ap.add_argument("--replace", type=Path,
                    help="--mode smart 전용. AI/사용자가 작성한 치환 맵 JSON")
    ap.add_argument("--strict-align", action="store_true",
                    help="merge 시 intent/left/right=0 강제 (기본: Hybrid — JUSTIFY만)")
    ap.add_argument("--no-register", action="store_true",
                    help="register_from_references.py 스킵")
    ap.add_argument("--no-align", action="store_true",
                    help="auto_fix_alignment.py 스킵")
    ap.add_argument("--max-iter", type=int, default=3, help="정렬 루프 최대 횟수")
    ap.add_argument("--verify", action="store_true",
                    help="--mode smart 전용. verify_smart_replace.py 3-에이전트 검증 실행")
    ap.add_argument("--open", action="store_true",
                    help="완료 후 결과 HWPX 자동 열기 (Windows)")
    args = ap.parse_args()

    if args.mode == "merge" and not args.body:
        raise SystemExit("[오류] --mode merge 는 --body 필수")
    if args.mode == "smart" and not args.replace:
        raise SystemExit("[오류] --mode smart 는 --replace <json> 필수. "
                         "먼저 fill_body_smart.py --dump 으로 hp:t 추출 후 replace.json 작성하세요.")

    school_hwpx = pick_school_hwpx(args.school, args.school_hwpx)
    print(f"[대상 학교 HWPX] {school_hwpx}")

    # 1) 등록 갱신
    if not args.no_register:
        # 등록은 references 폴더 전체를 처리하므로 이름 필터는 불필요
        # register_from_references.py 는 --overwrite 기본 ON
        run([sys.executable, str(SCRIPT_DIR / "register_from_references.py"),
             "--keep-others"], "1/4: register_from_references")
    else:
        print("[1/4] register 스킵")

    # 2) 모드별 분기
    if args.mode == "merge":
        # merge 모드 — 헤더 100% 보존 + 본문 주입 + Hybrid paraPr 패치
        merge_cmd = [sys.executable, str(SCRIPT_DIR / "merge_school_template.py"),
                     "--school-hwpx", str(school_hwpx),
                     "--body", str(args.body),
                     "--output", str(args.output)]
        if args.strict_align:
            merge_cmd.append("--strict-align")
        if run(merge_cmd, "2/4: merge_school_template") != 0:
            raise SystemExit("[중단] merge 실패 — 로그 확인 필요")

        # 3) 정렬 자동 수정 (merge 모드 전용)
        if not args.no_align:
            align_cmd = [sys.executable, str(SCRIPT_DIR / "auto_fix_alignment.py"),
                         "--hwpx", str(args.output),
                         "--max-iter", str(args.max_iter)]
            rc = run(align_cmd, "3/4: auto_fix_alignment")
            if rc != 0:
                print("[경고] 정렬 수렴 실패 — body.txt 의 짧은 줄을 긴 단락으로 합치면 개선됩니다.")
        else:
            print("[3/4] auto_fix_alignment 스킵")
    else:
        # smart 모드 — 서식 100% 복제 + 텍스트 치환
        smart_cmd = [sys.executable, str(SCRIPT_DIR / "fill_body_smart.py"),
                     "--scaffold", str(school_hwpx),
                     "--replace", str(args.replace),
                     "--output", str(args.output)]
        if run(smart_cmd, "2/4: fill_body_smart (Smart Text Replace)") != 0:
            raise SystemExit("[중단] smart 치환 실패")

        # 3) 3-에이전트 검증 (smart 모드 & --verify)
        if args.verify:
            verify_cmd = [sys.executable, str(SCRIPT_DIR / "verify_smart_replace.py"),
                          "--original", str(school_hwpx),
                          "--result", str(args.output),
                          "--replace-map", str(args.replace),
                          "--report", str(args.output.with_suffix(".verify.json"))]
            rc = run(verify_cmd, "3/4: verify_smart_replace (3-에이전트)")
            if rc != 0:
                print("[경고] 검증 FAIL — 상세는 .verify.json 참조")
        else:
            print("[3/4] 검증 스킵 (--verify 미지정)")

    # 4) 열기
    if args.open:
        print(f"\n━━━ 4/4: 한글로 열기 ━━━")
        if sys.platform.startswith("win"):
            os.startfile(str(args.output))
        else:
            print("[경고] --open 은 Windows 전용")

    print(f"\n[완료] {args.output}")


if __name__ == "__main__":
    main()
