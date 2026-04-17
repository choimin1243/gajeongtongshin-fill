#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_body.py — scaffold의 본문 텍스트를 자동 식별하고 새 본문으로 매핑.

용도:
    make_letter.py에서 import해서 사용. scaffold의 본문 영역(헤더·회신란 제외)
    hp:t 노드를 식별 → 새 본문 줄을 1:1 매핑.

핵심 함수:
    list_body_texts(xml, profile): scaffold 안의 본문 hp:t 텍스트 리스트 반환
    auto_replace_body(xml, profile, new_body_lines): 본문 텍스트를 새 본문으로 치환한 XML 반환
"""
from __future__ import annotations
from lxml import etree

NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS = {"hp": NS_HP}

# 학교 헤더에 포함되는 키 (auto_detect_source가 잡는 것과 동일)
HEADER_KEYS = (
    "학교명", "학교명_축약", "슬로건", "URL", "전화번호",
    "배너", "배너2", "배너2_축약", "학교장",
)

# 회신란/고정 라벨 — 본문이 아니라 양식의 일부 (보존)
RESERVE_PHRASES = {
    "가 정 통 신 문", "업무담당:", "동의합니다.", "동의합니다", "동의하지 않습니다.",
    "동의하지 않습니다", "(인)", "보호자", "학년", "반", "번", "성별",
    "남   여", "남", "여", "학생명:", "학생과의 관계", "□", ")",
    "보호자               (인)",
}

# 양식의 정형 안내(법령 인용 등) — 본문이 아니라 보존
RESERVE_PREFIXES = (
    "※개인정보보호법", "※ 개인정보보호법",
    "까지 회신해주시기",
)
# 주의: "※수집된 개인정보..." / "동의한 경우에만 ... 참여 가능" 등은 학교 행사명을
#       포함할 수 있어 본문 후보로 넣어 사용자 새 본문에서 치환되도록 함.


def is_header_text(text: str, profile: dict) -> bool:
    """text가 프로파일의 학교 헤더 정보 중 하나와 일치하면 True."""
    t = text.strip()
    if not t:
        return False
    for k in HEADER_KEYS:
        v = (profile.get(k) or "").strip()
        if v and (t == v or t in v or v in t):
            return True
    return False


def is_reserved(text: str) -> bool:
    """text가 회신란/고정 라벨이면 True."""
    t = text.strip()
    if not t:
        return True  # 빈 텍스트는 스킵
    if t in RESERVE_PHRASES:
        return True
    for prefix in RESERVE_PREFIXES:
        if t.startswith(prefix):
            return True
    return False


def list_body_texts(xml: str, profile: dict) -> list[str]:
    """scaffold XML에서 본문 후보 hp:t 텍스트를 순서대로 반환.
    헤더 정보 + 회신란/고정 라벨은 제외.
    """
    root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    out: list[str] = []
    for t in root.xpath(".//hp:t", namespaces=NS):
        text = (t.text or "")
        s = text.strip()
        if not s:
            continue
        if is_header_text(s, profile):
            continue
        if is_reserved(s):
            continue
        out.append(text)
    return out


def list_body_paragraph_refs(xml: str, profile: dict) -> set[str]:
    """본문 hp:t 가 속한 paragraph 의 paraPrIDRef 들을 set 으로 반환.
    charPr 13 통일 대상 paragraph 식별용.
    """
    root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    refs: set[str] = set()
    for t in root.xpath(".//hp:t", namespaces=NS):
        text = (t.text or "").strip()
        if not text or is_header_text(text, profile) or is_reserved(text):
            continue
        # 부모 paragraph 찾기
        p = t.getparent()
        while p is not None and etree.QName(p).localname != "p":
            p = p.getparent()
        if p is not None:
            ref = p.get("paraPrIDRef")
            if ref:
                refs.add(ref)
    return refs


def auto_replace_body(xml: str, profile: dict, new_lines: list[str]) -> tuple[str, dict]:
    """scaffold 본문 텍스트를 새 본문 줄로 1:1 치환.

    - new_lines 가 본문 후보 수보다 적으면: 남는 hp:t는 빈 문자열로 치환 (지면 정리)
    - new_lines 가 본문 후보 수보다 많으면: 마지막 후보에 나머지 줄을 합쳐 넣음
    - 각 새 줄 끝에 자동 공백 추가: 원본은 한 문단을 hp:t 여러 개로 쪼개 둘 수 있음 →
      새 줄 끝/시작이 한국어로 끝나/시작하면 ' '를 보강해서 다음 hp:t와의 단어 경계 유지.

    반환: (수정된 XML, 통계 dict)
    """
    body = list_body_texts(xml, profile)
    n_body = len(body)
    n_new = len(new_lines)
    pairs: list[tuple[str, str]] = []

    def normalize(s: str) -> str:
        # 정책 (모범, 2026-04-16 확정): hp:t 끝에 항상 \n 강제.
        # → 사용자가 body.txt 에 끊은 줄대로 표시 (소제목 분리, 행 정렬 일관).
        # paragraph paraPr 의 hc:intent/hc:left=0 + 본문 charPr 13 통일과 결합되면
        # 모든 줄이 같은 X 위치에서 시작하고 양쪽 정렬 효과도 자동 적용.
        if not s:
            return s
        return s + "\n"

    if n_new <= n_body:
        # 새 본문 마지막 줄은 scaffold 마지막 hp:t (보통 날짜 영역) 에 매핑
        # → 날짜가 학교장 바로 위에 위치 보존됨
        if n_new >= 2:
            head_lines = new_lines[:-1]
            tail_line = new_lines[-1]
            for i in range(len(head_lines)):
                pairs.append((body[i], normalize(head_lines[i])))
            # 중간 hp:t 는 빈 문자열로 (scaffold 빈 줄 영역 정리)
            for i in range(len(head_lines), n_body - 1):
                pairs.append((body[i], ""))
            pairs.append((body[-1], normalize(tail_line)))
        else:
            for i, old in enumerate(body):
                new = new_lines[i] if i < n_new else ""
                pairs.append((old, normalize(new)))
    else:
        # 마지막 본문 hp:t에 남은 줄 합쳐서 넣음
        for i, old in enumerate(body):
            if i < n_body - 1:
                pairs.append((old, normalize(new_lines[i])))
            else:
                pairs.append((old, "\n".join(new_lines[i:])))

    # 긴 것부터 치환 (부분일치 방지)
    pairs.sort(key=lambda p: -len(p[0]))
    out = xml
    for old, new in pairs:
        if old != new and old in out:
            out = out.replace(old, new)

    # paragraph paraPr 의 first-line indent 제거 — 자동 줄바꿈된 둘째 줄과 시작 열 정렬
    out = _zero_first_line_indent(out)

    # 본문 식별된 paragraph 들의 hp:run charPrIDRef 를 "13" 으로 통일
    body_refs = list_body_paragraph_refs(xml, profile)
    out = _unify_body_charpr(out, body_refs)

    stats = {
        "scaffold_본문_줄수": n_body,
        "새_본문_줄수": n_new,
        "치환_쌍": len(pairs),
        "본문_샘플": body[:3],
    }
    return out, stats


def _zero_first_line_indent(xml: str) -> str:
    """줄 정렬 핵심 패치 (bundle FILL_GUIDE / hwpx-rules 기반).

      1) hc:intent value → "0" (hanging indent 무력화)
      2) hc:left value → "0"
      3) hp:linesegarray 전부 제거 → 뷰어가 재계산

    주의: charPr 통일은 _unify_body_charpr 에서 본문 식별 결과로 적용 (이 함수에선 X).
    """
    import re
    xml = re.sub(r'(<hc:intent value=)"-?\d+"', r'\1"0"', xml)
    xml = re.sub(r'(<hc:left value=)"-?\d+"', r'\1"0"', xml)
    xml = re.sub(r'<hp:linesegarray\b[^>]*/>', '', xml)
    xml = re.sub(r'<hp:linesegarray\b[^>]*>.*?</hp:linesegarray>', '', xml, flags=re.DOTALL)
    return xml


def _unify_body_charpr(xml: str, body_paragraph_refs: set[str]) -> str:
    """본문 식별된 paragraph (paraPrIDRef ∈ body_paragraph_refs) 안의 hp:run
    charPrIDRef 를 모두 "13" 으로 통일. 헤더/제목/날짜/학교장 paragraph 는 영향 X.

    원리: 템플릿 복제로 run의 charPrIDRef 가 원본을 따라와 본문에 헤더용 글자 서식이
    섞임 → JUSTIFY wrap 위치 예측 깨짐, 줄간격 어긋남, 1쪽 초과 등 발생.
    본문 run 글자 서식을 13으로 통일하면 wrap 일관 + 줄간격 균일.
    """
    import re
    if not body_paragraph_refs:
        return xml

    refs_pattern = "|".join(re.escape(r) for r in body_paragraph_refs)

    def fix(m: "re.Match") -> str:
        block = m.group(0)
        return re.sub(r'(<hp:run\s+[^>]*?charPrIDRef=)"[^"]+"', r'\1"13"', block)

    return re.sub(
        rf'<hp:p\b[^>]*\bparaPrIDRef="(?:{refs_pattern})"[^>]*>.*?</hp:p>',
        fix, xml, flags=re.DOTALL
    )
