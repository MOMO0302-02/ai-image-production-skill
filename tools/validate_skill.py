#!/usr/bin/env python3
"""Zero-dependency validator for ai-image-production (SSOT delegated to scripts/image_qa_kit.py)."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
KIT_PATH = REPO_ROOT / "skill" / "ai-image-production" / "scripts" / "image_qa_kit.py"


def _load_qa_kit(repo_root: Path = REPO_ROOT) -> Any:
    kit_path = repo_root / "skill" / "ai-image-production" / "scripts" / "image_qa_kit.py"
    if not kit_path.exists():
        kit_path = KIT_PATH
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_name = f"image_qa_kit_{abs(hash(str(kit_path.resolve())))}"
        spec = importlib.util.spec_from_file_location(mod_name, kit_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load image_qa_kit from {kit_path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


image_qa_kit = _load_qa_kit()

ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "allowed-tools",
    "metadata",
    "compatibility",
}
ALLOWED_TRIGGER_CATEGORIES = {"positive", "negative", "cross_boundary", "regression"}
ALLOWED_TRIGGER_ROUTES = {
    "ai-image-production",
    "ai-video-production",
    "private-ops",
    "both_private_video",
    "none",
}
EXCLUSION_CLAUSE_RE = re.compile(r"\b(?:do\s+not\s+use|exclude|not\s+for)\b|不适用|严禁用于", re.IGNORECASE)
FENCED_CODE_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
SECRET_PATTERN = re.compile(
    r"(?:"
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"
    r"|sk_[A-Za-z0-9]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|AIza[0-9A-Za-z_-]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"
    r")"
)
HOST_PATH_PATTERN = re.compile(
    r"(?:"
    r"[A-Za-z]:[\\/](?:Users|Workspace|Toolbox|Infra|Desktop|Documents|Windows|Program Files)[\\/]"
    r"|(?<![A-Za-z0-9_:/])/(?:Users|home)/[A-Za-z0-9._-]+/"
    r")",
    re.IGNORECASE,
)


def _mask(val: str) -> str:
    return "***" if len(val) <= 6 else f"{val[:4]}***{val[-2:]}"


def _is_strict_int(val: object) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def load_json_strict(text: str) -> Any:
    return image_qa_kit.load_json_strict(text)


def load_local_blocklist(repo_root: Path) -> re.Pattern[str] | None:
    """Optionally load private terms from gitignored .local-blocklist.txt (never committed in public repo)."""
    bl = repo_root / ".local-blocklist.txt"
    if not bl.exists():
        return None
    terms = [ln.strip() for ln in bl.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    return re.compile("(" + "|".join(re.escape(t) for t in terms) + ")", re.IGNORECASE) if terms else None


def parse_simple_frontmatter(text: str) -> dict[str, Any]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, re.DOTALL)
    if not match:
        raise ValueError("Missing or malformed YAML frontmatter delimiters (--- ... ---).")
    lines = match.group(1).splitlines()
    data: dict[str, Any] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not kv:
            raise ValueError(f"Unrecognized frontmatter line: {line!r}")
        key, val = kv.group(1), kv.group(2).strip()
        if key in data:
            raise ValueError(f"Duplicate frontmatter key: {key!r}")
        if val in (">-", ">", "|-", "|"):
            fold = val.startswith(">")
            block: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith(("  ", "\t")) or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            data[key] = (" ".join(b for b in block if b) if fold else "\n".join(block)).strip()
            continue
        if val == "":
            nested: dict[str, str] = {}
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip() or nxt.lstrip().startswith("#"):
                    i += 1
                    continue
                if not nxt.startswith(("  ", "\t")):
                    break
                nkv = re.match(r"^[ \t]+([A-Za-z0-9_.-]+):\s*(.*)$", nxt)
                if not nkv:
                    raise ValueError(f"Unrecognized nested frontmatter line under {key!r}: {nxt!r}")
                nk, nv = nkv.group(1), nkv.group(2).strip().strip('"').strip("'")
                nested[nk] = nv
                i += 1
            data[key] = nested if nested else ""
            continue
        data[key] = val.strip('"').strip("'")
        i += 1
    return data


def _validate_evals(obj: object, errors: list[str]) -> None:
    if not isinstance(obj, dict):
        errors.append("evals/evals.json root must be an object.")
        return
    entries = obj.get("evals")
    if not isinstance(entries, list) or len(entries) < 6:
        errors.append("evals/evals.json must contain at least 6 scenarios.")
        return
    seen: set[int] = set()
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            errors.append(f"evals/evals.json evals[{idx}] must be an object.")
            continue
        eid = item.get("id")
        if not _is_strict_int(eid) or eid in seen:
            errors.append(f"evals/evals.json invalid or duplicate id at index {idx}: {eid!r}.")
        else:
            seen.add(eid)
        for field in ("name", "prompt"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                errors.append(f"evals/evals.json evals[{idx}].{field} must be non-empty.")
        exps = item.get("expectations")
        if not isinstance(exps, list) or len(exps) < 5 or not all(isinstance(x, str) and len(x.strip()) >= 15 for x in exps):
            errors.append(f"evals/evals.json evals[{idx}].expectations must contain >= 5 substantive strings.")


def _validate_trigger_suite(obj: object, errors: list[str]) -> None:
    if not isinstance(obj, list) or len(obj) < 16:
        errors.append("evals/trigger_suite.json must be a JSON array with >= 16 cases.")
        return
    seen_ids: set[str] = set()
    seen_cats: dict[str, int] = {}
    for idx, item in enumerate(obj):
        if not isinstance(item, dict):
            errors.append(f"evals/trigger_suite.json[{idx}] must be an object.")
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"evals/trigger_suite.json[{idx}].id must be non-empty.")
        elif cid in seen_ids:
            errors.append(f"evals/trigger_suite.json duplicate id: {cid!r}.")
        else:
            seen_ids.add(cid)
        cat = item.get("category")
        if cat not in ALLOWED_TRIGGER_CATEGORIES:
            errors.append(f"evals/trigger_suite.json[{idx}].category invalid: {cat!r}.")
        else:
            seen_cats[cat] = seen_cats.get(cat, 0) + 1
        route = item.get("expected_route")
        if route not in ALLOWED_TRIGGER_ROUTES:
            errors.append(f"evals/trigger_suite.json[{idx}].expected_route invalid: {route!r}.")
        if not isinstance(item.get("prompt"), str) or not item["prompt"].strip():
            errors.append(f"evals/trigger_suite.json[{idx}].prompt must be non-empty.")
        for lk in ("must_include_concepts", "must_avoid"):
            lv = item.get(lk)
            if not isinstance(lv, list) or not lv or not all(isinstance(x, str) and x.strip() for x in lv):
                errors.append(f"evals/trigger_suite.json[{idx}].{lk} must be a non-empty list of non-empty strings.")
    missing_cats = ALLOWED_TRIGGER_CATEGORIES - set(seen_cats.keys())
    if missing_cats:
        errors.append(f"evals/trigger_suite.json missing categories: {sorted(missing_cats)}.")
    if seen_cats.get("negative", 0) < 2:
        errors.append(f"evals/trigger_suite.json must contain >= 2 negative cases (got {seen_cats.get('negative', 0)}).")
    pos_img_hits = sum(
        1 for it in obj if isinstance(it, dict) and it.get("category") == "positive" and it.get("expected_route") == "ai-image-production"
    )
    if pos_img_hits < 2:
        errors.append(f"evals/trigger_suite.json must contain >= 2 positive ai-image-production cases (got {pos_img_hits}).")
    neg_none_hits = sum(
        1 for it in obj if isinstance(it, dict) and it.get("category") == "negative" and it.get("expected_route") == "none"
    )
    if neg_none_hits < 1:
        errors.append("evals/trigger_suite.json must contain >= 1 negative 'none' case.")
    non_none_routes = {it.get("expected_route") for it in obj if isinstance(it, dict) and it.get("expected_route") != "none"}
    if not {"ai-image-production", "ai-video-production"}.issubset(non_none_routes):
        errors.append("evals/trigger_suite.json must exercise both ai-image-production and ai-video-production routes.")


def _validate_image_suite(obj: object, errors: list[str], label: str = "image_suite.template.json", *, repo_root: Path = REPO_ROOT) -> None:
    """Delegate contract validation to the target repo's scripts/image_qa_kit.py (SSOT)."""
    kit = image_qa_kit if repo_root.resolve() == REPO_ROOT.resolve() else _load_qa_kit(repo_root)
    res = kit.analyze_image_suite(obj, label=label)
    errors.extend(res["errors"])


