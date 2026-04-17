#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""녹색어머니회 모집 가정통신문 본문 채우기.

result_test.hwpx 또는 form_template.hwpx의 본문 영역(빈 문단)에
녹색어머니회 모집 내용을 순차 삽입해 새 HWPX로 저장한다.
"""
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from lxml import etree

NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": NS_HP}

SKILL_DIR = Path(__file__).resolve().parent.parent
SOURCE = SKILL_DIR / "tests" / "result_test.hwpx"
OUTPUT = Path.home() / "Desktop" / "녹색어머니회_모집_가정통신문.hwpx"

# 가정통신문 본문 (빈 줄은 문단 간격)
# 서론: 줄 끝까지 채우고 우측 경계 근처에서 수동 줄바꿈 (각 줄 ≈ 48~52자)
BODY = """안녕하십니까?
학부모님 가정에 건강과 행복이 함께하시기를 기원합니다. 우리 학교에서는 안전한 등하굣길
조성을 위해 2026학년도 녹색어머니회 회원을 모집합니다. 자녀들이 안전하게 등교할 수 있도록
학부모님의 많은 관심과 적극적인 참여를 부탁드립니다.

◆ 녹색어머니회 소개
  · 학생들의 등하굣길 교통안전을 지키기 위한 학부모 자원봉사 조직입니다.
  · 주요 활동: 횡단보도 교통안전 지도, 보행 안전 캠페인

◆ 모집 안내
  · 모집 대상: 본교 재학생 학부모 누구나
  · 모집 기간: 2026. 4. 16.(목) ~ 2026. 4. 30.(수)
  · 활동 시간: 등교 시간 (08:00 ~ 08:40)
  · 활동 장소: 학교 주변 주요 횡단보도
  · 활동 기간: 2026. 5월 ~ 2027. 2월 (월 1~2회 배정)

◆ 신청 방법
  · 하단 회신란 작성 후 담임교사에게 제출
  · 또는 학교 홈페이지(http://ieum.icees.kr)에서 온라인 신청

◆ 참여 혜택
  · 녹색어머니회 조끼 및 안전용품 무상 지원
  · 자원봉사 시간 인정 (연 20시간 이내)
  · 학교 교육활동 우선 참여 기회 제공

학부모님의 적극적인 참여와 관심 부탁드립니다.
문의사항은 학교(☎ 032-870-8400)로 연락 주시기 바랍니다."""


def main() -> None:
    if not SOURCE.exists():
        print(f"오류: 원본 없음: {SOURCE}")
        sys.exit(1)

    # 원본 HWPX 전체 읽기
    with ZipFile(SOURCE, "r") as z:
        names = z.namelist()
        files = {name: z.read(name) for name in names}

    # section0.xml 파싱
    root = etree.fromstring(files["Contents/section0.xml"])

    # 본문 영역 빈 문단 찾기: paraPrIDRef="24" + <hp:run>에 <hp:t> 없거나 비어있음
    candidates = root.xpath('.//hp:p[@paraPrIDRef="24"]', namespaces=NS)
    print(f"[정보] paraPrIDRef='24' 문단 개수: {len(candidates)}")

    body_lines = BODY.split("\n")
    filled = 0

    for p in candidates:
        if filled >= len(body_lines):
            break
        run = p.find("hp:run", NS)
        if run is None:
            continue
        existing_t = run.find("hp:t", NS)
        # 이미 내용이 있으면 건너뜀
        if existing_t is not None and (existing_t.text or "").strip():
            continue

        line = body_lines[filled]
        if line:  # 공백 줄은 건너뜀 (빈 문단 유지)
            if existing_t is None:
                t = etree.SubElement(run, f"{{{NS_HP}}}t")
            else:
                t = existing_t
            t.text = line
        filled += 1

    print(f"[정보] 본문 {filled}줄 채움 (총 {len(body_lines)}줄)")

    # 새 XML 저장
    new_xml = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    # HWPX 재조립
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as z:
        if "mimetype" in files:
            z.writestr("mimetype", files["mimetype"], compress_type=ZIP_STORED)
        for name, data in files.items():
            if name == "mimetype":
                continue
            if name == "Contents/section0.xml":
                z.writestr(name, new_xml, compress_type=ZIP_DEFLATED)
            else:
                z.writestr(name, data, compress_type=ZIP_DEFLATED)

    print(f"[완료] {OUTPUT}")


if __name__ == "__main__":
    main()
