#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.stderr.reconfigure(encoding="utf-8", errors="replace")
"""테스트용 가정통신문 양식 HWPX 생성 (플레이스홀더 포함).

기존 가정통신문 템플릿에서:
  "불법찬조금 및 촌지 수수 근절 안내"  → {문서제목}
  "2025. 11. 28."                      → {날짜}
  "인천이음초등학교장"                  → {학교장}

으로 교체한 form_template.hwpx를 생성합니다.
이후 fill_form.py --reference 로 실제 데이터를 채울 수 있습니다.

실행:
    python tests/make_test_form.py
"""

import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
TESTS_DIR = SKILL_DIR / "tests"
OUTPUT = TESTS_DIR / "form_template.hwpx"

# 치환할 텍스트 매핑: {원본: 플레이스홀더}
REPLACEMENTS = {
    "불법찬조금 및 촌지 수수 근절 안내": "{문서제목}",
    "2025. 11. 28.": "{날짜}",
    "인천이음초등학교장": "{학교장}",
}

import json
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

TEMPLATE_HWPX = SKILL_DIR / "templates" / "가정통신문" / "section0.xml"


def main():
    # 방법: build_hwpx.py로 기본 가정통신문 HWPX 먼저 생성 후
    # section0.xml만 텍스트 치환해 재조립

    tmp_base = TESTS_DIR / "_tmp_base.hwpx"

    print("[1/3] 기본 가정통신문 HWPX 생성...")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "build_hwpx.py"),
         "--template", "가정통신문",
         "--output", str(tmp_base)],
    )
    if result.returncode != 0:
        print("오류: build_hwpx.py 실패")
        sys.exit(1)

    print("\n[2/3] section0.xml에 플레이스홀더 삽입...")
    with ZipFile(tmp_base, "r") as src:
        names = src.namelist()
        section_bytes = src.read("Contents/section0.xml")

    content = section_bytes.decode("utf-8")
    for orig, placeholder in REPLACEMENTS.items():
        if orig in content:
            content = content.replace(orig, placeholder)
            print(f"  [OK] '{orig}' -> '{placeholder}'")
        else:
            print(f"  [--] 미발견: '{orig}' (건너뜀)")

    print(f"\n[3/3] form_template.hwpx 저장: {OUTPUT}")
    with ZipFile(tmp_base, "r") as src:
        with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as dst:
            if "mimetype" in names:
                dst.writestr("mimetype", src.read("mimetype"), compress_type=ZIP_STORED)
            for name in names:
                if name == "mimetype":
                    continue
                if name == "Contents/section0.xml":
                    dst.writestr(name, content.encode("utf-8"), compress_type=ZIP_DEFLATED)
                else:
                    dst.writestr(name, src.read(name), compress_type=ZIP_DEFLATED)

    tmp_base.unlink(missing_ok=True)
    print(f"\n완료: {OUTPUT}")
    print("다음 단계:")
    print(f"  python scripts/fill_form.py --reference {OUTPUT} --data tests/sample_person.json --output tests/result_test.hwpx")


if __name__ == "__main__":
    main()
