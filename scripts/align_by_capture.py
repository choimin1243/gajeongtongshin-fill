#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""align_by_capture.py — 캡쳐 픽셀 분석으로 본문 시작 열 정렬 자동 보정.

알고리즘:
  1. HWPX 생성 → 한글로 열기 → 캡쳐
  2. 캡쳐를 grayscale + threshold → 본문 영역 행별 첫 검정 픽셀 X 추출
  3. X 분포 분석 → 가장 빈번한 X(modal_x) = "정상 들여쓰기" 기준
  4. modal_x 보다 더 들여쓴 줄 = "어긋난 줄"로 표시
  5. 어긋난 줄에 대응하는 본문 hp:t 식별, \n 삽입으로 강제 줄바꿈
  6. 재생성 → 다시 캡쳐 → 어긋남 0이 될 때까지 반복 (최대 N회)

CLI:
    python scripts/align_by_capture.py \
        --hwpx 결과.hwpx --body body.txt --max-iter 3
"""
from __future__ import annotations
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import argparse, os, time, subprocess
from pathlib import Path
from collections import Counter

from PIL import Image
import numpy as np

SKILL_ROOT = Path(__file__).resolve().parent.parent


def detect_misaligned_rows(png_path: Path, body_x_min: int = 870, body_x_max: int = 1500,
                            body_y_min: int = 300, body_y_max: int = 800,
                            threshold: int = 180) -> tuple[int, list[int]]:
    """캡쳐 PNG에서 본문 영역의 행별 시작 X 좌표를 분석.
    반환: (modal_x, misaligned_y_list)
      - modal_x: 가장 빈번한 시작 X (정상 들여쓰기 기준)
      - misaligned_y_list: modal_x 보다 5px 이상 들여진 행의 Y 좌표 리스트
    """
    img = Image.open(png_path).convert("L")
    arr = np.array(img)
    h, w = arr.shape

    # 본문 영역 crop
    y_max = min(body_y_max, h)
    x_max = min(body_x_max, w)
    body = arr[body_y_min:y_max, body_x_min:x_max]

    # threshold (검정 픽셀 = 텍스트)
    mask = body < threshold

    # 각 행에서 첫 검정 픽셀 X 추출 (텍스트 있는 행만)
    row_starts = []
    last_y = -10
    for y in range(mask.shape[0]):
        row = mask[y]
        if not row.any():
            continue
        x = int(np.argmax(row))  # 첫 True
        # 너무 가까운 행은 같은 줄의 일부 — 5px 이상 떨어진 행만
        if y - last_y < 5:
            continue
        row_starts.append((y, x))
        last_y = y

    if not row_starts:
        return -1, []

    xs = [x for _, x in row_starts]
    counter = Counter(xs)
    # 가장 빈번한 X (가장 많은 행이 시작하는 위치)
    modal_x, modal_cnt = counter.most_common(1)[0]

    # modal_x 보다 5+ px 더 들여진 행 = 어긋남
    misaligned = [(y, x) for y, x in row_starts if x > modal_x + 5]
    return modal_x, [y for y, _ in misaligned]


def detect_right_misaligned_rows(png_path: Path, body_x_min: int = 870, body_x_max: int = 1500,
                                  body_y_min: int = 300, body_y_max: int = 800,
                                  threshold: int = 180, tolerance: int = 8) -> tuple[int, list[int]]:
    """본문 영역의 각 행 **마지막** 검정 픽셀 X 를 분석해 우측(JUSTIFY 끝) 어긋남 검출.

    JUSTIFY 양쪽 정렬이 제대로 걸리면 wrap 된 줄들의 우측 끝이 우측 modal_x 에 붙어야 한다.
    우측 modal_x 보다 `tolerance` px 이상 왼쪽에서 끝나는 행 = 어긋남.
    (마지막 줄은 보통 짧아서 예외가 많으므로 상위 N 행만 집계해도 되지만,
     여기서는 전체 수집 후 modal_x 대비 `tolerance` 비교로 판정.)

    반환: (right_modal_x, misaligned_y_list)
    """
    img = Image.open(png_path).convert("L")
    arr = np.array(img)
    h, w = arr.shape

    y_max = min(body_y_max, h)
    x_max = min(body_x_max, w)
    body = arr[body_y_min:y_max, body_x_min:x_max]

    mask = body < threshold

    row_ends = []
    last_y = -10
    for y in range(mask.shape[0]):
        row = mask[y]
        if not row.any():
            continue
        # 마지막 True 위치
        x_end = int(np.flatnonzero(row)[-1])
        if y - last_y < 5:
            continue
        row_ends.append((y, x_end))
        last_y = y

    if not row_ends:
        return -1, []

    xs = [x for _, x in row_ends]
    counter = Counter(xs)
    right_modal_x, _ = counter.most_common(1)[0]

    # 우측 modal_x 보다 `tolerance` 이상 왼쪽에서 끝나는 행 = 어긋남
    misaligned = [(y, x) for y, x in row_ends if x < right_modal_x - tolerance]
    return right_modal_x, [y for y, _ in misaligned]


def detect_both(png_path: Path, **kwargs) -> dict:
    """좌·우 어긋남을 한 번에 반환."""
    lm, l_issues = detect_misaligned_rows(png_path, **{k: v for k, v in kwargs.items() if k != "tolerance"})
    rm, r_issues = detect_right_misaligned_rows(png_path, **kwargs)
    return {
        "left":  {"modal_x": lm, "issues_y": l_issues},
        "right": {"modal_x": rm, "issues_y": r_issues},
    }


def report(png_path: str) -> None:
    p = Path(png_path)
    if not p.exists():
        print(f"[오류] 파일 없음: {p}"); return
    modal_x, misaligned = detect_misaligned_rows(p)
    print(f"[분석] {p.name}")
    print(f"  · modal X (정상 들여쓰기): {modal_x}px")
    print(f"  · 어긋난 행 수: {len(misaligned)}")
    if misaligned:
        for y in misaligned[:10]:
            print(f"    Y={y}px")


def main() -> None:
    ap = argparse.ArgumentParser(description="캡쳐 분석으로 들여쓰기 어긋남 검출")
    ap.add_argument("--png", required=True, help="분석할 캡쳐 PNG 경로")
    ap.add_argument("--x-min", type=int, default=870, help="본문 영역 좌측 X")
    ap.add_argument("--x-max", type=int, default=1500, help="본문 영역 우측 X")
    ap.add_argument("--y-min", type=int, default=300, help="본문 영역 상단 Y")
    ap.add_argument("--y-max", type=int, default=800, help="본문 영역 하단 Y")
    args = ap.parse_args()

    p = Path(args.png)
    if not p.exists():
        print(f"[오류] 파일 없음: {p}"); sys.exit(1)
    lm, l_issues = detect_misaligned_rows(
        p, args.x_min, args.x_max, args.y_min, args.y_max
    )
    rm, r_issues = detect_right_misaligned_rows(
        p, args.x_min, args.x_max, args.y_min, args.y_max
    )
    print(f"[분석] {p.name}")
    print(f"  본문 영역: X={args.x_min}~{args.x_max}, Y={args.y_min}~{args.y_max}")
    print(f"  [좌측] modal X = {lm}px, 어긋난 행 {len(l_issues)}개 (modal+5px 이상 들여짐)")
    if l_issues:
        print(f"    Y={l_issues[:10]}")
    print(f"  [우측] modal X = {rm}px, 어긋난 행 {len(r_issues)}개 (modal-8px 이상 짧게 끝남, JUSTIFY 우측 미도달)")
    if r_issues:
        print(f"    Y={r_issues[:10]}")


if __name__ == "__main__":
    main()
