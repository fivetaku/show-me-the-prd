#!/usr/bin/env python3
"""역PRD 모드 도우미 (show-me-the-prd) — 표준 라이브러리만 쓴다.

기존 레포에서 PRD를 뽑을 때 "코드로 확인되는 사실"과 "추정"을 기계적으로 가른다.

  facts   <레포> --out PRD/.reverse-draft/facts.json
          엔트리포인트·명령·라우트·데이터 구조·테스트를 찾아 사실표를 만든다.
          각 행: {"id": "FACT-###", "kind": "entry|command|route|model|test",
                  "claim": "...", "ref": "path:line"}
  lint    <초안 01_PRD.md> --facts facts.json
          본문 문장마다 [FACT-###] 인용 또는 [추정] 표시가 있는지, 인용한 FACT가
          사실표에 있는지, [추정] 문장이 가정 원장으로 갔는지 검사한다.
  sample  <초안 01_PRD.md> --facts facts.json --repo <레포> [-n 20] [--seed N]
          PRD의 FACT 인용을 무작위로 뽑아 실제 file:line과 대조한다.
  approve <초안 폴더> --dest <정식 PRD 폴더>
          초안 내용 sha256을 approval.json과 원장에 남기고 정식 위치로 복사한다.

레포는 읽기만 한다. 시크릿처럼 보이는 파일(.env, *.pem, *.key 등)은 읽지 않는다.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import random
import re
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".pytest_cache"}
SECRET_NAME = re.compile(r"(^\.env(\..*)?$|\.pem$|\.key$|^id_rsa|secrets?\.(json|ya?ml)$|\.enc$)", re.I)
TEXT_EXT = {".py", ".sh", ".bash", ".js", ".cjs", ".mjs", ".ts", ".tsx", ".jsx", ".json", ".md", ".go", ".rb", ".toml", ".yml", ".yaml", ""}
MAX_BYTES = 400_000


def iter_files(root: Path):
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in sorted(fns):
            p = Path(dp) / fn
            if SECRET_NAME.search(fn) or p.is_symlink():
                continue
            if p.suffix.lower() not in TEXT_EXT:
                continue
            try:
                if p.stat().st_size > MAX_BYTES:
                    continue
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            yield p.relative_to(root).as_posix(), text.splitlines()


def is_test_path(rel: str) -> bool:
    parts = rel.split("/")
    name = parts[-1]
    return (any(x in ("tests", "test", "__tests__", "spec") for x in parts[:-1])
            or name.startswith("test_") or re.search(r"(_test\.py|\.test\.[jt]sx?|\.spec\.[jt]sx?)$", name) is not None)


def frontmatter_field(lines, field):
    if not lines or lines[0].strip() != "---":
        return None
    for i, ln in enumerate(lines[1:40], start=2):
        if ln.strip() == "---":
            return None
        m = re.match(rf"^{field}:\s*(.+)$", ln)
        if m:
            return i, m.group(1).strip().strip('"')
    return None


def collect_facts(root: Path):
    rows = []

    def add(kind, claim, rel, line):
        rows.append({"kind": kind, "claim": claim, "ref": f"{rel}:{line}"})

    for rel, lines in iter_files(root):
        name = rel.split("/")[-1]
        test = is_test_path(rel)
        # --- entry: 플러그인/패키지 매니페스트, 명령·스킬 문서, 실행 파일
        if name in ("plugin.json", "package.json", "pyproject.toml"):
            for i, ln in enumerate(lines, 1):
                m = re.match(r'^(?: {0,2}|\t?)"?(name|version)"?\s*[:=]\s*"([^"]+)"', ln)  # 최상위 키만
                if m:
                    add("entry", f"{name}의 `{m.group(1)}` = `{m.group(2)}`", rel, i)
        if name == "package.json":
            in_scripts = False
            for i, ln in enumerate(lines, 1):
                if re.match(r'^\s*"scripts"\s*:', ln):
                    in_scripts = True
                    continue
                if in_scripts:
                    if re.match(r"^\s*}", ln):
                        in_scripts = False
                        continue
                    m = re.match(r'^\s*"([^"]+)"\s*:\s*"([^"]*)"', ln)
                    if m:
                        add("command", f"npm 스크립트 `{m.group(1)}`", rel, i)
        if rel.startswith("commands/") and name.endswith(".md"):
            add("entry", f"슬래시 명령 문서 `/{name[:-3]}`", rel, 1)
        if name == "SKILL.md":
            fm = frontmatter_field(lines, "name")
            if fm:
                add("entry", f"스킬 `{fm[1]}` 정의", rel, fm[0])
        if lines and lines[0].startswith("#!") and not test:
            add("entry", f"실행 파일 `{rel}` (shebang `{lines[0][2:].strip()}`)", rel, 1)
        # --- route: 라우팅 표·HTTP 라우트
        if name == "routing.json":
            for i, ln in enumerate(lines, 1):
                m = re.match(r'^\s*"skill"\s*:\s*"([^"]+)"', ln)
                if m:
                    add("route", f"라우팅 대상 스킬 `{m.group(1)}`", rel, i)
        for i, ln in enumerate(lines, 1):
            m = re.search(r'@\w+\.(get|post|put|delete|patch|route)\(\s*["\']([^"\']+)', ln) or \
                re.search(r'\b(?:app|router)\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)', ln)
            if m:
                add("route", f"HTTP `{m.group(1).upper()} {m.group(2)}`", rel, i)
        # --- command: 셸 case 하위 명령, argparse 옵션, Makefile 타깃
        if name.endswith((".sh", ".bash")) or (lines and lines[0].startswith("#!") and "sh" in lines[0]):
            in_dispatch = False
            for i, ln in enumerate(lines, 1):
                if re.match(r'^case\s+"?\$(cmd|1|\{1)', ln):
                    in_dispatch = True
                    continue
                if in_dispatch and re.match(r"^esac\b", ln):
                    in_dispatch = False
                if in_dispatch:
                    m = re.match(r"^  ([a-z][a-z0-9|_-]*)\)\s*$", ln)
                    if m and not test:
                        add("command", f"하위 명령 `{m.group(1)}`", rel, i)
        if name.endswith(".py"):
            for i, ln in enumerate(lines, 1):
                m = re.search(r'add_argument\(\s*["\'](-{1,2}[\w-]+)', ln)
                at = i
                if not m and re.search(r"add_argument\(\s*$", ln) and i < len(lines):
                    m = re.match(r'^\s*["\'](-{1,2}[\w-]+)', lines[i])  # 옵션 이름이 다음 줄
                    at = i + 1
                if m and not test:
                    add("command", f"CLI 옵션 `{m.group(1)}`", rel, at)
                m = re.match(r"^class\s+(\w+)\b", ln)
                if m and not test:
                    deco = i >= 2 and lines[i - 2].strip().startswith("@dataclass")
                    add("model", f"{'dataclass' if deco else '클래스'} `{m.group(1)}`", rel, i)
                    if deco:  # dataclass 필드 = 데이터 구조의 열
                        for j in range(i, min(i + 40, len(lines))):
                            f = re.match(r"^    (\w+):\s*([^=]+?)(?:\s*=.*)?$", lines[j])
                            if f:
                                add("model", f"`{m.group(1)}` 필드 `{f.group(1)}` ({f.group(2).strip()})", rel, j + 1)
                            elif lines[j].strip() and not lines[j].startswith("    "):
                                break
                m = re.match(r"^\s*def\s+(test_\w+)", ln)
                if m and test:
                    add("test", f"테스트 함수 `{m.group(1)}`", rel, i)
        if name == "Makefile":
            for i, ln in enumerate(lines, 1):
                m = re.match(r"^([a-zA-Z][\w-]*):", ln)
                if m:
                    add("command", f"make 타깃 `{m.group(1)}`", rel, i)
        for i, ln in enumerate(lines, 1):
            m = re.search(r"CREATE TABLE\s+(?:IF NOT EXISTS\s+)?[`\"]?(\w+)", ln, re.I)
            if m:
                add("model", f"테이블 `{m.group(1)}`", rel, i)
            if name.endswith((".ts", ".tsx")):
                m = re.match(r"^export\s+(?:interface|type)\s+(\w+)", ln)
                if m:
                    add("model", f"타입 `{m.group(1)}`", rel, i)
        # --- test: 테스트 파일과 그 안의 구획
        if test:
            add("test", f"테스트 파일 `{rel}`", rel, 1)
            for i, ln in enumerate(lines, 1):
                m = re.match(r'^echo\s+"#\s*(\d+\.\s*[^"]+)"', ln) or re.match(r"^\s*(?:it|test|describe)\(\s*['\"]([^'\"]+)", ln)
                if m:
                    add("test", f"테스트 구획 `{m.group(1).strip()}`", rel, i)
    for n, r in enumerate(rows, 1):
        r["id"] = f"FACT-{n:03d}"
    return [{"id": r["id"], "kind": r["kind"], "claim": r["claim"], "ref": r["ref"]} for r in rows]


def anchor(claim: str):
    m = re.search(r"`([^`]+)`", claim)
    return m.group(1) if m else None


GENERIC = {"bin", "usr", "env", "the", "and"}


def sentence_uses(fact: dict, sentence: str) -> bool:
    """PRD 문장이 인용한 사실의 핵심 낱말(백틱 안, 영문 3자·한글 2자 이상)을 하나라도 말하는가 — 엉뚱한 인용 방지."""
    words = set()
    for chunk in re.findall(r"`([^`]+)`", fact["claim"]):
        if chunk in sentence:
            return True
        words.update(w for w in re.findall(r"[\w.-]{3,}|[가-힣]{2,}", chunk.lstrip("/")) if w.lower() not in GENERIC)
        if chunk.lstrip("/") and len(chunk.lstrip("/")) < 3:
            words.add(chunk.lstrip("/"))
    words.add(Path(fact["ref"].rpartition(":")[0]).name)
    return any(w in sentence for w in words)


def check_fact(repo: Path, fact: dict) -> tuple[bool, str]:
    """사실표 행의 ref가 실제로 그 주장을 담는지 대조한다."""
    path, _, line = fact["ref"].rpartition(":")
    p = repo / path
    if not p.is_file() or not line.isdigit():
        return False, "파일 없음"
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    n = int(line)
    if not 1 <= n <= len(lines):
        return False, f"줄 범위 밖({len(lines)}줄)"
    text = lines[n - 1]
    if anchor(fact["claim"]) is None:
        return False, "주장에 대조할 값(백틱) 없음 — 사실표 행 형식 오류"
    c, seen = fact["claim"], text.strip()[:160]
    # 사실 종류마다 "그 줄이 바로 그 선언인가"를 모양으로 대조한다(근처 줄의 우연한 부분 일치 방지).
    shapes = [
        (r"^슬래시 명령 문서 `/(.+)`$", lambda v: n == 1 and Path(path).stem == v),
        (r"^실행 파일 `(.+?)`", lambda v: n == 1 and text.startswith("#!") and path == v),
        (r"^테스트 파일 `(.+)`$", lambda v: n == 1 and path == v),
        (r"^테스트 구획 `(\d+)\.", lambda v: re.match(rf'^echo\s+"#\s*{v}\.', text) is not None),
        (r"^테스트 구획 `(.+)`$", lambda v: re.match(r"^\s*(it|test|describe)\(", text) is not None and v in text),
        (r"^테스트 함수 `(.+)`$", lambda v: re.match(rf"^\s*def\s+{re.escape(v)}\b", text) is not None),
        (r"^하위 명령 `(.+)`$", lambda v: re.match(rf"^\s*{re.escape(v)}\)\s*$", text) is not None),
        (r"^CLI 옵션 `(.+)`$", lambda v: re.search(rf"[\"']{re.escape(v)}[\"']", text) is not None),
        (r"^스킬 `(.+)` 정의$", lambda v: re.match(rf"^name:\s*\"?{re.escape(v)}\"?\s*$", text) is not None),
        (r"^라우팅 대상 스킬 `(.+)`$", lambda v: re.search(rf'"skill"\s*:\s*"{re.escape(v)}"', text) is not None),
        (r"^npm 스크립트 `(.+)`$", lambda v: re.match(rf'^\s*"{re.escape(v)}"\s*:', text) is not None),
        (r"^make 타깃 `(.+)`$", lambda v: re.match(rf"^{re.escape(v)}:", text) is not None),
        (r"^(?:dataclass|클래스) `(.+)`$", lambda v: re.match(rf"^class\s+{re.escape(v)}\b", text) is not None),
        (r"^`.+` 필드 `(.+?)`", lambda v: re.match(rf"^\s+{re.escape(v)}\s*:", text) is not None),
        (r"^타입 `(.+)`$", lambda v: re.match(rf"^export\s+(interface|type)\s+{re.escape(v)}\b", text) is not None),
        (r"^테이블 `(.+)`$", lambda v: re.search(rf"CREATE TABLE\s+(IF NOT EXISTS\s+)?[`\"]?{re.escape(v)}\b", text, re.I) is not None),
        (r"^HTTP `\w+ (.+)`$", lambda v: v in text),
    ]
    m = re.match(r"^\S+의 `(name|version)` = `(.+)`$", c)
    if m:
        return re.match(rf'^\s*"?{m.group(1)}"?\s*[:=]\s*"{re.escape(m.group(2))}"', text) is not None, seen
    for pat, ok in shapes:
        m = re.match(pat, c)
        if m:
            return ok(m.group(1)), seen
    # 손으로 덧붙인 행 등 모양이 정해지지 않은 주장: 백틱 값이 그 줄에 모두 있어야 한다.
    tokens = [t.split(" ")[0] for t in re.findall(r"`([^`]+)`", c)]
    return all(t in text for t in tokens), seen


FACT_REF = re.compile(r"\[(FACT-\d{3})\]")
EST = "[추정]"
SKIP_SECTIONS = ("가정 원장", "미결 질문", "사실표", "출처", "승인 기록")


def prd_sentences(md: str):
    """본문에서 판정 대상 문장(줄)을 낸다: 제목·표·코드·빈 줄·원장 절은 뺀다."""
    out, section, in_code = [], "", False
    for i, ln in enumerate(md.splitlines(), 1):
        s = ln.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s:
            continue
        if s.startswith("#"):
            section = s.lstrip("#").strip()
            continue
        if any(k in section for k in SKIP_SECTIONS):
            continue
        if s.startswith("|") or s.startswith(">") or s.startswith("<!--") or s == "---":
            continue
        out.append((i, section, s))
    return out


def ledger_text(md: str) -> str:
    m = re.search(r"^## 가정 원장\s*$([\s\S]*?)(?=^## |\Z)", md, re.M)
    return m.group(1) if m else ""


def cmd_facts(a):
    repo = Path(a.repo).resolve()
    facts = collect_facts(repo)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    kinds = {}
    for f in facts:
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    print(json.dumps({"repo": str(repo), "facts": len(facts), "by_kind": kinds, "out": str(out)}, ensure_ascii=False))
    return 0


def cmd_lint(a):
    md = Path(a.prd).read_text(encoding="utf-8")
    facts = {f["id"] for f in json.loads(Path(a.facts).read_text(encoding="utf-8"))}
    ledger = ledger_text(md)
    unmarked, bad_ref, est_not_in_ledger, cited, est = [], [], [], 0, 0
    for i, sec, s in prd_sentences(md):
        refs = FACT_REF.findall(s)
        cited += len(refs)
        for r in refs:
            if r not in facts:
                bad_ref.append({"line": i, "ref": r})
        if EST in s:
            est += 1
            ids = re.findall(r"\bA-\d{2,}\b", s)
            if not ids or not all(re.search(rf"\|\s*{x}\s*\|", ledger) for x in ids):
                est_not_in_ledger.append({"line": i, "text": s[:120]})
        if not refs and EST not in s:
            unmarked.append({"line": i, "section": sec, "text": s[:120]})
    res = {"sentences": len(prd_sentences(md)), "fact_citations": cited, "estimates": est,
           "estimate_unmarked": len(unmarked), "unmarked": unmarked,
           "bad_fact_refs": bad_ref, "estimate_not_in_ledger": est_not_in_ledger,
           "ok": not unmarked and not bad_ref and not est_not_in_ledger}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def cmd_sample(a):
    md = Path(a.prd).read_text(encoding="utf-8")
    facts = {f["id"]: f for f in json.loads(Path(a.facts).read_text(encoding="utf-8"))}
    cites = [(i, s, r) for i, _, s in prd_sentences(md) for r in FACT_REF.findall(s)]
    rng = random.Random(a.seed)
    picked = rng.sample(cites, min(a.n, len(cites)))
    rows = []
    for i, s, r in picked:
        f = facts.get(r)
        if f is None:
            rows.append({"prd_line": i, "fact": r, "match": False, "why": "사실표에 없음"})
            continue
        ok, seen = check_fact(Path(a.repo), f)
        tok = anchor(f["claim"])
        # PRD 문장이 인용한 사실의 핵심 토큰을 실제로 말하는지(엉뚱한 인용 방지)
        said = sentence_uses(f, s)
        rows.append({"prd_line": i, "prd_text": s[:160], "fact": r, "claim": f["claim"], "ref": f["ref"],
                     "line_seen": seen, "ref_holds": ok, "sentence_uses_fact": said, "match": ok and said})
    res = {"sample": len(rows), "matched": sum(r["match"] for r in rows), "seed": a.seed,
           "population": len(cites), "rows": rows}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def draft_sha256(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name != "approval.json":
            h.update(p.relative_to(folder).as_posix().encode() + b"\0")
            h.update(p.read_bytes() + b"\0")
    return h.hexdigest()


def cmd_approve(a):
    draft, dest = Path(a.draft), Path(a.dest)
    digest = draft_sha256(draft)
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    rec = {"draft_sha256": digest, "approved_at": now}
    (draft / "approval.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dest.mkdir(parents=True, exist_ok=True)
    for p in sorted(draft.glob("*.md")):
        shutil.copy2(p, dest / p.name)
    prd = dest / "01_PRD.md"
    if prd.exists():
        md = prd.read_text(encoding="utf-8")
        vals = {"#": "A-R0", "가정": f"역PRD 초안을 사용자가 승인함 (초안 sha256 `{digest}`)", "등급": "non-blocking",
                "근거": "`.reverse-draft/approval.json`", "영향 문서": "전체", "카드 선정": "승인 기록",
                "확인 방법": "sha256 재계산 대조", "상태": f"확인됨({now})"}
        hm = re.search(r"^## 가정 원장\s*$[\s\S]*?^(\|\s*#\s*\|.*)\n(\|[-| ]+\|)\s*$", md, re.M)
        if hm:  # 표 머리의 열 순서대로 채운다(짧은 경로·5종 표 열 수가 다름)
            cols = [c.strip() for c in hm.group(1).strip().strip("|").split("|")]
            row = "| " + " | ".join(vals.get(c, "-") for c in cols) + " |"
            md = md[:hm.end(2)] + "\n" + row + md[hm.end(2):]
        else:
            cols = list(vals)
            md += ("\n## 가정 원장\n\n| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n| "
                   + " | ".join(vals[c] for c in cols) + " |\n")
        prd.write_text(md, encoding="utf-8")
    print(json.dumps({**rec, "dest": str(dest)}, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("facts"); p.add_argument("repo"); p.add_argument("--out", required=True); p.set_defaults(fn=cmd_facts)
    p = sub.add_parser("lint"); p.add_argument("prd"); p.add_argument("--facts", required=True); p.set_defaults(fn=cmd_lint)
    p = sub.add_parser("sample"); p.add_argument("prd"); p.add_argument("--facts", required=True); p.add_argument("--repo", required=True)
    p.add_argument("-n", type=int, default=20); p.add_argument("--seed", type=int, default=20261204); p.set_defaults(fn=cmd_sample)
    p = sub.add_parser("approve"); p.add_argument("draft"); p.add_argument("--dest", required=True); p.set_defaults(fn=cmd_approve)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # 윈도우의 파이프 기본 글자 방식(cp949·cp1252)은 ✓·—·이모지나 한글에서 멈춘다
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
