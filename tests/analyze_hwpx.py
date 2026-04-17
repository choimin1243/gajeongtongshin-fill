#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import zipfile
from xml.dom import minidom

# HWPX 파일 경로
hwpx_file = "녹색어머니회_모집_가정통신문_최종.hwpx"

print("=" * 80)
print("HWPX 파일 분석: paraPr id='24'와 charPr id='13'")
print("=" * 80)

with zipfile.ZipFile(hwpx_file, 'r') as z:
    header_xml_raw = z.read('Contents/header.xml').decode('utf-8')
    
    # paraPr id="24" 추출
    start_idx = header_xml_raw.find('<hh:paraPr id="24"')
    if start_idx != -1:
        end_idx = header_xml_raw.find('</hh:paraPr>', start_idx) + len('</hh:paraPr>')
        para_pr_24_xml = header_xml_raw[start_idx:end_idx]
        
        print("\n1. paraPr id='24' XML 원문:")
        print("-" * 80)
        print(para_pr_24_xml)
        print()
        
        # 분석
        print("분석 결과:")
        if 'horizontal="JUSTIFY"' in para_pr_24_xml:
            print("  - align horizontal: JUSTIFY")
        if 'intent value="-4115"' in para_pr_24_xml:
            print("  - indent intent (HwpUnitChar): -4115")
        if 'intent value="-8230"' in para_pr_24_xml:
            print("  - indent intent (default): -8230")
        if 'left value="200"' in para_pr_24_xml:
            print("  - indent left (HwpUnitChar): 200")
        if 'left value="400"' in para_pr_24_xml:
            print("  - indent left (default): 400")
        if 'type="PERCENT" value="125"' in para_pr_24_xml:
            print("  - lineSpacing: PERCENT 125%")
        if 'borderFillIDRef="3"' in para_pr_24_xml:
            print("  - borderFillIDRef: 3")
    
    # charPr id="13" 추출
    start_idx = header_xml_raw.find('<hh:charPr id="13"')
    if start_idx != -1:
        end_idx = header_xml_raw.find('</hh:charPr>', start_idx) + len('</hh:charPr>')
        char_pr_13_xml = header_xml_raw[start_idx:end_idx]
        
        print("\n2. charPr id='13' XML 원문:")
        print("-" * 80)
        print(char_pr_13_xml)
        print()
        
        # 분석
        print("분석 결과:")
        if 'height="1100"' in char_pr_13_xml:
            print("  - 글자 크기: 1100 (약 11pt)")
        if 'hangul="2"' in char_pr_13_xml:
            print("  - 글꼴 (한글): ID 2 (맑은 고딕)")
        if 'textColor="#000000"' in char_pr_13_xml:
            print("  - 글자 색: #000000 (검은색)")
        if 'borderFillIDRef="3"' in char_pr_13_xml:
            print("  - borderFillIDRef: 3")

