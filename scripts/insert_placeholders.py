#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""insert_placeholders.py — 이력서 HWPX 의 빈 셀에 {키} 플레이스홀더 자동 삽입.

대상 양식: 표 기반 이력서 (성명/생년월일/연락처 등 라벨 + 빈 값 셀 구조).

알고리즘:
  1. section0.xml 의 모든 표를 스캔
  2. 각 행(tr)에서 "라벨 셀 → 빈 셀" 패턴 탐지
  3. 지정된 매핑(label → key)에 따라 빈 셀 첫 paragraph 의 <hp:t> 에 `{key}` 삽입
  4. 새 HWPX 저장

사용:
  python insert_placeholders.py --input 원본.hwpx --output 플레이스홀더_삽입.hwpx
  python insert_placeholders.py --input 원본.hwpx --mapping mapping.json --output ...

기본 매핑 (--mapping 생략 시):
  성 명/성명 → (한글 라벨 옆) {이름}, (영문 라벨 옆) {영문이름}
  생년월일 → {생년월일}
  E-mail/이메일 → {이메일}
  현주소/주소 → {주소}
  전화 → {집전화}, 휴대전화 → {전화번호}
  자기소개서 → {자기소개서}
"""
from __future__ import annotations
import sys, os, argparse, json, re, tempfile, shutil
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from lxml import etree

HP_NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HP = "{" + HP_NS + "}"
NS = {"hp": HP_NS}


DEFAULT_MAPPING = [
    # (셀 텍스트 매칭 정규식, 빈 셀 위치 오프셋, 삽입 key)
    # offset: 1 = 바로 다음 셀, 2 = 그 다음 셀, ...
    # 같은 행(tr) 내에서만
    (r"^성\s*명$", {1: "한글_인라인", 2: "이름", 3: "영문_인라인", 4: "영문이름"}),
    (r"^생년월일$", {1: "생년월일"}),
    (r"^연\s*락\s*처$", {1: "전화_인라인", 2: "집전화", 3: "휴대전화_인라인", 4: "전화번호"}),
    (r"^E-?\s*mail$", {1: "이메일"}),
    (r"^이메일$", {1: "이메일"}),
    (r"^현주소$", {1: "주소"}),
    (r"^주소$", {1: "주소"}),
    (r"^자\s*기\s*소\s*개\s*서$", {1: "자기소개서"}),
]

# 인라인 라벨(한글/영문/전화/휴대전화)은 삽입 대상이 아니므로 _인라인 접미사로 구분
INLINE_MARKER = "_인라인"


def cell_text(tc) -> str:
    """셀 안의 모든 hp:t 텍스트 합치기."""
    parts = []
    for t in tc.iter(HP + "t"):
        if t.text:
            parts.append(t.text)
    return "".join(parts)


def cell_is_empty(tc) -> bool:
    """셀이 비어있는지 — 모든 hp:t 텍스트 합이 공백/무내용."""
    return not cell_text(tc).strip()


def first_t_in_cell(tc):
    """셀 안 첫 hp:t 요소 반환 (없으면 새로 만들어 삽입할 위치의 run 반환)."""
    ts = list(tc.iter(HP + "t"))
    if ts:
        return ts[0]
    # hp:t 없으면 첫 hp:run 에 추가
    for run in tc.iter(HP + "run"):
        new_t = etree.SubElement(run, HP + "t")
        return new_t
    return None


def insert_placeholder(tc, key: str) -> bool:
    """셀의 첫 hp:t 에 {key} 삽입. 이미 내용 있으면 False."""
    if not cell_is_empty(tc):
        return False
    t = first_t_in_cell(tc)
    if t is None:
        return False
    t.text = "{" + key + "}"
    return True


def process_table(tbl, mapping_rules: list[tuple[str, dict]]) -> int:
    """표 안에서 라벨 → 빈 셀 매칭 및 플레이스홀더 삽입.
    반환: 삽입된 플레이스홀더 개수.
    """
    count = 0
    for tr in tbl.findall("hp:tr", NS):
        cells = tr.findall("hp:tc", NS)
        for idx, tc in enumerate(cells):
            txt = cell_text(tc).strip()
            for pattern, offsets in mapping_rules:
                if re.fullmatch(pattern, txt):
                    for off, key in offsets.items():
                        if key.endswith(INLINE_MARKER):
                            continue  # 인라인 라벨 셀은 삽입 대상 아님
                        target_idx = idx + off
                        if target_idx < len(cells):
                            if insert_placeholder(cells[target_idx], key):
                                count += 1
                                print(f"  [삽입] {txt!r} 행, col+{off} → {{{key}}}")
    return count


def process_hwpx(input_path: Path, output_path: Path, mapping_rules: list) -> int:
    """HWPX 를 풀고 section0.xml 수정해 플레이스홀더 삽입 후 재패킹."""
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        with ZipFile(input_path) as z:
            z.extractall(work)

        section_path = work / "Contents" / "section0.xml"
        root = etree.parse(str(section_path)).getroot()

        total = 0
        for tbl in root.iter(HP + "tbl"):
            total += process_table(tbl, mapping_rules)

        # 저장
        section_path.write_bytes(
            etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        )

        # 재패킹
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.exists():
            output_path.unlink()
        mimetype = work / "mimetype"
        files = sorted(p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file())
        with ZipFile(output_path, "w", ZIP_DEFLATED) as zf:
            if mimetype.is_file():
                zf.write(mimetype, "mimetype", compress_type=ZIP_STORED)
            for rel in files:
                if rel == "mimetype":
                    continue
                zf.write(work / rel, rel, compress_type=ZIP_DEFLATED)
        return total


def main() -> None:
    ap = argparse.ArgumentParser(description="이력서 HWPX 빈 셀에 {키} 플레이스홀더 자동 삽입")
    ap.add_argument("--input", type=Path, required=True, help="원본 HWPX")
    ap.add_argument("--output", type=Path, required=True, help="결과 HWPX (플레이스홀더 삽입본)")
    ap.add_argument("--mapping", type=Path, default=None,
                    help="매핑 JSON (생략 시 기본 매핑 — 성명/생년월일/연락처/E-mail/주소)")
    args = ap.parse_args()

    if not args.input.exists():
        raise SystemExit(f"[오류] 입력 없음: {args.input}")

    if args.mapping:
        data = json.loads(args.mapping.read_text(encoding="utf-8"))
        rules = [(r["pattern"], r["offsets"]) for r in data]
    else:
        rules = DEFAULT_MAPPING

    print(f"[입력] {args.input}")
    print(f"[규칙] {len(rules)}개 매핑")
    total = process_hwpx(args.input, args.output, rules)
    print(f"\n[완료] 플레이스홀더 {total}개 삽입 → {args.output}")


if __name__ == "__main__":
    main()
