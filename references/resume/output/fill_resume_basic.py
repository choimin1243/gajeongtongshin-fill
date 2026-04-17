#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fill_resume_basic.py — [서식_1]이력서_기본.hwpx 전용 셀 주소 기반 자동 기입.

이 스크립트는 33행×23열 이력서 서식의 XML을 셀 주소(colAddr, rowAddr)로
정확하게 타겟팅하여 profile.txt 데이터를 채운다.

Usage:
    python fill_resume_basic.py --input 이력서.hwpx --profile profile.txt --output 결과.hwpx [--open]
"""
from __future__ import annotations
import sys, os, argparse, re, shutil, tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
from lxml import etree

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent.parent   # hwpxskill/
DEFAULT_PROFILE = SKILL_ROOT / "references" / "resume" / "profile.txt"

NS = {
    'hp': 'http://www.hancom.co.kr/hwpml/2011/paragraph',
    'hs': 'http://www.hancom.co.kr/hwpml/2011/section',
    'hc': 'http://www.hancom.co.kr/hwpml/2011/core',
    'hh': 'http://www.hancom.co.kr/hwpml/2011/head',
}


def parse_profile(path: Path) -> dict[str, str]:
    """profile.txt → {키: 값}."""
    data: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        data[key.strip()] = value.strip()
    return data


def set_cell_text(root, col: int, row: int, text: str) -> bool:
    """셀(colAddr, rowAddr) 안의 첫 hp:t 텍스트를 교체한다. 성공 시 True."""
    for tc in root.iter('{http://www.hancom.co.kr/hwpml/2011/paragraph}tc'):
        ca = tc.find('{http://www.hancom.co.kr/hwpml/2011/paragraph}cellAddr')
        if ca is not None:
            if int(ca.get('colAddr', '-1')) == col and int(ca.get('rowAddr', '-1')) == row:
                # 첫 hp:t 찾기
                for t_el in tc.iter('{http://www.hancom.co.kr/hwpml/2011/paragraph}t'):
                    t_el.text = text
                    return True
                # hp:t가 없으면 첫 run에 생성
                for run in tc.iter('{http://www.hancom.co.kr/hwpml/2011/paragraph}run'):
                    t_new = etree.SubElement(run, '{http://www.hancom.co.kr/hwpml/2011/paragraph}t')
                    t_new.text = text
                    return True
    return False


def set_cell_texts(root, col: int, row: int, texts: list[str]) -> bool:
    """셀 안의 여러 hp:p(문단)에 각각 텍스트를 배치한다."""
    for tc in root.iter('{http://www.hancom.co.kr/hwpml/2011/paragraph}tc'):
        ca = tc.find('{http://www.hancom.co.kr/hwpml/2011/paragraph}cellAddr')
        if ca is not None:
            if int(ca.get('colAddr', '-1')) == col and int(ca.get('rowAddr', '-1')) == row:
                # 모든 hp:p의 첫 hp:t를 순서대로 교체
                sub = tc.find('{http://www.hancom.co.kr/hwpml/2011/paragraph}subList')
                if sub is None:
                    return False
                paras = sub.findall('{http://www.hancom.co.kr/hwpml/2011/paragraph}p')
                for i, txt in enumerate(texts):
                    if i < len(paras):
                        p = paras[i]
                        t_el = p.find('.//{http://www.hancom.co.kr/hwpml/2011/paragraph}t')
                        if t_el is not None:
                            t_el.text = txt
                        else:
                            for run in p.iter('{http://www.hancom.co.kr/hwpml/2011/paragraph}run'):
                                t_new = etree.SubElement(run, '{http://www.hancom.co.kr/hwpml/2011/paragraph}t')
                                t_new.text = txt
                                break
                return True
    return False


def remove_all_lineseg(root):
    """모든 hp:linesegarray 제거 (뷰어가 재계산)."""
    for ls in root.findall('.//{http://www.hancom.co.kr/hwpml/2011/paragraph}linesegarray'):
        ls.getparent().remove(ls)


def fill_resume(input_hwpx: Path, profile: dict, output_path: Path) -> None:
    """이력서 HWPX의 section0.xml을 profile 데이터로 셀별 채우기."""
    # 1) ZIP 읽기
    with ZipFile(input_hwpx) as z:
        section_xml = z.read("Contents/section0.xml")
        all_entries = z.namelist()

    root = etree.fromstring(section_xml)

    # === 2페이지 구조 대응 === 
    # 이 이력서는 2쪽짜리로, 동일한 표(tbl)가 두 번 반복된다.
    # 첫 번째 tbl만 채우면 된다 (두 번째는 빈 예비 양식).
    tables = root.findall('.//{http://www.hancom.co.kr/hwpml/2011/paragraph}tbl')
    if len(tables) >= 2:
        # 두 번째 테이블과 그 이후 제거 — 1쪽만 출력
        for tbl in tables[1:]:
            parent = tbl.getparent()
            if parent is not None:
                parent.remove(tbl)

    # === 인적사항 기입 (셀 주소 기반) ===
    
    # 1쪽 표 구조 (33×23):
    # Row 0: 입사지원서 (col0, colSpan=23)
    # Row 1: 구분선 (빈)
    # Row 2: 구분선 (빈)
    # Row 3: 사진(col0,rowSpan4) | 성명(col1) | 한글(col4) | [이름값](col6) | 한문(col13) | [한자값](col17)
    # Row 4: 생년월일(col1) | [생년월일값](col4) | 연령(col14) | [나이값](col20)
    # Row 5: 주소(col1) | [주소값](col4,colSpan19)
    # Row 6: 연락처(col1) | [전화값](col4) | H.P(col7) | [핸드폰](col10) | E-MAIL(col16) | [이메일](col21)
    # Row 7: 구분선
    # Row 8: 학력사항 헤더
    # Row 9: 학교명|재학기간|전공|수학구분 헤더
    # Row 10: [고등학교](col0) | [기간](col4) | [전공](col12) | [졸/중/재](col20)
    # Row 11: [대학교](col0) | [기간](col4) | [전공](col12) | [졸/중/재](col20)
    # Row 12: (3번째 학력, 빈칸)
    # Row 13: 구분선
    # Row 14: 경력사항 헤더
    # Row 15: 회사명|기간|담당부서/직위|업무내용 헤더
    # Row 16: [현직장](col0) | [기간](col4) | [부서/직위](col12) | [업무](col18)
    # Row 17: [이전직장](col0) | [기간](col4) | [부서/직위](col12) | [업무](col18)
    # Row 18: (3번째 경력, 빈칸)
    # Row 19: 구분선
    # Row 20: 자격사항 / 능력사항 헤더
    # Row 21: 자격명|취득일자|발급기관 | 컴퓨터활용능력|어학사항 헤더
    # Row 22: [자격1](col0) | [일자1](col2) | [기관1](col5) | [컴활](col11) | [상중하](col15) | [어학1](col19) | [상중하](col22)
    # Row 23: [자격2](col0) | [일자2](col2) | [기관2](col5) | [컴활](col11) | [상중하](col15) | [어학2](col19) | [상중하](col22)
    # Row 24: (3번째 자격, 빈칸)
    # Row 25: 구분선
    # Row 26: 직업훈련 등 교육이수 사항 헤더
    # Row 27: 교육기간|교육명|교육내용|기관명 헤더
    # Row 28-30: (교육 빈칸)
    # Row 31: 날짜/작성자
    # Row 32: 하단선

    # --- 인적사항 ---
    set_cell_text(root, 6, 3, profile.get('이름', ''))        # 한글 이름
    set_cell_text(root, 17, 3, profile.get('한자이름', ''))    # 한문 이름

    # 생년월일 파싱
    dob = profile.get('생년월일', '')
    if dob:
        parts = dob.split('-')
        if len(parts) == 3:
            dob_text = f"{parts[0]}년  {parts[1]}월  {parts[2]}일"
        else:
            dob_text = dob
    else:
        dob_text = ''
    set_cell_text(root, 4, 4, dob_text)                       # 생년월일

    age = profile.get('나이', '')
    set_cell_text(root, 20, 4, f"만  {age}  세" if age else '')  # 연령

    # 주소 (2개 문단: 우편번호 줄 + 상세주소)
    zipcode = profile.get('우편번호', '')
    address = profile.get('주소', '')
    set_cell_texts(root, 4, 5, [
        f" (우편번호 : {zipcode}) " if zipcode else '',
        f" {address}" if address else ''
    ])

    # 연락처
    set_cell_text(root, 4, 6, profile.get('집전화', ''))        # 자택 전화
    set_cell_text(root, 10, 6, profile.get('전화번호', ''))      # H.P
    set_cell_text(root, 21, 6, profile.get('이메일', ''))        # E-MAIL

    # --- 학력사항 ---
    # 고등학교 (Row 10)
    hs_name = profile.get('고등학교', '')
    hs_grad = profile.get('고등학교_졸업', '')
    set_cell_text(root, 0, 10, hs_name)
    if hs_grad:
        # 기간: 3년 전 입학 추정
        yr = hs_grad.replace('.', '')[:4]
        try:
            entry_yr = str(int(yr) - 3)
            hs_period = f"{entry_yr}.03 ~  {hs_grad}"
        except:
            hs_period = f"~  {hs_grad}"
        set_cell_text(root, 4, 10, hs_period)
    set_cell_text(root, 12, 10, '')                            # 전공 (고교: 없음)
    set_cell_text(root, 20, 10, '졸업')

    # 대학교 (Row 11)
    univ = profile.get('대학교', '')
    major = profile.get('대학전공', '')
    univ_enter = profile.get('대학_입학', '')
    univ_grad = profile.get('대학_졸업', '')
    set_cell_text(root, 0, 11, univ)
    if univ_enter and univ_grad:
        set_cell_text(root, 4, 11, f"{univ_enter} ~  {univ_grad}")
    set_cell_text(root, 12, 11, major)
    set_cell_text(root, 20, 11, '졸업')

    # --- 경력사항 ---
    # 현직장 (Row 16)
    set_cell_text(root, 0, 16, profile.get('현직장', ''))
    set_cell_text(root, 4, 16, profile.get('현직장_기간', '').replace('~', '~'))
    set_cell_text(root, 12, 16, profile.get('현직책', ''))
    set_cell_text(root, 18, 16, profile.get('경력요약', ''))

    # 이전직장 (Row 17)
    set_cell_text(root, 0, 17, profile.get('이전직장1', ''))
    set_cell_text(root, 4, 17, profile.get('이전직장1_기간', '').replace('~', '~'))
    set_cell_text(root, 12, 17, profile.get('이전직책1', ''))
    set_cell_text(root, 18, 17, '')

    # --- 자격사항 ---
    # 자격증1 (Row 22)
    set_cell_text(root, 0, 22, profile.get('자격증1', ''))
    set_cell_text(root, 2, 22, profile.get('자격증1_취득', ''))
    set_cell_text(root, 5, 22, '')   # 발급기관

    # 자격증2 (Row 23)
    set_cell_text(root, 0, 23, profile.get('자격증2', ''))
    set_cell_text(root, 2, 23, profile.get('자격증2_취득', ''))
    set_cell_text(root, 5, 23, '')   # 발급기관

    # --- 능력사항 ---
    # 컴퓨터활용능력 (Row 22): col11
    set_cell_text(root, 11, 22, profile.get('핵심역량', '').split(',')[0].strip() if profile.get('핵심역량') else '')
    set_cell_text(root, 15, 22, '상')  # 상/중/하

    # 어학사항 (Row 22): col19
    lang1 = profile.get('외국어1', '')
    lang1_level = profile.get('외국어1_수준', '')
    set_cell_text(root, 19, 22, lang1)
    set_cell_text(root, 22, 22, '상' if 'TOEIC 900' in lang1_level or '비즈니스' in lang1_level else '중')

    # 어학사항 2 (Row 23)
    lang2 = profile.get('외국어2', '')
    lang2_level = profile.get('외국어2_수준', '')
    set_cell_text(root, 19, 23, lang2)
    set_cell_text(root, 22, 23, '하' if '기초' in lang2_level else '중')

    # --- 날짜/작성자 (Row 31) ---
    # 이 셀은 3개 문단으로 구성: 빈줄, 날짜, 작성자
    apply_date = profile.get('지원일', '2026-04-17')
    parts = apply_date.split('-')
    name = profile.get('이름', '')
    if len(parts) == 3:
        date_text = f"{parts[0]}년  {parts[1]}월  {parts[2]}일"
    else:
        date_text = apply_date
    set_cell_texts(root, 0, 31, [
        '',
        date_text,
        f"작 성 자 :  {name}        (인)"
    ])

    # 3) linesegarray 제거 (뷰어 재계산)
    remove_all_lineseg(root)

    # 4) XML 직렬화
    new_xml = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    # 5) ZIP 재조립
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(input_hwpx) as zin, ZipFile(output_path, 'w') as zout:
        for entry in zin.namelist():
            if entry == "Contents/section0.xml":
                zout.writestr(entry, new_xml, compress_type=ZIP_DEFLATED)
            elif entry == "mimetype":
                zout.writestr(entry, zin.read(entry), compress_type=ZIP_STORED)
            else:
                zout.writestr(entry, zin.read(entry), compress_type=ZIP_DEFLATED)

    print(f"[완료] {output_path}")


def main():
    ap = argparse.ArgumentParser(description="[서식_1]이력서_기본.hwpx 자동 기입")
    ap.add_argument("--input", type=Path, required=True, help="원본 이력서 HWPX")
    ap.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="profile.txt")
    ap.add_argument("--output", type=Path, required=True, help="결과 HWPX 경로")
    ap.add_argument("--open", action="store_true", help="완료 후 한글로 열기")
    args = ap.parse_args()

    if not args.input.exists():
        raise SystemExit(f"[오류] 입력 파일 없음: {args.input}")
    if not args.profile.exists():
        raise SystemExit(f"[오류] 프로필 없음: {args.profile}")

    profile = parse_profile(args.profile)
    print(f"[profile] {len(profile)}개 키 로드")

    fill_resume(args.input, profile, args.output)

    if args.open and sys.platform.startswith("win"):
        print(f"[열기] {args.output}")
        os.startfile(str(args.output))


if __name__ == "__main__":
    main()
