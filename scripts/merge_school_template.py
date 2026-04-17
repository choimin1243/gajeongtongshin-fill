#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""학교 hwpx 헤더 디자인 100% 보존 + 본문만 모범 정렬 정책 적용.

알고리즘 (옵션 A5 — 단순 paragraph 정리 방식):
  1. 학교 hwpx 풀기 (work dir)
  2. section0.xml 분석 → 가장 큰 본문 셀 식별 (paragraph 수 max)
  3. 본문 셀 안 paragraph 들의 paraPrIDRef mode = 본문 paraPr ID
  4. 본문 셀 안 run 들의 charPrIDRef mode = 본문 charPr ID
  5. header.xml 의 그 본문 paraPr 를 강제 수정:
       hc:intent → 0, hc:left/right → 0, align horizontal → JUSTIFY, lineSpacing → 125
  6. 본문 셀 안 모든 hp:p 의 paraPrIDRef = 본문 paraPr 로 통일
  7. 본문 셀 안 모든 hp:run 의 charPrIDRef = 본문 charPr 로 통일
  8. 본문 hp:p 들의 hp:t 텍스트를 body.txt 줄로 1:1 매핑 (긴 단락 형식 권장)
  9. <hp:linesegarray> 전부 제거 (뷰어 재계산)
 10. work dir → hwpx 패킹

사용:
  python merge_school_template.py \
    --school-hwpx 소일초_원본.hwpx \
    --body body_soil.txt \
    --output 결과.hwpx
