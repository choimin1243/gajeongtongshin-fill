#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한글 열어서 알림 닫고 깨끗하게 캡쳐."""
import sys, io, os, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import pyautogui
pyautogui.FAILSAFE = False

SRC = os.environ.get("HWPX_SRC", r"C:\Users\a\roadmap\hwpx_e2e_test\bundle_녹색어머니_v2.hwpx")
OUT_BASE = os.environ.get("HWPX_OUT_BASE", r"C:\Users\a\roadmap\hwpx_e2e_test\clean")

print(f"[열기] {SRC}")
os.startfile(SRC)
time.sleep(13)

# 우측 youtube/chrome 알림창 위치 X 1530, Y 245/455/665 닫기 버튼
for x, y in [(1556, 247), (1556, 455), (1556, 665)]:
    try:
        pyautogui.click(x, y)
        time.sleep(0.3)
    except Exception:
        pass

# 본문 영역 클릭 + 1쪽으로
pyautogui.click(800, 450)
time.sleep(0.5)
for _ in range(8):
    pyautogui.press('pageup')
    time.sleep(0.12)
time.sleep(0.8)

# Ctrl+Home (문서 맨 위)
pyautogui.hotkey('ctrl', 'home')
time.sleep(0.6)

print("[캡쳐 1쪽]")
pyautogui.screenshot(f"{OUT_BASE}_1.png")

# 2쪽
pyautogui.press('pagedown')
time.sleep(0.6)
print("[캡쳐 2쪽]")
pyautogui.screenshot(f"{OUT_BASE}_2.png")
print(f"[저장] {OUT_BASE}_1.png / {OUT_BASE}_2.png")
