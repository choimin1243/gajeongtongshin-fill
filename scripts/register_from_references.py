#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""register_from_references.py — references/schools/ 폴더의 HWPX들을 자동 등록.

워크플로우:
    1. 다른 학교 선생님이 본인 학교 가정통신문 HWPX 한 개를
       skills/hwpxskill/references/schools/ 에 그대로 떨어뜨림
    2. python scripts/register_from_references.py 한 번 실행
    3. 자동으로 학교명 감지 → 프로파일 + scaffold + 로고 등록

각 HWPX마다:
    profiles/<학교명>.json
    templates/schools/<학교명>/scaffold.hwpx
    templates/schools/<학교명>/logo.<원본확장자>

이미 등록된 학교는 기본 스킵. --overwrite 로 강제 갱신.
"""
from __future__ import annotations
import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import argparse
import json
import shutil
from datetime import date
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from swap_school_header import auto_detect_source

SKILL_ROOT = Path(__file__).resolve().parent.parent
REFS_DIR = SKILL_ROOT / "references" / "schools"


def extract_first_image(hwpx_path: Path, out_dir: Path) -> str | None:
    """HWPX의 BinData 첫 이미지를 out_dir/logo.<ext>로 추출. 상대 경로 반환."""
    with ZipFile(hwpx_path, "r") as z:
        names = z.namelist()
        targets = [n for n in names
                   if n.startswith("BinData/")
                   and n.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".gif"))]
        if not targets:
            return None
        src = targets[0]
        ext = Path(src).suffix
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"logo{ext}"
        out_path.write_bytes(z.read(src))
        return out_path.relative_to(SKILL_ROOT).as_posix()


def extract_all_images(hwpx_path: Path, out_dir: Path) -> list[str]:
    """HWPX의 BinData 모든 이미지를 out_dir/BinData/<원본파일명>로 추출.

    반환: 추출된 이미지들의 SKILL_ROOT 기준 상대경로 리스트 (HWPX 내부 순서 유지).
    merge_school_template.py 경로에서는 학교 HWPX 자체가 base 라 필요 없지만,
    레거시 swap_school_header.py 경로에서 본문 사진까지 교체하려면 필요.
    """
    with ZipFile(hwpx_path, "r") as z:
        names = z.namelist()
        targets = [n for n in names
                   if n.startswith("BinData/")
                   and n.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".gif"))]
        if not targets:
            return []
        bin_dir = out_dir / "BinData"
        bin_dir.mkdir(parents=True, exist_ok=True)
        rels: list[str] = []
        for src in targets:
            out_path = bin_dir / Path(src).name
            out_path.write_bytes(z.read(src))
            rels.append(out_path.relative_to(SKILL_ROOT).as_posix())
        return rels


def school_name_from(hwpx_path: Path, detected: dict) -> str:
    """학교명 결정: 자동 감지 우선, 실패 시 파일명 stem."""
    name = detected.get("학교명", "").strip()
    if name:
        return name
    # 파일명에서 학교명 추출 시도 ("○○초등학교_..." 또는 "○○중학교_...")
    import re
    m = re.search(r"([가-힣]{2,10}(?:초등|중|고등|초|중|고)학교)", hwpx_path.stem)
    if m:
        return m.group(1)
    return hwpx_path.stem  # fallback


def register_one(hwpx_path: Path, overwrite: bool = True) -> bool:
    """하나의 HWPX → 프로파일 + scaffold + 로고 등록. 성공 시 True.

    **HWPX 단독 등록 정책 (2026-04-17 변경)**
    - references/schools/ 에 `.hwpx` 파일 하나만 있으면 모든 서식이 갱신된다.
    - 별도의 로고 이미지 파일을 같은 폴더에 둘 필요 없음.
    - 로고는 HWPX 내부 BinData/ 의 첫 이미지에서 자동 추출한다.
    - BinData 에 이미지가 없더라도 오류 없이 진행 (로고 없는 서식도 유효).
    - 이미 같은 학교가 등록되어 있어도 기본값은 **덮어쓰기** (서식 항상 최신화).
    """
    print(f"\n=== {hwpx_path.name} ===")

    with ZipFile(hwpx_path, "r") as z:
        xml = z.read("Contents/section0.xml").decode("utf-8")
    detected = auto_detect_source(xml)

    name = school_name_from(hwpx_path, detected)
    print(f"[학교명] {name}")

    profile_path = SKILL_ROOT / "profiles" / f"{name}.json"
    scaffold_dir = SKILL_ROOT / "templates" / "schools" / name
    scaffold_path = scaffold_dir / "scaffold.hwpx"

    if profile_path.exists() and not overwrite:
        print(f"[스킵] 이미 등록됨: {profile_path.name} (--no-overwrite 해제 시 갱신됨)")
        return False
    if profile_path.exists():
        print(f"[갱신] 기존 프로파일 덮어쓰기: {profile_path.name}")

    # 1. scaffold 복사 (실패 시 정리)
    scaffold_dir.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(hwpx_path, scaffold_path)
    except Exception as e:
        print(f"[오류] scaffold 복사 실패: {e}")
        return False
    print(f"[scaffold] {scaffold_path.relative_to(SKILL_ROOT)}")

    # 2. 로고 추출 (HWPX 내부 BinData/ 에서만 — 외부 사진 파일 불필요)
    logo_rel = extract_first_image(hwpx_path, scaffold_dir)
    if logo_rel:
        print(f"[로고] {logo_rel} (HWPX 내부 BinData 에서 자동 추출)")
    else:
        print("[로고] 없음 — BinData 이미지 미포함. 서식은 로고 없이 정상 등록됩니다.")

    # 2-b. 전체 BinData 이미지 추출 (본문 사진까지 자동 교체용)
    all_imgs = extract_all_images(hwpx_path, scaffold_dir)
    if all_imgs:
        print(f"[BinData] 이미지 {len(all_imgs)}개 보관 → {scaffold_dir.name}/BinData/")

    # 3. 프로파일 작성
    profile = {
        "_설명": f"{name} 가정통신문 양식. {hwpx_path.name} 에서 자동 감지·등록.",
        "_등록일": date.today().isoformat(),
        "_원본파일": hwpx_path.name,
        "학교명": detected.get("학교명", name),
        "학교명_축약": detected.get("학교명_축약", ""),
        "슬로건": detected.get("슬로건", ""),
        "URL": detected.get("URL", ""),
        "전화번호": detected.get("전화번호", ""),
        "배너": detected.get("배너", ""),
        "배너2": detected.get("배너2", ""),
        "배너2_축약": detected.get("배너2_축약", ""),
        "학교장": detected.get("학교장", ""),
        "scaffold_hwpx": scaffold_path.relative_to(SKILL_ROOT).as_posix(),
    }
    if logo_rel:
        profile["로고_파일"] = logo_rel
    if all_imgs:
        profile["BinData_이미지"] = all_imgs

    profile_path.parent.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[프로파일] {profile_path.relative_to(SKILL_ROOT)}")

    # 4. 자동 감지 결과 요약
    print(f"  · 학교명: {detected.get('학교명', '?')!r}")
    print(f"  · 슬로건: {detected.get('슬로건', '?')!r}")
    print(f"  · 전화: {detected.get('전화번호', '?')!r}")
    missing = [k for k in ("학교명", "슬로건", "전화번호") if not detected.get(k)]
    if missing:
        print(f"  · [주의] 미감지: {missing} → {profile_path.name} 직접 편집 권장")
    return True


def archive_existing_schools() -> int:
    """기존 등록된 모든 학교(profiles/*.json + templates/schools/*)를 삭제.
    references/에 있는 학교만 재등록되어 활성 상태가 됨.
    반환: 삭제된 프로파일 수.
    """
    profiles_dir = SKILL_ROOT / "profiles"
    schools_dir = SKILL_ROOT / "templates" / "schools"
    n = 0
    if profiles_dir.exists():
        for p in profiles_dir.glob("*.json"):
            if p.stem.startswith("_"):  # _template 등 보존
                continue
            p.unlink()
            n += 1
    if schools_dir.exists():
        import shutil as _sh
        for d in schools_dir.iterdir():
            if d.is_dir():
                _sh.rmtree(d)
    return n


def write_active_pointer(name: str) -> None:
    """profiles/_active.txt 에 마지막 등록 학교명 저장."""
    (SKILL_ROOT / "profiles" / "_active.txt").write_text(name + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(
        description="references/schools/ 의 HWPX 자동 등록 (사진 파일 불필요 — HWPX 단독으로 서식 갱신)"
    )
    ap.add_argument("--overwrite", action="store_true", default=True,
                    help="(기본 ON) 이미 등록된 학교도 매번 덮어써서 서식을 최신 HWPX로 갱신")
    ap.add_argument("--no-overwrite", dest="overwrite", action="store_false",
                    help="이미 등록된 학교는 건너뛰고 신규만 등록")
    ap.add_argument("--only", help="특정 파일명만 처리 (와일드카드 X, 정확한 파일명)")
    ap.add_argument("--keep-others", action="store_true",
                    help="기본은 references 외 기존 등록 학교 모두 제거. 이 옵션 시 보존.")
    args = ap.parse_args()

    if not REFS_DIR.exists():
        print(f"[오류] {REFS_DIR} 가 없습니다. 먼저 폴더를 만들고 HWPX를 넣어주세요.")
        sys.exit(1)

    candidates = sorted(REFS_DIR.glob("*.hwpx"))
    if args.only:
        candidates = [p for p in candidates if p.name == args.only]
    if not candidates:
        print(f"[안내] {REFS_DIR} 에 처리할 HWPX가 없습니다.")
        print("       본인 학교 가정통신문 HWPX 파일을 이 폴더에 복사 후 다시 실행하세요.")
        sys.exit(0)

    if not args.keep_others:
        cleared = archive_existing_schools()
        if cleared:
            print(f"[정리] 기존 등록 학교 {cleared}개 제거 (references 만 활성으로 새로 등록)")

    print(f"[발견] {len(candidates)}개 HWPX  (사진 파일 없이 HWPX만으로 서식 갱신됩니다)")
    last_name = None
    for p in candidates:
        if register_one(p, args.overwrite):
            # 학교명 (school_name_from 결과) 추적
            try:
                with ZipFile(p, "r") as z:
                    xml = z.read("Contents/section0.xml").decode("utf-8")
                last_name = school_name_from(p, auto_detect_source(xml))
            except Exception:
                pass

    if last_name:
        write_active_pointer(last_name)
        print(f"\n[활성] 기본 학교 = {last_name!r} (make_letter.py 에서 --school 생략 시 사용)")
    print(f"\n=== 다음 단계 ===")
    print(f"  python scripts/make_letter.py --output <경로> [옵션]   (학교명 생략 시 활성 학교 사용)")
    print(f"  또는 python scripts/make_letter.py --school <학교명> --output <경로> [옵션]")


if __name__ == "__main__":
    main()
