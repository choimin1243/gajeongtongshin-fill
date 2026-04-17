#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""소일초등학교 학부모설명회 안내문 생성."""
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from lxml import etree

NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": NS_HP}

SKILL = Path(__file__).resolve().parent.parent
SCAFFOLD = SKILL / "templates" / "schools" / "소일초등학교" / "scaffold.hwpx"
OUTPUT = Path.home() / "Desktop" / "소일초_학부모설명회_안내.hwpx"

# 원본 텍스트 → 학부모설명회 텍스트 (1:1 매핑)
REPLACEMENTS = {
    "부천FC 프로축구선수와 함께하는 축구 클리닉": "2026학년도 학부모설명회 안내",
    "체육": "교무",
    "유소년 체육활동 활성화 및 건강한 공동체 형성을 위해 4~6학년 학생들을 대상으로 진행되는 부천FC1995 소속 프로축구선수와 함께하는 일일 축구 클리닉을 진행하고자 합니다.":
        "2026학년도 학교 교육과정과 주요 교육활동을 학부모님께 안내드리고자 학부모설명회를 개최합니다. 자녀의 학교 생활과 교육 방향에 대한 이해를 돕는 자리이오니 학부모님의 많은 관심과 참여를 부탁드립니다.",
    "1. 대상: 본교 4~6학년 학생 20명":
        "1. 일시: 2026. 4. 25.(금) 14:00 ~ 16:00",
    "2. 일자: 4월 30일(화)":
        "2. 장소: 본교 시청각실",
    "3. 시간: 15:00~16:30":
        "3. 대상: 본교 재학생 학부모",
    "4. 내용: 축구 클리닉, 미니 사인회, 기념사진 촬영, 기념품 제공 등":
        "4. 내용: 2026학년도 학교 교육과정, 학년별 교육활동, 학부모회 운영 계획 안내",
    "5. 장소: 본교 운동장 (우천 시 체육관 활용)":
        "5. 비고: 주차 공간이 협소하니 대중교통 이용 권장 (자녀 동반 참석 가능)",
    "※ 참가 동의서는 이알리미를 통해": "※ 참석 확인은 이알리미를 통해",
    "4월 9일(수)": "4월 23일(수)",
    "※ 희망자 신청 인원이 20명이 초과될 경우, 참여 학생은 추첨을 통해 선정될 예정입니다. (단, 축구 학생선수는 우선 선정될 수 있음을 안내드립니다.)":
        "※ 학부모님의 적극적인 참여와 관심을 부탁드립니다. 문의사항은 학교(☎ 070-7099-8388)로 연락 주시기 바랍니다.",
    # 회신란
    "※수집된 개인정보는 축구클리닉 업무에 한하여 사용됩니다.":
        "※수집된 개인정보는 학부모설명회 업무에 한하여 사용됩니다.",
    "동의한 경우에만 축구클리닉 참여가 가능합니다.":
        "동의한 경우에만 학부모설명회 참석이 가능합니다.",
    "부천FC 축구 클리닉에 참여하는 것을 보호자로서 동의합니다.":
        "학부모설명회에 참석하는 것을 보호자로서 동의합니다.",
}


def main() -> None:
    if not SCAFFOLD.exists():
        print(f"[오류] scaffold 없음: {SCAFFOLD}"); sys.exit(1)

    with ZipFile(SCAFFOLD, "r") as z:
        names = z.namelist()
        files = {n: z.read(n) for n in names}

    xml = files["Contents/section0.xml"].decode("utf-8")

    # 긴 것부터 치환 (부분일치 방지)
    total = 0
    for old, new in sorted(REPLACEMENTS.items(), key=lambda x: -len(x[0])):
        cnt = xml.count(old)
        if cnt:
            xml = xml.replace(old, new)
            total += cnt
            print(f"  [OK] '{old[:40]}...' × {cnt}")
        else:
            print(f"  [미발견] '{old[:40]}...'")
    print(f"[치환] 총 {total}건")

    files["Contents/section0.xml"] = xml.encode("utf-8")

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