"""
from __future__ import annotations
import sys, io, os, re, argparse, shutil, tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from lxml import etree

HP_NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HH_NS = "http://www.hancom.co.kr/hwpml/2011/head"
HC_NS = "http://www.hancom.co.kr/hwpml/2011/core"
HP = "{" + HP_NS + "}"
HH = "{" + HH_NS + "}"
HC = "{" + HC_NS + "}"
NS = {"hp": HP_NS, "hh": HH_NS, "hc": HC_NS}


def cell_direct_paragraphs(tc) -> list:
    """tc → hp:subList → 직접 자식 hp:p 만."""
    sublist = tc.find(HP + "subList")
    if sublist is None:
        return []
    return [p for p in sublist if etree.QName(p).localname == "p"]


def find_body_cell(root) -> "etree._Element | None":
    """본문 셀 = nested table 0개 + 직접 자식 hp:p 수 max."""
    best = None
    best_count = 0
    for tc in root.iter(HP + "tc"):
        nested = tc.findall(f".//{HP}tbl")
        if nested:
            continue  # 회신란/유의사항(중첩 표 포함) 제외
        direct = cell_direct_paragraphs(tc)
        if len(direct) > best_count:
            best_count = len(direct)
            best = tc
    print(f"[본문 셀] nested table 없는 셀 중 직접 hp:p {best_count}개 선택")
    return best


def get_modes(cell) -> tuple[str | None, str | None]:
    """본문 셀 직접 paragraph paraPrIDRef mode, run charPrIDRef mode."""
    direct = cell_direct_paragraphs(cell)
    para_refs = [p.get("paraPrIDRef") for p in direct if p.get("paraPrIDRef")]
    char_refs = []
    for p in direct:
        for r in p.iter(HP + "run"):
            if r.get("charPrIDRef"):
                char_refs.append(r.get("charPrIDRef"))
    para_mode = Counter(para_refs).most_common(1)[0][0] if para_refs else None
    char_mode = Counter(char_refs).most_common(1)[0][0] if char_refs else None
    print(f"[mode] paraPr={para_mode}, charPr={char_mode}")
    return para_mode, char_mode


def patch_header_paraPr(header_xml: str, para_id: str, strict: bool = False) -> str:
    """header.xml 의 paraPr id={para_id} 를 lxml 로 파싱해서 정렬만 강제.

    기본(Hybrid): horizontal='JUSTIFY' 만 강제, 나머지(intent/left/right/lineSpacing) 원본 유지.
    strict=True: 기존 방식 — intent/left/right=0, lineSpacing=125 까지 강제.
    """
    # lxml 은 namespace prefix 재작성 시 순서/선언 위치를 뒤바꿀 수 있으므로
    # paraPr 블록만 잘라서 파싱·수정한 뒤 원 위치에 끼워넣는다.
    pat = re.compile(
        rf'<hh:paraPr\s+id="{re.escape(para_id)}"[^>]*>.*?</hh:paraPr>', re.DOTALL
    )
    m = pat.search(header_xml)
    if not m:
        print(f"[경고] paraPr id={para_id} 못 찾음")
        return header_xml

    # 최소 네임스페이스 래핑으로 lxml 파싱 가능하게 만듦
    ns_decl = (
        f' xmlns:hh="{HH_NS}" xmlns:hc="{HC_NS}" xmlns:hp="{HP_NS}"'
    )
    block_src = m.group(0).replace("<hh:paraPr ", f"<hh:paraPr{ns_decl} ", 1)
    try:
        elem = etree.fromstring(block_src.encode("utf-8"))
    except etree.XMLSyntaxError as e:
        print(f"[경고] paraPr lxml 파싱 실패 — 원본 유지: {e}")
        return header_xml

    # 정렬만 JUSTIFY 강제 (Hybrid 기본)
    align = elem.find(HH + "align")
    if align is not None:
        align.set("horizontal", "JUSTIFY")
    else:
        # <hh:align> 요소가 없으면 첫 자식으로 삽입
        new_align = etree.SubElement(elem, HH + "align")
        new_align.set("horizontal", "JUSTIFY")
        new_align.set("vertical", "BASELINE")
        elem.insert(0, new_align)

    if strict:
        for tag, forced in (
            (HC + "intent", "0"),
            (HC + "left", "0"),
            (HC + "right", "0"),
        ):
            for node in elem.iter(tag):
                node.set("value", forced)
        for ls in elem.iter(HH + "lineSpacing"):
            ls.set("value", "125")

    # 직렬화 후 우리가 삽입한 ns_decl 제거 (원본 포맷과 동일하게 복원)
    new_block = etree.tostring(elem, encoding="unicode")
    new_block = new_block.replace(ns_decl, "", 1)
    return header_xml[: m.start()] + new_block + header_xml[m.end() :]


def unify_cell_refs(section_xml: bytes, cell_path_marker: str, para_id: str, char_id: str) -> bytes:
    """본문 셀 안 모든 hp:p paraPrIDRef + hp:run charPrIDRef 를 통일.
    section_xml 이 lxml tree 가 아닌 bytes 라 실제 처리는 lxml 로 하고 다시 직렬화."""
    raise NotImplementedError("lxml tree 직접 수정 사용")


def fill_body_paragraphs(cell, body_lines: list[str]) -> int:
    """본문 셀의 직접 paragraph 들에 body_lines 1:1 채움.
    부족하면 마지막 paragraph 복제해서 추가 (각 줄 = 1 paragraph 보장).
    넘치면 뒤쪽 paragraph 비움."""
    sublist = cell.find(HP + "subList")
    direct = cell_direct_paragraphs(cell)
    n_p = len(direct)
    n_l = len(body_lines)
    print(f"[fill] direct paragraph {n_p}개, 본문 줄 {n_l}개")

    # 부족하면 마지막 paragraph 복제해서 추가
    if n_l > n_p:
        from copy import deepcopy
        last = direct[-1]
        for _ in range(n_l - n_p):
            new = deepcopy(last)
            sublist.append(new)
            direct.append(new)
        n_p = len(direct)
        print(f"[fill] paragraph {n_l - (n_p - (n_l - n_p))}개 추가 → 총 {n_p}")

    for i, p in enumerate(direct):
        text = body_lines[i] if i < n_l else ""

        # 첫 hp:t (어디든 위치 무관) 에 text 채움, 나머지 hp:t 비움
        first = True
        all_t = list(p.iter(HP + "t"))
        if not all_t:
            # hp:t 가 없으면 첫 hp:run 에 추가
            runs = list(p.iter(HP + "run"))
            if runs:
                t = etree.SubElement(runs[0], HP + "t")
                t.text = text
            continue
        for t in all_t:
            if first:
                t.text = text
                first = False
            else:
                t.text = ""
    return n_p


def remove_linesegarray(root) -> int:
    n = 0
    for lsa in list(root.iter(HP + "linesegarray")):
        lsa.getparent().remove(lsa)
        n += 1
    print(f"[정리] linesegarray {n}개 제거")
    return n


def pack_hwpx(work_dir: Path, output: Path) -> None:
    mimetype = work_dir / "mimetype"
    if not mimetype.is_file():
        raise SystemExit(f"missing mimetype in {work_dir}")
    files = sorted(p.relative_to(work_dir).as_posix() for p in work_dir.rglob("*") if p.is_file())
    with ZipFile(output, "w", ZIP_DEFLATED) as zf:
        zf.write(mimetype, "mimetype", compress_type=ZIP_STORED)
        for rel in files:
            if rel == "mimetype":
                continue
            zf.write(work_dir / rel, rel, compress_type=ZIP_DEFLATED)


SKILL_ROOT = Path(__file__).resolve().parent.parent
REFS_DIR = SKILL_ROOT / "references" / "schools"


def auto_pick_school_hwpx() -> Path | None:
    """references/schools/ 안의 가장 최근 hwpx 자동 선택."""
    if not REFS_DIR.is_dir():
        return None
    cands = sorted(REFS_DIR.glob("*.hwpx"), key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0] if cands else None


def main() -> None:
    ap = argparse.ArgumentParser(
        description="학교 hwpx + body.txt → 헤더 보존 + 본문 모범 정렬",
        epilog="--school-hwpx 생략 시 references/schools/ 의 최근 .hwpx 자동 사용",
    )
    ap.add_argument("--school-hwpx", type=Path, default=None,
                    help="학교 가정통신문 hwpx 경로 (생략 시 references/schools/ 자동)")
    ap.add_argument("--body", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--strict-align", action="store_true",
                    help="paraPr intent/left/right=0 + lineSpacing=125 까지 강제 (기본: 정렬만 JUSTIFY)")
    args = ap.parse_args()

    if args.school_hwpx is None:
        picked = auto_pick_school_hwpx()
        if picked is None:
            raise SystemExit(f"[오류] --school-hwpx 생략됐고 {REFS_DIR} 안에 .hwpx 없음")
        print(f"[자동] references/schools/ 에서 선택: {picked.name}")
        args.school_hwpx = picked

    body_lines = [ln.rstrip() for ln in args.body.read_text(encoding="utf-8").splitlines()]
    while body_lines and not body_lines[-1].strip():
        body_lines.pop()

    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "work"
        work.mkdir()

        # 학교 hwpx 풀기
        with ZipFile(args.school_hwpx) as z:
            z.extractall(work)

        section_path = work / "Contents" / "section0.xml"
        header_path = work / "Contents" / "header.xml"
        section_xml = section_path.read_bytes()
        header_xml = header_path.read_text(encoding="utf-8")

        # lxml 파싱
        root = etree.fromstring(section_xml)

        # 본문 셀 식별
        body_cell = find_body_cell(root)
        if body_cell is None:
            raise SystemExit("본문 셀 못 찾음")

        # mode IDs
        para_mode, char_mode = get_modes(body_cell)
        if not para_mode:
            raise SystemExit("paraPr mode 없음")

        # header 패치 (기본: Hybrid — 정렬만 JUSTIFY 강제 / --strict-align: 여백까지 0)
        mode_label = "strict" if args.strict_align else "hybrid(JUSTIFY only)"
        print(f"[paraPr 패치] mode={mode_label}")
        header_xml = patch_header_paraPr(header_xml, para_mode, strict=args.strict_align)
        header_path.write_text(header_xml, encoding="utf-8")

        # 본문 셀 직접 paragraph paraPr / charPr 통일 (nested 제외)
        for p in cell_direct_paragraphs(body_cell):
            p.set("paraPrIDRef", para_mode)
            if char_mode:
                for r in p.iter(HP + "run"):
                    r.set("charPrIDRef", char_mode)

        # 본문 채움
        fill_body_paragraphs(body_cell, body_lines)

        # linesegarray 제거
        remove_linesegarray(root)

        # 저장
        new_section = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        section_path.write_bytes(new_section)

        # 패킹
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.output.exists():
            args.output.unlink()
        pack_hwpx(work, args.output)
        print(f"[완료] {args.output}")


if __name__ == "__main__":
    main()
