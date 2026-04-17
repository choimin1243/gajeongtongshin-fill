#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_letter.py — 등록된 학교 scaffold로 가정통신문 생성 (공통 스크립트).

학교별 make_*.py 를 일반화한 스크립트.

두 가지 모드:
  A) 본문 주입(--body / --body-file): scaffold의 paraPrIDRef='24' 빈 문단을 본문 줄로 채움 (이음초 패턴)
  B) 치환 dict(--replace-json): scaffold의 본문 문장들을 1:1 치환 (소일초 같은 표 중심 scaffold)

두 모드는 함께 쓸 수 있다. 실행 순서: ① 치환 dict 적용 → ② 본문 주입.

추가 옵션:
  --title TEXT          : scaffold의 제목 텍스트를 TEXT로 치환 (--title-from 으로 원본 지정 가능)
  --title-from TEXT     : 치환할 원본 제목 (생략 시 자동 감지: paraPrIDRef='19' 또는 가장 긴 첫 단락)
  --date YYYY-MM-DD     : 발송일 표시 (찾아서 치환)
  --no-validate         : 빌드 후 validate.py 호출 생략

사용 예 (이음초, 본문 주입):
    python scripts/make_letter.py --school 인천이음초등학교 \
        --output ~/Desktop/이음_안내.hwpx \
        --title "동아리 밴드부 모집 안내" --title-from "녹색어머니회 모집 안내" \
        --body-file body.txt

사용 예 (소일초, 치환 dict):
    python scripts/make_letter.py --school 소일초등학교 \
        --output ~/Desktop/소일_안내.hwpx \
        --replace-json replacements.json
