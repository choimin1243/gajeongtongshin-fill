#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_smart_replace.py — Smart Text Replace 결과를 3-에이전트로 교차 검증.

3개 독립 검증자:
  Agent-Structure     (구조): ZIP/XML 무결성 + section0.xml 만 변경됐는지
  Agent-Preservation  (보존): replace.json 에 없는 모든 원본 hp:t 가 결과에 그대로 있는지
  Agent-Replacement   (치환): replace.json 의 value 가 결과 hp:t 에 존재하는지

CLI:
  python verify_smart_replace.py \
      --original 학교.hwpx --result 결과.hwpx \
      --replace-map replace.json --report verify_report.json

각 Agent 는 pass/fail + 상세 차이점을 리포트. 하나라도 FAIL 이면 종료코드 1.
"""
from __future__ import annotations
import sys, os, argparse, json, subprocess, tempfile
from pathlib import Path
from zipfile import ZipFile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent


def load_hp_texts(hwpx: Path) -> list[dict]:
    """analyze_template.py --dump-texts 를 서브프로세스 호출해 hp:t 리스트 로드."""
    with tempfile.NamedTemporaryFile("r", suffix=".json", encoding="utf-8",
                                      delete=False) as f:
        tmp = f.name
    try:
        cmd = [sys.executable, str(SCRIPT_DIR / "analyze_template.py"),
               str(hwpx), "--dump-texts", tmp]
        subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(tmp, encoding="utf-8") as f:
            return json.load(f)
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


# ────────────────────────────────────────────────
# Agent 1 — Structure
# ────────────────────────────────────────────────
def agent_structure(original: Path, result: Path) -> dict:
    """ZIP/XML 무결성 + 엔트리 차이 검증."""
    report: dict = {"name": "Agent-Structure", "checks": []}
    # (1) validate.py
    vp = SCRIPT_DIR / "validate.py"
    rc = subprocess.call([sys.executable, str(vp), str(result)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    valid_ok = (rc == 0)
    report["checks"].append({
        "check": "validate.py PASS",
        "pass": valid_ok,
        "detail": f"return code={rc}",
    })
    # (2) ZIP 엔트리 diff — section0.xml 만 변경돼야 함
    with ZipFile(original) as zo, ZipFile(result) as zr:
        oset = {n: (zo.getinfo(n).file_size, zo.getinfo(n).CRC) for n in zo.namelist()}
        rset = {n: (zr.getinfo(n).file_size, zr.getinfo(n).CRC) for n in zr.namelist()}
    only_o = sorted(set(oset) - set(rset))
    only_r = sorted(set(rset) - set(oset))
    changed = sorted(n for n in set(oset) & set(rset) if oset[n] != rset[n])
    entries_ok = (not only_o) and (not only_r) and changed == ["Contents/section0.xml"]
    report["checks"].append({
        "check": "엔트리 diff = ['Contents/section0.xml'] 만",
        "pass": entries_ok,
        "detail": {
            "only_in_original": only_o,
            "only_in_result": only_r,
            "size_or_crc_changed": changed,
        },
    })
    report["pass"] = all(c["pass"] for c in report["checks"])
    return report


# ────────────────────────────────────────────────
# Agent 2 — Preservation
# ────────────────────────────────────────────────
def agent_preservation(original: Path, result: Path, replace_map: dict) -> dict:
    """replace.json 에 없는 원본 텍스트가 결과에 모두 보존됐는지."""
    report: dict = {"name": "Agent-Preservation", "checks": []}
    orig = load_hp_texts(original)
    res = load_hp_texts(result)
    orig_texts = [x["text"] for x in orig]
    res_texts = [x["text"] for x in res]
    replace_keys = set(replace_map.keys())

    # 각 원본 hp:t 중 replace 대상이 아닌 것은 결과에도 그대로 있어야 함
    must_preserve = [t for t in orig_texts if t and t not in replace_keys]
    preserved = [t for t in must_preserve if t in res_texts]
    missing = [t for t in must_preserve if t not in res_texts]

    report["checks"].append({
        "check": "보존 대상 전체 유지",
        "pass": len(missing) == 0,
        "detail": {
            "total_must_preserve": len(must_preserve),
            "preserved": len(preserved),
            "missing_count": len(missing),
            "missing_samples": missing[:5],
        },
    })
    report["pass"] = all(c["pass"] for c in report["checks"])
    return report


# ────────────────────────────────────────────────
# Agent 3 — Replacement
# ────────────────────────────────────────────────
def agent_replacement(original: Path, result: Path, replace_map: dict) -> dict:
    """replace_map 의 value 가 결과에 존재하고, key 는 사라졌는지."""
    report: dict = {"name": "Agent-Replacement", "checks": []}
    res = load_hp_texts(result)
    res_text_concat = "\n".join(x["text"] for x in res)

    missing_new: list[str] = []
    leftover_old: list[str] = []
    for src, dst in replace_map.items():
        if src.startswith("_"):  # 주석 키 스킵
            continue
        if dst and dst not in res_text_concat:
            missing_new.append(f"{src[:30]}... → {dst[:40]}...")
        # src 텍스트가 결과에 남아있으면(= 치환 안됨) 문제
        if src in res_text_concat:
            leftover_old.append(src[:60])

    report["checks"].append({
        "check": "새 텍스트(value) 모두 적용됨",
        "pass": len(missing_new) == 0,
        "detail": {"missing_new_count": len(missing_new), "samples": missing_new[:5]},
    })
    report["checks"].append({
        "check": "원본 텍스트(key) 모두 제거됨",
        "pass": len(leftover_old) == 0,
        "detail": {"leftover_old_count": len(leftover_old), "samples": leftover_old[:5]},
    })
    report["pass"] = all(c["pass"] for c in report["checks"])
    return report


# ────────────────────────────────────────────────
# Orchestrator
# ────────────────────────────────────────────────
def main() -> None:
    ap = argparse.ArgumentParser(description="Smart Text Replace 결과 3-에이전트 검증")
    ap.add_argument("--original", type=Path, required=True, help="원본 scaffold HWPX")
    ap.add_argument("--result", type=Path, required=True, help="치환 결과 HWPX")
    ap.add_argument("--replace-map", type=Path, required=True, help="적용한 replace.json")
    ap.add_argument("--report", type=Path, default=None, help="리포트 JSON 저장 경로")
    args = ap.parse_args()

    for p, label in [(args.original, "original"), (args.result, "result"),
                      (args.replace_map, "replace_map")]:
        if not p.exists():
            raise SystemExit(f"[오류] {label} 없음: {p}")

    with open(args.replace_map, encoding="utf-8") as f:
        replace_map = {k: v for k, v in json.load(f).items() if not k.startswith("_")}

    print(f"[검증 대상] original={args.original.name}  result={args.result.name}")
    print(f"[치환 맵] {len(replace_map)}개 항목")

    r1 = agent_structure(args.original, args.result)
    r2 = agent_preservation(args.original, args.result, replace_map)
    r3 = agent_replacement(args.original, args.result, replace_map)

    all_pass = r1["pass"] and r2["pass"] and r3["pass"]
    print("\n" + "=" * 60)
    for r in (r1, r2, r3):
        tag = "PASS" if r["pass"] else "FAIL"
        print(f"[{tag}] {r['name']}")
        for c in r["checks"]:
            mark = "✓" if c["pass"] else "✗"
            print(f"   {mark} {c['check']}")
            if not c["pass"]:
                print(f"      detail: {c['detail']}")
    print("=" * 60)
    print(f"\n[최종] {'ALL PASS' if all_pass else 'FAIL'}")

    if args.report:
        summary = {
            "all_pass": all_pass,
            "original": str(args.original),
            "result": str(args.result),
            "replace_map_size": len(replace_map),
            "agents": [r1, r2, r3],
        }
        args.report.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                encoding="utf-8")
        print(f"[리포트] {args.report}")

    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
