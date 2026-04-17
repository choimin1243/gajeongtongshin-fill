#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_fix_alignment.py — 결과 HWPX의 본문 정렬 자동 수정 루프.

절차:
  1) capture_clean.py 서브프로세스 실행 → 1쪽 PNG
  2) align_by_capture.detect_both() 로 좌·우 어긋남 검출
  3) 어긋남 0이면 종료
  4) 어긋남 있으면 HWPX 열어서 본문 셀의 모든 hp:p 에
       · paraPrIDRef 를 mode 값으로 재통일
       · <hp:linesegarray> 전부 제거
     저장 후 1)로 복귀 — 최대 --max-iter 회
  5) 수렴 실패 시 JSON 리포트 출력

merge_school_template.py 가 정확하게 돌면 보통 1회로 수렴.
사용자 body.txt 의 단락 길이 편차가 심해 일부 행이 짧을 때 수렴 실패 가능.
"""
from __future__ import annotations
import sys, os, argparse, json, subprocess, time, shutil, tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from lxml import etree

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from align_by_capture import detect_misaligned_rows, detect_right_misaligned_rows
# merge_school_template 의 셀 식별 함수 재사용
from merge_school_template import find_body_cell, cell_direct_paragraphs, HP, HP_NS

NS = {"hp": HP_NS}


def kill_hwp_processes() -> None:
    """한글(Hwp.exe) 프로세스 모두 종료 — 파일 잠금 해제용."""
    for name in ("Hwp.exe", "HncApp.exe", "Hwp64.exe"):
        try:
            subprocess.run(["taskkill", "/F", "/IM", name],
                           capture_output=True, timeout=5)
        except Exception:
            pass
    time.sleep(0.8)


def run_capture(hwpx: Path, out_base: Path, wait: int = 13) -> Path | None:
    """capture_clean.py 를 서브프로세스로 호출해 1쪽 PNG 생성."""
    env = os.environ.copy()
    env["HWPX_SRC"] = str(hwpx)
    env["HWPX_OUT_BASE"] = str(out_base)
    capture_py = SCRIPT_DIR / "capture_clean.py"
    proc = subprocess.run(
        [sys.executable, str(capture_py)],
        env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(f"[캡쳐 오류] {proc.stderr[:500]}")
        return None
    png = Path(f"{out_base}_1.png")
    return png if png.exists() else None


def unify_body_paragraphs(hwpx: Path) -> int:
    """본문 셀 내부 모든 hp:p 의 paraPrIDRef 를 mode 로 재통일 + linesegarray 제거.
    반환: 수정된 hp:p 수.
    """
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "work"
        work.mkdir()
        with ZipFile(hwpx) as z:
            z.extractall(work)

        section_path = work / "Contents" / "section0.xml"
        root = etree.fromstring(section_path.read_bytes())

        body_cell = find_body_cell(root)
        if body_cell is None:
            print("[패치] 본문 셀 못 찾음 — 스킵")
            return 0

        direct = cell_direct_paragraphs(body_cell)
        para_refs = [p.get("paraPrIDRef") for p in direct if p.get("paraPrIDRef")]
        if not para_refs:
            print("[패치] 본문 mode paraPr 없음 — 스킵")
            return 0
        mode = Counter(para_refs).most_common(1)[0][0]
        print(f"[패치] 본문 paraPr mode={mode}")

        # 본문 셀 내부 모든 hp:p 재통일 (nested 제외)
        changed = 0
        for p in direct:
            if p.get("paraPrIDRef") != mode:
                p.set("paraPrIDRef", mode)
                changed += 1

        # linesegarray 모두 제거
        removed = 0
        for lsa in list(root.iter(HP + "linesegarray")):
            lsa.getparent().remove(lsa)
            removed += 1
        print(f"[패치] 문단 {changed}개 paraPr 재통일, linesegarray {removed}개 제거")

        # 저장
        section_path.write_bytes(etree.tostring(
            root, xml_declaration=True, encoding="UTF-8", standalone=True,
        ))

        # 재패킹
        new_hwpx = hwpx.with_suffix(hwpx.suffix + ".tmp")
        mimetype = work / "mimetype"
        files = sorted(p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file())
        with ZipFile(new_hwpx, "w", ZIP_DEFLATED) as zf:
            if mimetype.is_file():
                zf.write(mimetype, "mimetype", compress_type=ZIP_STORED)
            for rel in files:
                if rel == "mimetype":
                    continue
                zf.write(work / rel, rel, compress_type=ZIP_DEFLATED)
        shutil.move(str(new_hwpx), str(hwpx))
        return changed + removed


def fix_loop(hwpx: Path, max_iter: int, capture_base: Path,
             report_path: Path | None, left_tol: int = 5, right_tol: int = 8) -> dict:
    """검출 → 패치 → 재캡쳐 루프. 반환: 마지막 리포트 dict."""
    history = []
    for i in range(1, max_iter + 1):
        print(f"\n=== [ITER {i}/{max_iter}] 캡쳐 → 검증 ===")
        png = run_capture(hwpx, capture_base)
        if png is None or not png.exists():
            print("[오류] 캡쳐 실패 — 루프 중단")
            return {"ok": False, "reason": "capture_failed", "history": history}

        lm, l_issues = detect_misaligned_rows(png)
        rm, r_issues = detect_right_misaligned_rows(png, tolerance=right_tol)
        print(f"[좌] modal={lm}, 어긋남={len(l_issues)}  /  [우] modal={rm}, 어긋남={len(r_issues)}")
        entry = {
            "iter": i,
            "left":  {"modal_x": lm, "issues": l_issues},
            "right": {"modal_x": rm, "issues": r_issues},
        }
        history.append(entry)

        if len(l_issues) == 0 and len(r_issues) == 0:
            print(f"[완료] 정렬 수렴 (iter {i})")
            result = {"ok": True, "iterations": i, "history": history}
            if report_path:
                report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
            return result

        # 패치 (마지막 반복에서는 불필요)
        if i == max_iter:
            break
        print(f"[패치] 한글 종료 → 본문 paraPr 재통일 + linesegarray 제거")
        kill_hwp_processes()  # 파일 잠금 해제
        unify_body_paragraphs(hwpx)
        time.sleep(0.5)

    # 수렴 실패
    print(f"\n[미수렴] {max_iter}회 시도 후에도 어긋남 잔존. body.txt 단락 길이 조정 필요.")
    result = {"ok": False, "iterations": max_iter, "history": history,
              "hint": "body.txt 의 짧은 줄들을 긴 단락으로 합치거나 삭제하면 JUSTIFY 정렬이 개선됩니다."}
    if report_path:
        report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                encoding="utf-8")
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="결과 HWPX의 본문 정렬 자동 수정 루프")
    ap.add_argument("--hwpx", type=Path, required=True, help="대상 HWPX (in-place 수정)")
    ap.add_argument("--max-iter", type=int, default=3)
    ap.add_argument("--capture-base", type=Path, default=None,
                    help="캡쳐 저장 prefix (생략 시 TEMP 자동)")
    ap.add_argument("--report", type=Path, default=None, help="JSON 리포트 저장 경로")
    args = ap.parse_args()

    if not args.hwpx.exists():
        raise SystemExit(f"[오류] 파일 없음: {args.hwpx}")

    cap_base = args.capture_base or (Path(tempfile.gettempdir()) / f"hwpx_align_{os.getpid()}")
    result = fix_loop(args.hwpx, args.max_iter, cap_base, args.report)
    sys.exit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
