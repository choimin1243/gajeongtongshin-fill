#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""이음초등학교 동아리 밴드부 모집 안내 가정통신문 생성.

이음 scaffold(녹색어머니회 가정통신문 기반)의 본문을 비우고 밴드부 내용 주입.
"""
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from lxml import etree

NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": NS_HP}

SKILL = Path(__file__).resolve().parent.parent
SCAFFOLD = SKILL / "templates" / "schools" / "인천이음초등학교" / "scaffold.hwpx"
OUTPUT = Path.home() / "Desktop" / "이음초_동아리_밴드부_안내.hwpx"

# 제목 치환 (scaffold의 녹색어머니회 → 밴드부)
TITLE_MAP = {
    "녹색어머니회 모집 안내": "동아리 밴드부 모집 안내",
}

# 본문: 한 줄 ≈ 48~52자, 우측 경계까지 채움
BODY = """안녕하십니까?
학부모님 가정에 건강과 행복이 함께하시기를 기원합니다. 우리 학교에서는 학생들의
음악적 재능과 협동심을 기르기 위해 2026학년도 동아리 '밴드부'를 운영합니다.
음악을 사랑하는 학생들의 많은 관심과 적극적인 참여를 부탁드립니다.

◆ 밴드부 소개
  · 학생들의 음악적 재능을 발굴하고 협동·창의력을 키우는 동아리 활동
  · 주요 활동: 보컬·드럼·기타·베이스·키보드 합주, 교내 공연

◆ 모집 안내
  · 모집 대상: 본교 4~6학년 재학생 (20명 내외)
  · 모집 기간: 2026. 4. 16.(목) ~ 2026. 4. 30.(수)
  · 활동 시간: 매주 수요일 방과후 (15:00 ~ 16:30)
  · 활동 장소: 본교 음악실
  · 활동 기간: 2026. 5월 ~ 2026. 12월

◆ 신청 방법
  · 하단 회신란 작성 후 담임교사에게 제출
  · 또는 학교 홈페이지(http://ieum.icees.kr)에서 온라인 신청

◆ 참여 혜택
  · 악기 및 장비 무상 대여 (개인 악기 지참도 가능)
  · 학기말 교내 공연 및 발표회 참여 기회
  · 지역 학생 밴드 경연대회 출전 우선권

학부모님의 적극적인 참여와 관심을 부탁드립니다.
문의사항은 학교(☎ 032) 870-8400)로 연락 주시기 바랍니다."""


def main() -> None:
    if not SCAFFOLD.exists():
        print(f"[오류] scaffold 없음: {SCAFFOLD}"); sys.exit(1)

    with ZipFile(SCAFFOLD, "r") as z:
        names = z.namelist()
        files = {n: z.read(n) for n in names}

    xml_bytes = files["Contents/section0.xml"]

    # 1. 제목 치환 (XML 직접)
    xml_str = xml_bytes.decode("utf-8")
    for old, new in TITLE_MAP.items():
        cnt = xml_str.count(old)
        if cnt:
            xml_str = xml_str.replace(old, new)
            print(f"[제목] '{old}' → '{new}' × {cnt}")

    # 2. 본문 paraPrIDRef="24" 영역에 주입
    root = etree.fromstring(xml_str.encode("utf-8"))
    candidates = root.xpath('.//hp:p[@paraPrIDRef="24"]', namespaces=NS)
    print(f"[scaffold] paraPrIDRef='24' 문단 {len(candidates)}개")

    # 기존 녹색어머니회 본문 제거
    for p in candidates:
        for t in p.xpath('.//hp:t', namespaces=NS):
            t.text = ""

    # 새 본문 주입
    lines = BODY.split("\n")
    filled = 0
    for p in candidates:
        if filled >= len(lines):
            break
        run = p.find("hp:run", NS)
        if run is None:
            continue
        t = run.find("hp:t", NS)
        if t is None:
            t = etree.SubElement(run, f"{{{NS_HP}}}t")
        if lines[filled]:
            t.text = lines[filled]
        filled += 1
    print(f"[본문] {filled}/{len(lines)}줄 주입")

    files["Contents/section0.xml"] = etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", standalone=True
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as z:
        if "mimetype" in files:
            z.writestr("mimetype", files["mimetype"], compress_type=ZIP_STORED)
        for n, d in files.items():
            if n == "mimetype":
                continue
            z.writestr(n, d, compress_type=ZIP_DEFLATED)

    print(f"[완료] {OUTPUT}")


if __name__ == "__main__":
    main()
