#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""swap_school_header.py — 가정통신문 HWPX의 학교 헤더를 본인 학교로 자동 교체.

사용 예 (권장, 자동 감지):
    python scripts/swap_school_header.py \
        --input 남이만든_가정통신문.hwpx \
        --to profiles/본인학교.json \
        --output Desktop/결과.hwpx

사용 예 (수동 src 프로파일 지정):
    python scripts/swap_school_header.py \
        --input 외부.hwpx --from profiles/외부학교.json \
        --to profiles/본인학교.json --output 결과.hwpx

동작:
  1) 입력 HWPX 내 section0.xml 읽기
  2) --from 없으면 → 학교명/전화/URL/학교장/슬로건 자동 감지해 가상 src 생성
  3) src→dst 텍스트 치환 + BinData 첫 이미지 로고 교체
  4) 새 HWPX 저장
"""
from __future__ import annotations
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED


HEADER_KEYS = (
    "학교명", "학교명_축약", "슬로건", "URL", "전화번호",
    "배너", "배너2", "배너2_축약", "학교장",
)


def load_profile(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def extract_hp_texts(xml: str) -> list[str]:
    """<hp:t> 태그 내부 텍스트만 순서대로 추출."""
    return [m.group(1) for m in re.finditer(r'<hp:t[^>]*>([^<]*)</hp:t>', xml)]


def auto_detect_source(xml: str) -> dict:
    """HWPX section0.xml에서 학교 관련 텍스트를 정규식으로 자동 감지."""
    src = {}
    texts = extract_hp_texts(xml)
    joined = "\n".join(texts)

    # 학교장 (<학교명>장) — 먼저 감지해야 학교명과 분리
    m = re.search(r'([가-힣]{2,10}(?:초등|중|고등)학교)장', joined)
    if m:
        src["학교장"] = m.group(0)
        school_name = m.group(1)
        src["학교명"] = school_name
    else:
        m = re.search(r'([가-힣]{2,10}(?:초등|중|고등)학교)', joined)
        if m:
            src["학교명"] = m.group(1)

    # 전화번호 (032) 870-8400 또는 070-7099-8388 등)
    m = re.search(r'0\d{1,2}\)\s*\d{3,4}-\d{4}', joined)
    if m:
        src["전화번호"] = m.group(0)
    else:
        m = re.search(r'0\d{1,2}-\d{3,4}-\d{4}', joined)
        if m:
            src["전화번호"] = m.group(0)

    # URL
    m = re.search(r'https?://[a-z0-9.\-_/~]+\.(?:kr|com|net|org)(?:/[^\s"<]*)?', joined)
    if m:
        src["URL"] = m.group(0)

    # 슬로건 후보 — 앞쪽 20개 <hp:t>에서 8~30자 한글 문장 (학교명/주소/이메일 제외)
    school = src.get("학교명", "")
    for t in texts[:20]:
        t_strip = t.strip()
        if not (8 <= len(t_strip) <= 30):
            continue
        if t_strip == school or "@" in t_strip or "http" in t_strip:
            continue
        # 순수 한글+공백 비율 60% 이상
        korean = sum(1 for c in t_strip if '\uac00' <= c <= '\ud7a3')
        if korean / len(t_strip) >= 0.5 and "학교" not in t_strip[:2]:
            # 두 단어 이상 (공백 1개 이상 필요 — 단일 단어는 학교명일 가능성)
            if ' ' in t_strip:
                src["슬로건"] = t_strip
                break

    # 학교명_축약 — "○○교육" 형태 (소일교육, 이음교육 등)
    for t in texts[:20]:
        t_strip = t.strip()
        m = re.fullmatch(r'([가-힣]{2,4})교육', t_strip)
        if m and t_strip != school:
            src["학교명_축약"] = t_strip
            break

    # 배너 후보 — 영문 문구 또는 짧은 한글 (30자 이하, 특수기호 '·' 포함 가능)
    banner_candidates = []
    for t in texts:
        t_strip = t.strip()
        if not t_strip:
            continue
        # 영문 구호 (Heart Open Health Okay, High Ability 등)
        if re.fullmatch(r'[A-Za-z][A-Za-z\s]{5,40}', t_strip):
            banner_candidates.append(t_strip)
        # '·' 포함 한글 배너 (배움·이해·실천·공감)
        elif "·" in t_strip and 4 <= len(t_strip) <= 20:
            banner_candidates.append(t_strip)

    if banner_candidates:
        src["배너"] = banner_candidates[0]
        if len(banner_candidates) > 1:
            src["배너2"] = banner_candidates[1]

    # 하하호호 같은 4자 한글 축약 (배너 근처에만 존재할 때)
    for t in texts:
        t_strip = t.strip()
        if re.fullmatch(r'[가-힣]{4}', t_strip):
            # 학교명/일반 단어 제외 (단순 휴리스틱: 반복 패턴)
            if len(set(t_strip)) <= 2:  # 하하호호: 2종 / 가가가가: 1종
                src["배너2_축약"] = t_strip
                break

    return src


def build_swap_map(src: dict, dst: dict) -> list[tuple[str, str]]:
    """src→dst 치환쌍 생성.

    dst에 키 자체가 없으면 스킵 (정의되지 않음 = 손대지 말 것).
    dst가 빈 문자열이면 → 삭제 의도로 해석해 ""로 치환 (잔재 제거).
    """
    pairs = []
    for key in HEADER_KEYS:
        s = (src.get(key) or "").strip()
        if not s:
            continue
        if key not in dst:
            continue  # 키 자체가 없으면 손대지 않음
        d = (dst.get(key) or "").strip()
        if s == d:
            continue
        pairs.append((s, d))  # d="" 허용 → 삭제
    pairs.sort(key=lambda p: len(p[0]), reverse=True)
    return pairs


def swap_xml(xml_text: str, pairs: list[tuple[str, str]]) -> tuple[str, dict[str, int]]:
    report = {}
    out = xml_text
    for s, d in pairs:
        count = out.count(s)
        if count:
            out = out.replace(s, d)
            report[s] = count
    return out, report


def extract_body_lines(xml: str) -> list[str]:
    """외부 HWPX의 본문(표 밖 `<hp:t>`) 텍스트를 순서대로 추출.
    표(<hp:tbl>) 내부 텍스트는 제외 — 헤더 셀·회신란 등을 본문에 섞지 않는다.
    """
    from lxml import etree
    NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
    root = etree.fromstring(xml.encode("utf-8"))
    texts: list[str] = []

    def walk(node) -> None:
        tag = etree.QName(node).localname if node.tag is not etree.Comment else ""
        if tag == "tbl":
            return  # 표는 통째로 스킵
        if tag == "t":
            t = (node.text or "")
            if t.strip():
                texts.append(t)
            return
        for child in node:
            walk(child)

    walk(root)
    return texts


def run_scaffold_mode(input_path: Path, dst: dict, dst_profile_dir: Path, output_path: Path) -> None:
    """scaffold 모드: 등록된 학교 템플릿(scaffold_hwpx)을 base로 쓰고 외부 본문만 이식."""
    from lxml import etree
    NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
    NS = {"hp": NS_HP}

    scaffold_path = (dst_profile_dir.parent / dst["scaffold_hwpx"]).resolve()
    if not scaffold_path.exists():
        scaffold_path = Path(dst["scaffold_hwpx"]).resolve()
    if not scaffold_path.exists():
        print(f"[오류] scaffold HWPX 없음: {dst['scaffold_hwpx']}"); sys.exit(3)
    print(f"[scaffold] 기반 템플릿: {scaffold_path}")

    # 외부 본문 추출
    with ZipFile(input_path, "r") as z:
        ext_xml = z.read("Contents/section0.xml").decode("utf-8")
    body_texts = extract_body_lines(ext_xml)
    print(f"[외부] 본문 줄 {len(body_texts)}개 추출")

    # scaffold 복사 + 본문 주입
    with ZipFile(scaffold_path, "r") as z:
        names = z.namelist()
        files = {n: z.read(n) for n in names}

    root = etree.fromstring(files["Contents/section0.xml"])
    # scaffold 본문 영역: paraPrIDRef=24 중 빈 문단
    candidates = root.xpath('.//hp:p[@paraPrIDRef="24"]', namespaces=NS)
    print(f"[scaffold] paraPrIDRef='24' 문단 {len(candidates)}개")

    filled = 0
    for p in candidates:
        if filled >= len(body_texts):
            break
        run = p.find("hp:run", NS)
        if run is None:
            continue
        t = run.find("hp:t", NS)
        if t is not None and (t.text or "").strip():
            continue  # 이미 내용 있음 (헤더/타이틀 셀)
        line = body_texts[filled]
        if t is None:
            t = etree.SubElement(run, f"{{{NS_HP}}}t")
        t.text = line
        filled += 1

    print(f"[scaffold] 본문 {filled}/{len(body_texts)}줄 주입")

    files["Contents/section0.xml"] = etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", standalone=True
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_path, "w", ZIP_DEFLATED) as z:
        if "mimetype" in files:
            z.writestr("mimetype", files["mimetype"], compress_type=ZIP_STORED)
        for n, d in files.items():
            if n == "mimetype":
                continue
            z.writestr(n, d, compress_type=ZIP_DEFLATED)
    print(f"\n[완료] {output_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="HWPX 학교 헤더 자동 교체")
    ap.add_argument("--input", required=True, help="입력 HWPX")
    ap.add_argument("--from", dest="src_profile", help="원본 프로파일 JSON (생략 시 자동 감지)")
    ap.add_argument("--to", dest="dst_profile", required=True, help="대상(본인 학교) 프로파일 JSON")
    ap.add_argument("--output", required=True, help="결과 HWPX 경로")
    ap.add_argument("--no-scaffold", action="store_true", help="scaffold 있어도 무시하고 텍스트 치환 모드 사용")
    args = ap.parse_args()

    input_path = Path(args.input).resolve()
    output_path = Path(args.output).resolve()
    dst_profile_path = Path(args.dst_profile).resolve()
    dst = load_profile(dst_profile_path)

    if not input_path.exists():
        print(f"[오류] 입력 파일 없음: {input_path}"); sys.exit(1)

    # scaffold 모드 우선 (등록된 학교 템플릿이 있으면)
    if dst.get("scaffold_hwpx") and not args.no_scaffold:
        print(f"[모드] scaffold (등록된 학교 템플릿 사용)")
        run_scaffold_mode(input_path, dst, dst_profile_path.parent, output_path)
        return
    print(f"[모드] 텍스트 치환 (scaffold 미등록)")

    with ZipFile(input_path, "r") as z:
        names = z.namelist()
        files = {n: z.read(n) for n in names}

    key = "Contents/section0.xml"
    if key not in files:
        print(f"[오류] {key} 없음"); sys.exit(2)
    xml = files[key].decode("utf-8")

    # src 프로파일: 지정 시 사용, 아니면 자동 감지
    if args.src_profile:
        src = load_profile(Path(args.src_profile).resolve())
        print(f"[소스] 프로파일 로드: {args.src_profile}")
    else:
        src = auto_detect_source(xml)
        print(f"[소스] 자동 감지 결과:")
        for k, v in src.items():
            print(f"  - {k}: {v!r}")
        if not src:
            print("[경고] 자동 감지 실패. --from 프로파일 지정 권장.")

    pairs = build_swap_map(src, dst)
    print(f"\n[설정] 치환 쌍 {len(pairs)}개:")
    for s, d in pairs:
        print(f"  - '{s}' → '{d}'")

    new_xml, report = swap_xml(xml, pairs)
    files[key] = new_xml.encode("utf-8")
    print(f"\n[치환] section0.xml 결과:")
    for s, cnt in report.items():
        print(f"  - '{s}' × {cnt}")
    if not report:
        print("  - (변경 없음)")

    # 로고 교체
    logo_src = dst.get("로고_파일")
    if logo_src:
        logo_path = (Path(args.dst_profile).resolve().parent.parent / logo_src).resolve()
        if not logo_path.exists():
            logo_path = Path(logo_src).resolve()
        if logo_path.exists():
            img_targets = [n for n in names if n.startswith("BinData/") and n.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".gif"))]
            if img_targets:
                target = img_targets[0]
                files[target] = logo_path.read_bytes()
                print(f"\n[로고] 교체: {target} ← {logo_path}")
            else:
                print("\n[로고] BinData에 이미지 없음")
        else:
            print(f"\n[로고] 파일 없음: {logo_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_path, "w", ZIP_DEFLATED) as z:
        if "mimetype" in files:
            z.writestr("mimetype", files["mimetype"], compress_type=ZIP_STORED)
        for name, data in files.items():
            if name == "mimetype":
                continue
            z.writestr(name, data, compress_type=ZIP_DEFLATED)

    print(f"\n[완료] {output_path}")


if __name__ == "__main__":
    main()
