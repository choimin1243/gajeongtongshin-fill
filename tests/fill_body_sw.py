#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SW영재학급 모집 가정통신문 본문 채우기.

sw_result.hwpx의 본문 영역(빈 문단)에
SW영재학급 모집 내용을 순차 삽입해 새 HWPX로 저장한다.
"""
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from lxml import etree

NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": NS_HP}

SKILL_DIR = Path(__file__).resolve().parent.parent
SOURCE = SKILL_DIR / "tests" / "sw_result.hwpx"
OUTPUT = Path.home() / "Desktop" / "SW영재학급_모집_가정통신문.hwpx"

# 가정통신문 본문 — 레퍼런스 PDF 구조 기준
# ※ 서론은 하나의 문단으로 자연 줄바꿈, 섹션 간 빈줄 1개
BODY = """안녕하십니까?
학부모님 가정에 건강과 행복이 가득하시기를 바랍니다. 최근 미래 사회에서 소프트웨어와 인공지능은
모든 분야의 핵심 역량이 되고 있습니다. 우리 학교에서는 이러한 시대적 흐름에 발맞추어
수학·과학·소프트웨어 분야에 재능과 잠재력이 있는 학생들을 조기 발굴하고 창의적 역량을 키우고자
2026학년도 SW영재학급 학생을 모집합니다. 미래를 향해 도전하는 학생들의 지원과 학부모님의
적극적인 관심과 참여를 부탁드립니다.

◆ SW영재학급 소개
  · SW 분야의 특별한 재능과 잠재력을 갖춘 학생을 조기 발굴·육성합니다.
  · 주요 활동: 프로그래밍, AI 기초, 창의적 문제해결, 메이커 활동

◆ 모집 안내
  · 모집 대상: 본교 3~6학년 재학생 (20명 내외)
  · 모집 기간: 2026. 4. 16.(목) ~ 2026. 4. 30.(수)
  · 수업 시간: 매주 토요일 09:00 ~ 12:00 (월 4회)
  · 수업 장소: 본교 컴퓨터실 및 SW교육실
  · 운영 기간: 2026. 5월 ~ 2026. 11월

◆ 선발 방법
  · 서류 심사: 지원서 및 자기소개서 검토
  · 면접 및 역량 평가: 2026. 5. 7.(목) ~ 5. 8.(금)
  · 최종 발표: 2026. 5. 12.(화) (개별 통보)

◆ 신청 방법
  · 하단 신청서 작성 후 담임교사에게 제출
  · 학교 홈페이지(http://ieum.icees.kr) 온라인 신청

◆ 참여 혜택
  · 수업 교재 및 실습 재료 무상 제공
  · 수료 시 교육감 명의 수료증 수여
  · 지역 SW경진대회 우선 참가 기회 제공
  · 관련 분야 대학·연구소 탐방 프로그램 운영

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

    # 본문 영역 빈 문단 찾기: paraPrIDRef="24"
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