def validate_repo(repo_root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    skill_dir = repo_root / "skill" / "ai-image-production"
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return [f"Missing SKILL.md at {skill_md}"], warnings

    raw = skill_md.read_text(encoding="utf-8")
    lines = raw.splitlines()
    if len(lines) > 500:
        errors.append(f"SKILL.md exceeds hard 500-line limit ({len(lines)} lines).")
    elif len(lines) > 80:
        warnings.append(f"SKILL.md is {len(lines)} lines (recommended <= 80).")
    if len(raw) > 4200:
        warnings.append(f"SKILL.md is {len(raw)} chars (recommended <= 4200 for lean context).")

    try:
        fm = parse_simple_frontmatter(raw)
    except ValueError as exc:
        errors.append(f"SKILL.md frontmatter error: {exc}")
        fm = {}

    unexpected = set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS
    if unexpected:
        errors.append(f"Unexpected frontmatter keys: {sorted(unexpected)}")
    name = str(fm.get("name", "")).strip()
    if name != skill_dir.name:
        errors.append(f"Skill name {name!r} does not match directory name {skill_dir.name!r}.")
    desc = str(fm.get("description", "")).strip()
    if not desc:
        errors.append("Missing required frontmatter field: 'description'.")
    else:
        if "<" in desc or ">" in desc:
            errors.append("Frontmatter 'description' must not contain '<' or '>'.")
        if len(desc) > 1024:
            errors.append(f"Frontmatter 'description' too long ({len(desc)} > 1024 chars).")
        if not EXCLUSION_CLAUSE_RE.search(desc):
            errors.append("Frontmatter 'description' must include an explicit exclusion boundary (e.g. 'Do NOT use for ...').")

    link_re = re.compile(r"\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
    skill_resolved = skill_dir.resolve()
    for md_file in sorted(skill_dir.rglob("*.md")):
        no_code = FENCED_CODE_BLOCK_RE.sub("", md_file.read_text(encoding="utf-8"))
        for target in link_re.findall(no_code):
            if target.startswith("file://"):
                errors.append(f"Forbidden file:// link in {md_file.relative_to(repo_root)}: {target}")
                continue
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = target.split("#", 1)[0].strip()
            if not clean:
                continue
            cand = md_file.parent / clean
            if os.path.islink(cand):
                errors.append(f"Symlink target forbidden in {md_file.relative_to(repo_root)}: {target}")
                continue
            resolved = cand.resolve()
            if not resolved.is_relative_to(skill_resolved):
                errors.append(f"Relative link escapes skill root in {md_file.relative_to(repo_root)}: {target}")
            elif not resolved.exists():
                errors.append(f"Broken relative link in {md_file.relative_to(repo_root)}: {target}")

    json_targets: list[Path] = sorted((skill_dir / "assets").rglob("*.json"))
    parsed: dict[str, Any] = {}
    for jf in json_targets:
        try:
            parsed[jf.name] = load_json_strict(jf.read_text(encoding="utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON in {jf.relative_to(repo_root)}: {exc}")

    if "image_suite.template.json" not in parsed:
        errors.append("Missing required template: image_suite.template.json.")
    else:
        _validate_image_suite(parsed["image_suite.template.json"], errors, repo_root=repo_root)

    evals_path = repo_root / "evals" / "evals.json"
    if not evals_path.exists():
        errors.append("Missing evals/evals.json.")
    else:
        try:
            _validate_evals(load_json_strict(evals_path.read_text(encoding="utf-8")), errors)
        except (ValueError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON in evals/evals.json: {exc}")

    trig_path = repo_root / "evals" / "trigger_suite.json"
    if not trig_path.exists():
        errors.append("Missing evals/trigger_suite.json.")
    else:
        try:
            _validate_trigger_suite(load_json_strict(trig_path.read_text(encoding="utf-8")), errors)
        except (ValueError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON in evals/trigger_suite.json: {exc}")

    local_bl = load_local_blocklist(repo_root)
    scan_roots = [skill_dir]
    evals_dir = repo_root / "evals"
    if evals_dir.exists():
        scan_roots.append(evals_dir)
    for root_dir in scan_roots:
        for f in sorted(root_dir.rglob("*")):
            if not f.is_file() or "__pycache__" in f.parts or f.suffix in (".pyc", ".pyo", ".tmp") or f.name in (".DS_Store", "Thumbs.db"):
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            rel = f.relative_to(repo_root)
            for m in SECRET_PATTERN.finditer(text):
                errors.append(f"Potential plaintext secret '{_mask(m.group(0))}' in {rel}")
            for m in HOST_PATH_PATTERN.finditer(text):
                errors.append(f"Potential host path '{m.group(0)}' in {rel}")
            if local_bl is not None:
                for m in local_bl.finditer(text):
                    errors.append(f"Blocked private term '{_mask(m.group(0))}' in {rel}")

    if (skill_dir / "evals").exists():
        errors.append("Distributable skill/ai-image-production/ must NOT contain an evals/ directory.")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ai-image-production repo or standalone image_suite.json.")
    parser.add_argument("--suite", default=None, help="Validate a standalone image_suite.json file.")
    args = parser.parse_args()

    if args.suite:
        fp = Path(args.suite)
        if not fp.exists():
            print(f"[FAIL] suite file not found: {fp}")
            return 1
        try:
            obj = load_json_strict(fp.read_text(encoding="utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"[FAIL] Invalid JSON in {fp}: {exc}")
            return 1
        res = image_qa_kit.analyze_image_suite(obj, label=fp.name)
        if not res["valid"]:
            for e in res["errors"]:
                print(f"  [FAIL] {e}")
            return 1
        print(f"SUITE VALIDATION PASSED: 0 errors ({fp.name}).")
        return 0

    errors, warnings = validate_repo(REPO_ROOT)
    skill_dir = REPO_ROOT / "skill" / "ai-image-production"
    skill_md = skill_dir / "SKILL.md"
    if skill_md.exists():
        raw = skill_md.read_text(encoding="utf-8")
        cnt = sum(
            1
            for p in skill_dir.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc", ".pyo", ".tmp") and p.name not in (".DS_Store", "Thumbs.db")
        )
        print(f"Skill root : {skill_dir}")
        print(f"SKILL.md   : {len(raw.splitlines())} lines ({len(raw)} chars)")
        print(f"Skill files: {cnt} files")
    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        print("\nVALIDATION FAILED:")
        for e in errors:
            print(f"  [FAIL] {e}")
        return 1
    print("\nVALIDATION PASSED: 0 errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
