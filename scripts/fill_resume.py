#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fill_resume.py — 이력서/경력서 자동 기입 래퍼.

워크플로우:
  1) references/resume/templates/ 에 이력서 HWPX 드롭 (한글에서 {이름} 등 플레이스홀더 삽입)
  2) references/resume/profile.txt 에 key=value 로 인적사항 저장
  3) python scripts/fill_resume.py [--open]
      → 모든 템플릿을 profile.txt 값으로 채워 output/ 에 저장

기존 scripts/fill_form.py 의 플레이스홀더 모드를 재사용. 이 스크립트는 얇은 래퍼.

CLI:
  fill_resume.py                            # 기본: templates/ 전체 → output/
  fill_resume.py --template 이력서.hwpx      # 특정 템플릿만
  fill_resume.py --open                     # 완료 후 첫 결과 한글로 열기
  fill_resume.py --literal --map map.json   # 플레이스홀더 없는 이력서 (원문 치환)
"""
from __future__ import annotations
import sys, os, argparse, json, re, subprocess, tempfile
from datetime import date
from pathlib import Path
from zipfile import ZipFile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
RESUME_ROOT = SKILL_ROOT / "references" / "resume"
DEFAULT_PROFILE = RESUME_ROOT / "profile.txt"
DEFAULT_TEMPLATES = RESUME_ROOT / "templates"
DEFAULT_OUTPUT = RESUME_ROOT / "output"


def parse_profile(path: Path) -> dict[str, str]:
    """profile.txt → {키: 값}.

    규칙:
      · UTF-8 인코딩
      · 한 줄당 '키=값' (첫 '=' 로 split)
      · '#' 으로 시작하는 줄 무시
      · 빈 줄 무시
      · 키·값 양쪽 공백 자동 strip
    """
    data: dict[str, str] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            print(f"[경고] profile.txt:{lineno} '=' 없음 — 스킵: {line!r}")
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        data[key] = value
    return data


def find_placeholders(hwpx_path: Path) -> set[str]:
    """HWPX section0.xml 에서 {키} 형식 플레이스홀더 전체 추출."""
    with ZipFile(hwpx_path) as z:
        xml = z.read("Contents/section0.xml").decode("utf-8")
    # <hp:t>텍스트</hp:t> 안의 {키} 만 찾음 (XML 속성의 중괄호 제외)
    keys: set[str] = set()
    for m in re.finditer(r"<hp:t[^>]*>([^<]*)</hp:t>", xml):
        for km in re.finditer(r"\{([^{}]+)\}", m.group(1)):
            keys.add(km.group(1))
    return keys


def run_fill_form(template: Path, data: dict, output: Path, literal: bool) -> int:
    """fill_form.py 를 서브프로세스로 호출."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8",
                                      delete=False) as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        data_json = f.name
    try:
        cmd = [sys.executable, str(SCRIPT_DIR / "fill_form.py"),
               "--reference", str(template),
               "--data", data_json,
               "--output", str(output)]
        if literal:
            cmd.append("--literal")
        return subprocess.call(cmd)
    finally:
        try:
            os.unlink(data_json)
        except Exception:
            pass