"""
from __future__ import annotations
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import argparse
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from lxml import etree

NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": NS_HP}

SKILL_ROOT = Path(__file__).resolve().parent.parent
REFS_DIR = SKILL_ROOT / "references" / "schools"


def auto_sync_references() -> str | None:
    """references/schools/*.hwpx 자동 동기화.
    references에 파일이 있으면:
      - 가장 최근 mtime 파일을 활성으로 자동 등록
      - 다른 학교는 모두 제거 (사용자가 한 학교 폴더에만 넣어두는 워크플로우 가정)
    이미 sync 상태면 아무 일도 안 함 (활성 학교명 반환).
    """
    if not REFS_DIR.exists():
        return None
    refs = sorted(REFS_DIR.glob("*.hwpx"))
    if not refs:
        return None
    latest = max(refs, key=lambda p: p.stat().st_mtime)

    active_pointer = SKILL_ROOT / "profiles" / "_active.txt"
    current_active = active_pointer.read_text(encoding="utf-8").strip() if active_pointer.exists() else None
    current_scaffold = SKILL_ROOT / "templates" / "schools" / (current_active or "_") / "scaffold.hwpx"

    needs_register = (
        current_active is None
        or not current_scaffold.exists()
        or latest.stat().st_mtime > current_scaffold.stat().st_mtime
    )
    if not needs_register:
        return current_active

    # references 의 모든 파일을 register
    print(f"[sync] references/ 변경 감지 — 자동 등록 실행")
    sys.path.insert(0, str(SKILL_ROOT / "scripts"))
    import register_from_references as rfr
    cleared = rfr.archive_existing_schools()
    if cleared:
        print(f"[sync] 기존 학교 {cleared}개 제거")
    last_name = None
    for p in refs:
        if rfr.register_one(p, overwrite=True):
            with __import__("zipfile").ZipFile(p, "r") as z:
                xml = z.read("Contents/section0.xml").decode("utf-8")
            from swap_school_header import auto_detect_source
            last_name = rfr.school_name_from(p, auto_detect_source(xml))
    if last_name:
        rfr.write_active_pointer(last_name)
        print(f"[sync] 활성 = {last_name!r}")
    return last_name


def load_profile(name: str) -> dict:
    p = SKILL_ROOT / "profiles" / f"{name}.json"
    if not p.exists():
        print(f"[오류] 프로파일 없음: {p}")
        print("       사용 가능한 학교:", [x.stem for x in (SKILL_ROOT / 'profiles').glob('*.json')])
        sys.exit(1)
    return json.loads(p.read_text(encoding="utf-8"))


def resolve_scaffold(profile: dict) -> Path:
    rel = profile.get("scaffold_hwpx")
    if not rel:
        print("[오류] 프로파일에 scaffold_hwpx 키 없음. register_school.py 로 먼저 등록하세요.")
        sys.exit(2)
    p = (SKILL_ROOT / rel).resolve()
    if not p.exists():
        print(f"[오류] scaffold 파일 없음: {p}")
        sys.exit(3)
    return p


def apply_replacements_xml(xml_str: str, replacements: dict[str, str]) -> tuple[str, dict[str, int]]:
    """긴 키부터 치환 (부분일치 방지). 반환: (치환된 XML, 키별 카운트)."""
    out = xml_str
    report: dict[str, int] = {}
    for old, new in sorted(replacements.items(), key=lambda x: -len(x[0])):
        cnt = out.count(old)
        if cnt:
            out = out.replace(old, new)
            report[old] = cnt
    return out, report


def inject_body(xml_str: str, body_lines: list[str]) -> tuple[str, int]:
    """scaffold의 paraPrIDRef='24' 빈 문단에 body_lines 순서대로 주입.

    기존 텍스트가 있는 paraPrIDRef='24' 문단은 비워서 본문 영역만 깔끔히 교체.
    반환: (수정된 XML, 주입 줄 수)
    """
    root = etree.fromstring(xml_str.encode("utf-8"))
    candidates = root.xpath(".//hp:p[@paraPrIDRef='24']", namespaces=NS)

    # 먼저 모든 paraPrIDRef='24' 문단의 hp:t 텍스트 비우기
    for p in candidates:
        for t in p.xpath(".//hp:t", namespaces=NS):
            t.text = ""

    # 새 본문 주입
    filled = 0
    for p in candidates:
        if filled >= len(body_lines):
            break
        run = p.find("hp:run", NS)
        if run is None:
            continue
        t = run.find("hp:t", NS)
        if t is None:
            t = etree.SubElement(run, f"{{{NS_HP}}}t")
        line = body_lines[filled]
        if line:
            t.text = line
        filled += 1

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True).decode("utf-8"), filled


def write_hwpx(scaffold_path: Path, new_section_xml: str, output_path: Path,
               logo_path: Path | None = None) -> None:
    with ZipFile(scaffold_path, "r") as z:
        names = z.namelist()
        files = {n: z.read(n) for n in names}
    files["Contents/section0.xml"] = new_section_xml.encode("utf-8")

    if logo_path and logo_path.exists():
        img_targets = [n for n in names
                       if n.startswith("BinData/")
                       and n.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".gif"))]
        if img_targets:
            target = img_targets[0]
            files[target] = logo_path.read_bytes()
            print(f"[로고] {target} ← {logo_path.name}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_path, "w", ZIP_DEFLATED) as z:
        if "mimetype" in files:
            z.writestr("mimetype", files["mimetype"], compress_type=ZIP_STORED)
        for n, data in files.items():
            if n == "mimetype":
                continue
            z.writestr(n, data, compress_type=ZIP_DEFLATED)


def main() -> None:
    ap = argparse.ArgumentParser(description="등록된 학교 scaffold로 가정통신문 생성")
    ap.add_argument("--school", help="profiles/<학교>.json 의 학교명. 생략 시 profiles/_active.txt 또는 단일 등록 학교 자동 사용.")
    ap.add_argument("--output", required=True, help="결과 HWPX 경로")
    ap.add_argument("--title", help="새 제목")
    ap.add_argument("--title-from", help="치환할 원본 제목 (생략 시 --title 만 적용 못 함)")
    ap.add_argument("--date", help="새 발송일 텍스트 (예: 2026. 4. 16.)")
    ap.add_argument("--date-from", help="치환할 원본 날짜 텍스트")
    ap.add_argument("--body", help="본문 줄바꿈으로 구분된 텍스트")
    ap.add_argument("--body-file", help="본문 텍스트 파일 경로 (UTF-8)")
    ap.add_argument("--auto-body", action="store_true",
                    help="본문 자동 모드: scaffold 본문(헤더·회신란 제외) → --body/--body-file 줄로 1:1 치환")
    ap.add_argument("--replace-json", help="치환 dict JSON 파일 경로 ({\"옛\":\"새\"})")
    ap.add_argument("--inspect", action="store_true",
                    help="scaffold의 본문 후보 텍스트만 출력하고 종료 (사용자가 어떤 텍스트가 자동 치환 대상인지 확인용)")
    ap.add_argument("--no-validate", action="store_true")
    args = ap.parse_args()

    # references/ 자동 sync (사용자가 register 명령 안 줘도 됨)
    auto_sync_references()

    school = args.school
    if not school:
        active = SKILL_ROOT / "profiles" / "_active.txt"
        if active.exists():
            school = active.read_text(encoding="utf-8").strip()
            print(f"[자동] --school 생략 → 활성 학교 '{school}' 사용 (_active.txt)")
        else:
            jsons = [p for p in (SKILL_ROOT / "profiles").glob("*.json") if not p.stem.startswith("_")]
            if len(jsons) == 1:
                school = jsons[0].stem
                print(f"[자동] --school 생략 → 등록된 단일 학교 '{school}' 사용")
            elif len(jsons) == 0:
                print("[오류] 등록된 학교가 없습니다. register_from_references.py 먼저 실행하세요.")
                sys.exit(1)
            else:
                print(f"[오류] 등록된 학교가 {len(jsons)}개. --school 로 지정 필요: {[p.stem for p in jsons]}")
                sys.exit(1)
    profile = load_profile(school)
    scaffold = resolve_scaffold(profile)
    output = Path(args.output).expanduser().resolve()
    print(f"[학교] {school}")
    print(f"[scaffold] {scaffold}")
    print(f"[출력] {output}")

    with ZipFile(scaffold, "r") as z:
        xml = z.read("Contents/section0.xml").decode("utf-8")

    # --inspect: 본문 후보 출력 후 종료
    if args.inspect:
        from auto_body import list_body_texts
        body = list_body_texts(xml, profile)
        print(f"\n=== 본문 후보 hp:t {len(body)}개 ===")
        for i, t in enumerate(body):
            print(f"  {i+1:3d}: {t.strip()[:80]}")
        print("\n새 본문을 같은 수의 줄로 작성해 --auto-body 사용 권장.")
        return

    # 1) 치환 dict 빌드
    replacements: dict[str, str] = {}
    if args.replace_json:
        rj = Path(args.replace_json).resolve()
        replacements.update(json.loads(rj.read_text(encoding="utf-8")))
        print(f"[치환] JSON 키 {len(replacements)}개 로드: {rj.name}")
    if args.title and not args.title_from:
        print("[경고] --title 만 지정됨. --title-from <원본 제목> 도 함께 주세요. (이번엔 무시)")
    elif args.title and args.title_from:
        replacements[args.title_from] = args.title
    if args.date and not args.date_from:
        print("[경고] --date 만 지정됨. --date-from <원본 날짜> 도 함께 주세요. (이번엔 무시)")
    elif args.date and args.date_from:
        replacements[args.date_from] = args.date

    if replacements:
        xml, report = apply_replacements_xml(xml, replacements)
        for old, cnt in report.items():
            new = replacements[old]
            print(f"  · '{old[:30]}{'...' if len(old)>30 else ''}' → '{new[:30]}{'...' if len(new)>30 else ''}' × {cnt}")

    # 2) 본문 주입
    body_lines: list[str] = []
    if args.body_file:
        body_lines = [ln for ln in Path(args.body_file).read_text(encoding="utf-8").splitlines() if ln.strip() != ""]
    elif args.body:
        body_lines = [ln for ln in args.body.splitlines() if ln.strip() != ""]

    if body_lines and args.auto_body:
        from auto_body import auto_replace_body
        xml, stats = auto_replace_body(xml, profile, body_lines)
        print(f"[본문 auto] scaffold {stats['scaffold_본문_줄수']}줄 → 새 본문 {stats['새_본문_줄수']}줄, 치환 {stats['치환_쌍']}쌍")
    elif body_lines:
        xml, filled = inject_body(xml, body_lines)
        print(f"[본문 inject] {filled}/{len(body_lines)}줄 주입 (paraPrIDRef='24')")

    # 3) 저장 (로고 포함)
    logo = None
    if profile.get("로고_파일"):
        candidate = (SKILL_ROOT / profile["로고_파일"]).resolve()
        if candidate.exists():
            logo = candidate
    write_hwpx(scaffold, xml, output, logo_path=logo)
    print(f"[완료] {output}")

    # 4) validate
    if not args.no_validate:
        v = SKILL_ROOT / "scripts" / "validate.py"
        if v.exists():
            r = subprocess.run([sys.executable, str(v), str(output)], capture_output=True, text=True)
            print(r.stdout.strip() or r.stderr.strip())


if __name__ == "__main__":
    main()