def fill_one(template: Path, profile: dict, output_dir: Path,
             literal: bool, extra_map: dict | None) -> Path | None:
    """템플릿 1개 채우기. 결과 경로 반환 (실패 시 None)."""
    today = date.today().strftime("%Y%m%d")
    out_path = output_dir / f"{template.stem}_{today}.hwpx"
    output_dir.mkdir(parents=True, exist_ok=True)

    if literal:
        # 원문 직접 치환 — extra_map 만 사용 (profile 키는 의미 없음)
        data = extra_map or {}
    else:
        # 플레이스홀더 모드 — 템플릿의 {키} 추출 → profile 값 매핑
        needed = find_placeholders(template)
        print(f"\n[템플릿] {template.name}")
        print(f"  · 플레이스홀더 {len(needed)}개 발견: {sorted(needed)[:8]}{'...' if len(needed)>8 else ''}")
        data = {k: profile[k] for k in needed if k in profile}
        missing = needed - set(profile.keys())
        if missing:
            print(f"  · [경고] profile.txt 에 없는 키 {len(missing)}개: {sorted(missing)}")
            print(f"          → 결과에 {{키}} 그대로 남습니다. profile.txt 보완 후 재실행하세요.")
        if extra_map:
            data.update(extra_map)

    if not data and not literal:
        print(f"  · [스킵] 매칭된 키 없음")
        return None

    rc = run_fill_form(template, data, out_path, literal)
    if rc != 0:
        print(f"  · [실패] fill_form.py rc={rc}")
        return None
    print(f"  · [완료] {out_path}")
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(
        description="이력서/경력서 자동 기입 — templates/ 의 HWPX 를 profile.txt 로 채움",
    )
    ap.add_argument("--profile", type=Path, default=DEFAULT_PROFILE,
                    help=f"인적사항 txt (기본: {DEFAULT_PROFILE})")
    ap.add_argument("--template-dir", type=Path, default=DEFAULT_TEMPLATES,
                    help=f"템플릿 폴더 (기본: {DEFAULT_TEMPLATES})")
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT,
                    help=f"결과 폴더 (기본: {DEFAULT_OUTPUT})")
    ap.add_argument("--template", type=str, default=None,
                    help="특정 템플릿 파일명만 처리 (예: 이력서_기본.hwpx)")
    ap.add_argument("--literal", action="store_true",
                    help="플레이스홀더 없이 원문 텍스트 직접 치환 (--map 필수)")
    ap.add_argument("--map", dest="extra_map", type=Path, default=None,
                    help="추가 치환 맵 JSON — literal 모드에서 사용")
    ap.add_argument("--open", action="store_true",
                    help="완료 후 첫 결과 HWPX 한글로 자동 열기 (Windows)")
    args = ap.parse_args()

    # profile.txt
    if not args.profile.exists():
        raise SystemExit(
            f"[오류] profile.txt 없음: {args.profile}\n"
            f"       샘플은 {DEFAULT_PROFILE} 에 이미 있습니다. 값만 수정하세요."
        )
    profile = parse_profile(args.profile) if not args.literal else {}
    if not args.literal:
        print(f"[profile.txt] {len(profile)}개 키 로드: {args.profile.name}")

    # extra_map
    extra_map: dict | None = None
    if args.extra_map:
        if not args.extra_map.exists():
            raise SystemExit(f"[오류] --map 파일 없음: {args.extra_map}")
        extra_map = json.loads(args.extra_map.read_text(encoding="utf-8"))
        extra_map = {k: v for k, v in extra_map.items() if not k.startswith("_")}
        print(f"[추가 맵] {len(extra_map)}개 항목")

    # 템플릿 수집
    if not args.template_dir.exists():
        raise SystemExit(f"[오류] 템플릿 폴더 없음: {args.template_dir}")
    if args.template:
        tpl = args.template_dir / args.template
        if not tpl.exists():
            raise SystemExit(f"[오류] 템플릿 없음: {tpl}")
        templates = [tpl]
    else:
        templates = sorted(args.template_dir.glob("*.hwpx"))

    if not templates:
        raise SystemExit(
            f"[안내] {args.template_dir} 에 처리할 .hwpx 가 없습니다.\n"
            f"       이력서/경력서 HWPX 를 이 폴더에 넣고 다시 실행하세요."
        )

    print(f"[발견] 템플릿 {len(templates)}개")

    # 처리
    results: list[Path] = []
    for t in templates:
        r = fill_one(t, profile, args.output_dir, args.literal, extra_map)
        if r:
            results.append(r)

    if not results:
        raise SystemExit("\n[완료] 생성된 파일 없음")

    print(f"\n[완료] {len(results)}개 생성")
    for r in results:
        print(f"  · {r}")

    # 한글로 열기
    if args.open and results:
        print(f"\n[열기] {results[0]}")
        if sys.platform.startswith("win"):
            os.startfile(str(results[0]))


if __name__ == "__main__":
    main()
