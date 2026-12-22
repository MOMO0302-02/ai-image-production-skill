#!/usr/bin/env python3
"""Zero-required-dependency static e-commerce image QA, planning & scaffold toolkit.

Subcommands:
  env      Probe Python, Pillow, raqm, WebP, NumPy & Chromium; emit Fail-Closed typography routing.
  plan     Validate image_suite.json (schema 1.0/1.1) and summarize shots & budget.
  probe    Inspect one image or a batch directory (CMYK, resolution, #FFFFFF border, occupancy,
           clipping, aspect ratio, sibling consistency, optional 6px contact grid & 375px preview).
  scaffold Generate a clean valid image_suite.json starter for a target platform.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

VALID_SCHEMA_VERSIONS = {"1.0", "1.1"}
IMAGE_CAPABILITIES = {
    "image.realism_reflock",
    "image.dense_text",
    "image.brand_commercial",
}
ALLOWED_COLOR_SPACES = {"sRGB"}
ALLOWED_FORMATS = {"png", "jpg", "jpeg", "webp"}
ALLOWED_ROLES = {"white_bg_main", "scene_hero", "pdp_callout", "carousel_slide", "poster_banner"}
ALLOWED_UNIT_SYSTEMS = {"imperial", "metric"}
REQUIRED_QA_KEYS = {
    "white_bg_pure_255",
    "logo_2x_verified",
    "srgb_verified",
    "no_baked_text_in_base",
    "multi_sku_consistent",
}

FACTUAL_CLAIM_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])\d+(?:\.\d+)?\s*(?:h|hr|hrs|hours?|%|oz|ml|g|kg|cm|mm|in|inch|w|mah|°[cf])(?![A-Za-z0-9])|bpa[- ]free|leak[- ]?(?:proof|locked)|vacuum|waterproof|antibacterial|medical)",
    re.IGNORECASE,
)

PLATFORM_PRESETS: dict[str, dict[str, Any]] = {
    "amazon_us": {
        "aspect_ratio": "1:1",
        "width": 2000,
        "height": 2000,
        "min_main_short_edge_px": 1000,
        "min_occupancy": 0.85,
        "require_square_main": True,
        "deliverable_format": "jpg",
        "country": "US",
        "locale": "en-US",
        "currency": "USD",
        "unit_system": "imperial",
    },
    "taobao_pdp": {
        "aspect_ratio": "1:1",
        "width": 1600,
        "height": 1600,
        "min_main_short_edge_px": 800,
        "min_occupancy": 0.78,
        "require_square_main": False,
        "deliverable_format": "jpg",
        "country": "CN",
        "locale": "zh-CN",
        "currency": "CNY",
        "unit_system": "metric",
    },
    "xiaohongshu": {
        "aspect_ratio": "3:4",
        "width": 1242,
        "height": 1660,
        "min_main_short_edge_px": 720,
        "min_occupancy": 0.75,
        "require_square_main": False,
        "deliverable_format": "png",
        "country": "CN",
        "locale": "zh-CN",
        "currency": "CNY",
        "unit_system": "metric",
    },
    "ig_carousel": {
        "aspect_ratio": "4:5",
        "width": 1080,
        "height": 1350,
        "min_main_short_edge_px": 720,
        "min_occupancy": 0.75,
        "require_square_main": False,
        "deliverable_format": "jpg",
        "country": "US",
        "locale": "en-US",
        "currency": "USD",
        "unit_system": "imperial",
    },
    "tiktok_carousel": {
        "aspect_ratio": "9:16",
        "width": 1080,
        "height": 1920,
        "min_main_short_edge_px": 720,
        "min_occupancy": 0.75,
        "require_square_main": False,
        "deliverable_format": "jpg",
        "country": "US",
        "locale": "en-US",
        "currency": "USD",
        "unit_system": "imperial",
    },
    "shopify_dtc": {
        "aspect_ratio": "1:1",
        "width": 2000,
        "height": 2000,
        "min_main_short_edge_px": 1000,
        "min_occupancy": 0.78,
        "require_square_main": False,
        "deliverable_format": "webp",
        "country": "US",
        "locale": "en-US",
        "currency": "USD",
        "unit_system": "imperial",
    },
}

BANNED_PROMPT_PATTERNS = [
    re.compile(r"\bwarm\s+golden\b", re.IGNORECASE),
    re.compile(r"\bgolden\s+hour\s+glow\b", re.IGNORECASE),
    re.compile(r"\bwarm\s+string\s+lights?\b", re.IGNORECASE),
    re.compile(r"\bstudio\s+fill(?:\s+light)?\b", re.IGNORECASE),
    re.compile(r"\bfairy[- ]lights?\b", re.IGNORECASE),
    re.compile(r"\bcozy\s+warm(?:\s+glow)?\b", re.IGNORECASE),
    re.compile(r"\bcinematic\s+soft\s+diffused\s+lighting\b", re.IGNORECASE),
    re.compile(r"\bring\s+light\s+beauty\s+glow\b", re.IGNORECASE),
    re.compile(r"\bporcelain\s+(?:skin|complexion|face)\b", re.IGNORECASE),
    re.compile(r"\bflawless\s+skin\b", re.IGNORECASE),
    re.compile(r"\bmasterpiece\b", re.IGNORECASE),
    re.compile(r"\bultra[- ]sharp\b", re.IGNORECASE),
    re.compile(r"\bunbranded\b", re.IGNORECASE),
    re.compile(r"\bplain\s+blank\b", re.IGNORECASE),
    re.compile(r"无\s*logo", re.IGNORECASE),
    re.compile(r"\b85mm\s+f/1\.4\b", re.IGNORECASE),
    re.compile(r"\bsmooth\s+gimbal\s+glide\b", re.IGNORECASE),
    re.compile(r"\bauthentic\s+smartphone\s+optics\b", re.IGNORECASE),
    re.compile(r"(?<![A-Za-z0-9])8k(?![A-Za-z0-9])", re.IGNORECASE),
    re.compile(r"\bdslr\b", re.IGNORECASE),
    re.compile(r"\b(?:TBD|TODO)\b|待补充", re.IGNORECASE),
]

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def is_num(val: object) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def is_strict_int(val: object) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def load_json_strict(text: str) -> Any:
    def _reject_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"Duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_const(tok: str) -> Any:
        raise ValueError(f"Illegal JSON constant: {tok}")

    return json.loads(text, object_pairs_hook=_reject_dups, parse_constant=_reject_const)


def analyze_image_suite(obj: object, *, label: str = "image_suite.json") -> dict[str, Any]:
    """Single-source-of-truth validator & planner for image_suite.json (schema 1.0 & 1.1)."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(obj, dict):
        return {"valid": False, "errors": [f"{label} must be a JSON object."], "warnings": warnings, "summary": {}}

    ver = obj.get("schema_version")
    if ver not in VALID_SCHEMA_VERSIONS:
        errors.append(f"{label}.schema_version must be one of {sorted(VALID_SCHEMA_VERSIONS)}, got {ver!r}.")
    for k in ("suite_id", "platform"):
        if not isinstance(obj.get(k), str) or not obj[k].strip():
            errors.append(f"{label}.{k} must be a non-empty string.")
    if obj.get("color_space") not in ALLOWED_COLOR_SPACES:
        errors.append(f"{label}.color_space must be in {sorted(ALLOWED_COLOR_SPACES)}, got {obj.get('color_space')!r}.")
    if obj.get("deliverable_format") not in ALLOWED_FORMATS:
        errors.append(f"{label}.deliverable_format invalid: {obj.get('deliverable_format')!r}.")

    mc = obj.get("market_context")
    if mc is not None:
        if not isinstance(mc, dict):
            errors.append(f"{label}.market_context must be an object when provided.")
        else:
            usys = mc.get("unit_system")
            tc = str(mc.get("target_country", "")).strip().upper()
            if usys is not None and usys not in ALLOWED_UNIT_SYSTEMS:
                errors.append(f"{label}.market_context.unit_system invalid: {usys!r}.")
            if usys == "imperial" and tc and tc != "US":
                errors.append(f"{label}.market_context: imperial unit_system forbidden for non-US country '{tc}'.")

    refs = obj.get("product_refs")
    if not isinstance(refs, list) or not refs:
        errors.append(f"{label}.product_refs must be a non-empty array.")
    else:
        for i, r in enumerate(refs):
            if not isinstance(r, dict):
                errors.append(f"{label}.product_refs[{i}] must be an object.")
                continue
            if not is_num(r.get("min_short_edge_px")) or float(r["min_short_edge_px"]) < 600:
                errors.append(f"{label}.product_refs[{i}].min_short_edge_px must be >= 600.")
            if r.get("watermark_free") is not True:
                errors.append(f"{label}.product_refs[{i}].watermark_free must strictly be true.")

    cb = obj.get("capability_bindings")
    declared_caps: set[str] = set()
    if not isinstance(cb, dict) or not cb:
        errors.append(f"{label}.capability_bindings must be a non-empty object.")
    else:
        for cap, bindings in cb.items():
            if cap not in IMAGE_CAPABILITIES:
                errors.append(f"{label}.capability_bindings allows ONLY image.* capabilities, got {cap!r}.")
            if not isinstance(bindings, list) or not bindings:
                errors.append(f"{label}.capability_bindings[{cap!r}] must be a non-empty array.")
            else:
                declared_caps.add(cap)

    shots = obj.get("shots")
    shot_sum = 0.0
    seen_ids: set[str] = set()
    shot_refs_map: dict[str, list[str]] = {}
    shot_summaries: list[dict[str, Any]] = []
    if not isinstance(shots, list) or not shots:
        errors.append(f"{label}.shots must be a non-empty array.")
    else:
        for i, s in enumerate(shots):
            if not isinstance(s, dict):
                errors.append(f"{label}.shots[{i}] must be an object.")
                continue
            sid = s.get("id")
            if not isinstance(sid, str) or not sid.strip() or sid in seen_ids:
                errors.append(f"{label}.shots[{i}].id invalid or duplicate: {sid!r}.")
            else:
                seen_ids.add(sid)
            role = s.get("role")
            if role not in ALLOWED_ROLES:
                errors.append(f"{label}.shots[{i}].role invalid: {role!r}.")
            cap = s.get("capability")
            if cap not in IMAGE_CAPABILITIES:
                errors.append(f"{label}.shots[{i}].capability must be an image.* capability, got {cap!r}.")
            elif cap not in declared_caps:
                errors.append(f"{label}.shots[{i}].capability {cap!r} is missing from capability_bindings.")
            w, h = s.get("width"), s.get("height")
            for dim, dv in (("width", w), ("height", h)):
                if not is_strict_int(dv) or int(dv) <= 0:
                    errors.append(f"{label}.shots[{i}].{dim} must be a positive int.")
            overlays = s.get("text_overlays")
            if role == "white_bg_main" and overlays:
                errors.append(f"{label}.shots[{i}] white_bg_main must have empty text_overlays.")
            elif overlays is not None and not isinstance(overlays, list):
                errors.append(f"{label}.shots[{i}].text_overlays must be a list when provided.")
            elif isinstance(overlays, list) and is_strict_int(w) and int(w) > 0:
                max_allowed = math.floor(int(w) * 0.90)
                for oi, ov in enumerate(overlays):
                    if not isinstance(ov, dict):
                        errors.append(f"{label}.shots[{i}].text_overlays[{oi}] must be an object.")
                        continue
                    smp = ov.get("safe_margin_pct")
                    if smp is not None and (not is_num(smp) or float(smp) < 5):
                        errors.append(f"{label}.shots[{i}].text_overlays[{oi}].safe_margin_pct must be >= 5.")
                    mw = ov.get("max_width_px")
                    if mw is not None and (not is_num(mw) or float(mw) <= 0 or float(mw) > max_allowed):
                        errors.append(
                            f"{label}.shots[{i}].text_overlays[{oi}].max_width_px ({mw}) exceeds 90% width limit ({max_allowed})."
                        )
                    ov_text = str(ov.get("text", "") or "")
                    if FACTUAL_CLAIM_RE.search(ov_text):
                        ev = ov.get("claim_evidence")
                        if not isinstance(ev, str) or not ev.strip():
                            errors.append(
                                f"{label}.shots[{i}].text_overlays[{oi}] contains factual claim {ov_text!r} without non-empty 'claim_evidence'."
                            )
            refs_list = s.get("refs")
            parents: list[str] = []
            if "refs" in s and not isinstance(refs_list, list):
                errors.append(f"{label}.shots[{i}].refs must be a list when provided.")
            elif isinstance(refs_list, list):
                for rf in refs_list:
                    if isinstance(rf, str) and rf.startswith("@shot:"):
                        parents.append(rf.split(":", 1)[1])
            if isinstance(sid, str) and sid.strip():
                shot_refs_map[sid] = parents
            prompt = s.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip():
                errors.append(f"{label}.shots[{i}].prompt must be non-empty.")
            else:
                for pat in BANNED_PROMPT_PATTERNS:
                    m = pat.search(prompt)
                    if m:
                        errors.append(f"{label}.shots[{i}].prompt contains banned stem: '{m.group(0)}'.")
            ec = s.get("est_cost")
            if not is_num(ec) or float(ec) < 0:
                errors.append(f"{label}.shots[{i}].est_cost must be a non-negative number.")
            else:
                shot_sum += float(ec)
            shot_summaries.append({"id": sid, "role": role, "capability": cap, "size": f"{w}x{h}", "est_cost": ec})

        for sid, parents in shot_refs_map.items():
            for p in parents:
                if p not in seen_ids:
                    errors.append(f"{label}.shots '{sid}' references missing '@shot:{p}'.")

        reported_cycles: set[str] = set()

        def _depth(node: str, visiting: set[str]) -> int:
            if node in visiting:
                if node not in reported_cycles:
                    reported_cycles.add(node)
                    errors.append(f"{label}.shots circular @shot reference involving '{node}'.")
                return 99
            ps = [p for p in shot_refs_map.get(node, []) if p in seen_ids]
            if not ps:
                return 0
            visiting.add(node)
            d = 1 + max(_depth(p, visiting) for p in ps)
            visiting.remove(node)
            return d

        for sid in sorted(shot_refs_map):
            d = _depth(sid, set())
            if 2 < d < 99:
                errors.append(f"{label}.shots '{sid}' exceeds max 2-hop star anchor chain (depth={d}).")

    bs = obj.get("budget_summary")
    if not isinstance(bs, dict):
        errors.append(f"{label}.budget_summary must be an object.")
    else:
        if bs.get("require_user_approval_before_paid_run") is not True:
            errors.append(f"{label}.budget_summary.require_user_approval_before_paid_run must strictly be true.")
        for k in ("image_est", "total_est", "cap_limit"):
            if not is_num(bs.get(k)) or float(bs[k]) < 0:
                errors.append(f"{label}.budget_summary.{k} must be a non-negative number.")
        if all(is_num(bs.get(k)) for k in ("image_est", "total_est", "cap_limit")):
            if abs(shot_sum - float(bs["image_est"])) > 1e-6:
                errors.append(f"{label}.budget_summary.image_est ({bs['image_est']}) != sum(shots.est_cost) ({shot_sum}).")
            if abs(float(bs["image_est"]) - float(bs["total_est"])) > 1e-6:
                errors.append(f"{label}.budget_summary.total_est must equal image_est.")
            if float(bs["cap_limit"]) < float(bs["total_est"]) - 1e-6:
                errors.append(f"{label}.budget_summary.cap_limit must be >= total_est.")

    qa = obj.get("qa_checklist")
    if not isinstance(qa, dict) or not qa or not all(isinstance(v, bool) for v in qa.values()):
        errors.append(f"{label}.qa_checklist must be a non-empty object of booleans.")
    else:
        missing_qa = REQUIRED_QA_KEYS - set(qa.keys())
        if missing_qa:
            errors.append(f"{label}.qa_checklist missing required keys: {sorted(missing_qa)}.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "suite_id": obj.get("suite_id"),
            "platform": obj.get("platform"),
            "shot_count": len(shot_summaries),
            "shots": shot_summaries,
            "total_est": round(shot_sum, 6),
            "cap_limit": bs.get("cap_limit") if isinstance(bs, dict) else None,
        },
    }


def _detect_env() -> dict[str, Any]:
    pil_ok = False
    pil_ver = None
    raqm_ok = False
    webp_ok = False
    np_ok = False
    np_ver = None
    try:
        import PIL
        from PIL import features

        pil_ok = True
        pil_ver = getattr(PIL, "__version__", "unknown")
        raqm_ok = bool(features.check("raqm"))
        webp_ok = bool(features.check("webp"))
    except Exception:
        pass
    try:
        import numpy as np

        np_ok = True
        np_ver = getattr(np, "__version__", "unknown")
    except Exception:
        pass
    playwright_ok = False
    try:
        import importlib.util

        playwright_ok = importlib.util.find_spec("playwright") is not None
    except Exception:
        pass
    chromium_bin = shutil.which("chromium") or shutil.which("google-chrome") or shutil.which("chrome") or shutil.which("msedge")
    browser_ok = playwright_ok or bool(chromium_bin)

    latin_cjk = "pillow_rgba" if pil_ok else ("chromium_html_png" if browser_ok else "unavailable")
    if raqm_ok:
        complex_rtl_thai = "pillow_raqm"
    elif browser_ok:
        complex_rtl_thai = "chromium_html_png"
    else:
        complex_rtl_thai = "fail_closed_refuse"

    return {
        "python": sys.version.split()[0],
        "pillow": {"installed": pil_ok, "version": pil_ver, "raqm": raqm_ok, "webp": webp_ok},
        "numpy": {"installed": np_ok, "version": np_ver},
        "browser_rendering": {"playwright_module": playwright_ok, "browser_binary": bool(chromium_bin)},
        "pixel_probe_ready": bool(pil_ok and np_ok),
        "typography_routing": {
            "latin_cjk": latin_cjk,
            "complex_rtl_thai": complex_rtl_thai,
            "notes": (
                "Fail-Closed: refuse naive Pillow rendering for Arabic RTL / Thai without raqm or Chromium shaping."
                if complex_rtl_thai == "fail_closed_refuse"
                else "Complex script shaping backend available."
            ),
        },
    }


def _read_png_header(data: bytes) -> tuple[int, int] | None:
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    return None


def _read_jpeg_header(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return (w, h)
        if marker in (0xD8, 0xD9):
            i += 2
            continue
        if i + 4 > len(data):
            break
        seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if seg_len < 2:
            break
        i += 2 + seg_len
    return None


def _read_webp_header(data: bytes) -> tuple[int, int] | None:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        w = 1 + int.from_bytes(data[24:27], "little")
        h = 1 + int.from_bytes(data[27:30], "little")
        return (w, h)
    if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
        b0, b1, b2, b3 = data[21], data[22], data[23], data[24]
        w = 1 + (((b1 & 0x3F) << 8) | b0)
        h = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
        return (w, h)
    if chunk == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
        w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
        h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
        return (w, h)
    return None


def probe_single_image(
    path: Path,
    *,
    role: str = "scene_hero",
    platform: str = "amazon_us",
    force_stdlib: bool = False,
) -> dict[str, Any]:
    preset = PLATFORM_PRESETS.get(platform, PLATFORM_PRESETS["amazon_us"])
    min_edge = int(preset["min_main_short_edge_px"]) if role == "white_bg_main" else 600
    findings: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    have_pixel = False
    if not force_stdlib:
        try:
            from PIL import Image
            import numpy as np

            have_pixel = True
        except Exception:
            have_pixel = False

    if not have_pixel:
        try:
            raw = path.read_bytes()
        except OSError as exc:
            return {
                "file": path.name,
                "width": 0,
                "height": 0,
                "mode": "unknown",
                "pixel_checks_run": False,
                "pass": False,
                "errors": [{"code": "CORRUPT_OR_UNSUPPORTED_IMAGE", "detail": str(exc)}],
                "warnings": warnings,
            }
        dims = _read_png_header(raw) or _read_jpeg_header(raw) or _read_webp_header(raw)
        if not dims or dims[0] <= 0 or dims[1] <= 0:
            findings.append({
                "code": "CORRUPT_OR_UNSUPPORTED_IMAGE",
                "detail": f"Unable to parse valid image dimensions from {path.name} (stdlib header mode).",
            })
            return {
                "file": path.name,
                "width": 0,
                "height": 0,
                "mode": "unknown",
                "pixel_checks_run": False,
                "pass": False,
                "errors": findings,
                "warnings": warnings,
            }
        w, h = dims
        if min(w, h) < min_edge:
            findings.append({"code": "RESOLUTION_TOO_LOW", "detail": f"{w}x{h} short edge < {min_edge}px"})
        if role == "white_bg_main" and preset.get("require_square_main") and w != h:
            findings.append({
                "code": "ASPECT_RATIO_MISMATCH",
                "detail": f"{platform} white_bg_main must be exact 1:1 square (got {w}x{h}).",
            })
        findings.append({
            "code": "PIXEL_CHECKS_UNAVAILABLE",
            "detail": "Pillow/NumPy unavailable; fail-closed because pixel-level QA did not run.",
        })
        warnings.append({"code": "PIXEL_CHECKS_SKIPPED", "detail": "Pillow/NumPy unavailable; header-only check performed."})
        return {
            "file": path.name,
            "width": w,
            "height": h,
            "mode": "unknown",
            "pixel_checks_run": False,
            "pass": False,
            "errors": findings,
            "warnings": warnings,
        }

    try:
        img_ctx = Image.open(path)
    except Exception as exc:
        return {
            "file": path.name,
            "width": 0,
            "height": 0,
            "mode": "unknown",
            "pixel_checks_run": False,
            "pass": False,
            "errors": [{"code": "CORRUPT_OR_UNSUPPORTED_IMAGE", "detail": f"Failed to decode {path.name}: {exc}"}],
            "warnings": warnings,
        }

    with img_ctx as img:
        try:
            w, h = img.size
            mode = img.mode
            if w <= 0 or h <= 0:
                raise ValueError(f"Invalid image size {w}x{h}")
            img.load()
        except Exception as exc:
            return {
                "file": path.name,
                "width": 0,
                "height": 0,
                "mode": "unknown",
                "pixel_checks_run": False,
                "pass": False,
                "errors": [{"code": "CORRUPT_OR_UNSUPPORTED_IMAGE", "detail": f"Corrupt image data in {path.name}: {exc}"}],
                "warnings": warnings,
            }

        if mode == "CMYK":
            findings.append({"code": "CMYK_FORBIDDEN", "detail": "Image mode is CMYK; export sRGB RGB/RGBA instead."})
        if min(w, h) < min_edge:
            findings.append({"code": "RESOLUTION_TOO_LOW", "detail": f"{w}x{h} short edge < {min_edge}px for {platform}/{role}."})
        if role == "white_bg_main" and preset.get("require_square_main") and w != h:
            findings.append({
                "code": "ASPECT_RATIO_MISMATCH",
                "detail": f"{platform} white_bg_main must be exact 1:1 square (got {w}x{h}).",
            })

        bw = max(1, int(round(min(w, h) * 0.04)))
        alpha_border_non_opaque = False
        alpha_mask_ring = None
        raw_alpha_ring = None
        raw_rgb_ring = None
        if mode in ("RGBA", "LA") and role == "white_bg_main":
            rgba_im = img.convert("RGBA")
            rgba = np.asarray(rgba_im)
            alpha = rgba[:, :, 3]
            a_top = alpha[:bw, :].ravel()
            a_bot = alpha[-bw:, :].ravel()
            a_left = alpha[:, :bw].ravel()
            a_right = alpha[:, -bw:].ravel()
            border_alpha = np.concatenate([a_top, a_bot, a_left, a_right])
            raw_alpha_ring = border_alpha
            raw_rgb_ring = np.vstack([
                rgba[:bw, :, :3].reshape(-1, 3),
                rgba[-bw:, :, :3].reshape(-1, 3),
                rgba[:, :bw, :3].reshape(-1, 3),
                rgba[:, -bw:, :3].reshape(-1, 3),
            ])
            alpha_mask_ring = border_alpha >= 250
            if float(np.mean(border_alpha < 250)) > 0.02:
                alpha_border_non_opaque = True
                warnings.append({
                    "code": "TRANSPARENT_BG_ON_WHITE_MAIN",
                    "detail": "white_bg_main has transparent border; flatten onto solid RGB(255,255,255) for final upload.",
                })
            bg = Image.new("RGB", (w, h), (255, 255, 255))
            bg.paste(rgba_im, mask=rgba_im.split()[3])
            rgb_arr = np.asarray(bg)
        else:
            rgb_arr = np.asarray(img.convert("RGB"))

        mean_luma = float(np.mean(0.299 * rgb_arr[:, :, 0] + 0.587 * rgb_arr[:, :, 1] + 0.114 * rgb_arr[:, :, 2]))
        occupancy = None
        border_median = None

        if role == "white_bg_main":
            top = rgb_arr[:bw, :, :].reshape(-1, 3)
            bot = rgb_arr[-bw:, :, :].reshape(-1, 3)
            left = rgb_arr[:, :bw, :].reshape(-1, 3)
            right = rgb_arr[:, -bw:, :].reshape(-1, 3)
            ring = np.vstack([top, bot, left, right])
            # Always check composited border pixels, opaque ring, AND any non-zero-alpha raw RGB ring so semi-transparent gray borders cannot bypass WHITE_BG_IMPURE.
            opaque_ring = ring[alpha_mask_ring] if (alpha_mask_ring is not None and np.any(alpha_mask_ring)) else ring
            border_median = [int(v) for v in np.median(opaque_ring, axis=0)]
            impure_ratio = float(np.mean(np.any(opaque_ring < 252, axis=1)))
            comp_median = [int(v) for v in np.median(ring, axis=0)]
            comp_impure = float(np.mean(np.any(ring < 252, axis=1)))
            raw_tint_impure = False
            if raw_alpha_ring is not None and raw_rgb_ring is not None:
                visible_raw = raw_rgb_ring[raw_alpha_ring > 0]
                if visible_raw.size > 0 and (
                    int(np.min(np.median(visible_raw, axis=0))) < 252
                    or float(np.mean(np.any(visible_raw < 252, axis=1))) > 0.02
                ):
                    raw_tint_impure = True
            if raw_tint_impure or min(border_median) < 253 or impure_ratio > 0.02 or min(comp_median) < 253 or comp_impure > 0.02:
                findings.append({
                    "code": "WHITE_BG_IMPURE",
                    "detail": f"Border median RGB={border_median} (composited={comp_median}), non-white ratio={max(impure_ratio, comp_impure):.3f}, raw_tint_impure={raw_tint_impure}.",
                })

            fg_mask = np.any(rgb_arr < 245, axis=2)
            ys, xs = np.where(fg_mask)
            is_near_white = False
            if ys.size == 0:
                soft_mask = np.any(rgb_arr < 254, axis=2)
                ys, xs = np.where(soft_mask)
                if ys.size > 0:
                    is_near_white = True
                    warnings.append({
                        "code": "WHITE_ON_WHITE_LOW_CONTRAST",
                        "detail": "Near-white subject on white background detected; verify silhouette & contact shadow manually.",
                    })
                else:
                    findings.append({
                        "code": "LOW_CONTRAST_SUBJECT",
                        "detail": "No non-white foreground pixels detected on white_bg_main.",
                    })
            if ys.size > 0:
                y0, y1 = int(ys.min()), int(ys.max())
                x0, x1 = int(xs.min()), int(xs.max())
                edge_x = max(1, int(round(w * 0.01)))
                edge_y = max(1, int(round(h * 0.01)))
                if x0 < edge_x or x1 >= w - edge_x or y0 < edge_y or y1 >= h - edge_y:
                    findings.append({
                        "code": "SUBJECT_CLIPPED",
                        "detail": f"Foreground bbox ({x0},{y0})-({x1},{y1}) touches outer 1% edge of {w}x{h}.",
                    })
                occupancy = round(max((x1 - x0 + 1) / w, (y1 - y0 + 1) / h), 4)
                min_occ = float(preset["min_occupancy"])
                if occupancy < 0.65 or occupancy > 0.96:
                    findings.append({
                        "code": "SUBJECT_OCCUPANCY_OUT_OF_RANGE",
                        "detail": f"Subject occupancy={occupancy:.3f} outside hard bounds [0.65, 0.96]{' (near-white subject)' if is_near_white else ''}.",
                    })
                elif platform == "amazon_us" and occupancy < min_occ:
                    findings.append({
                        "code": "BELOW_AMAZON_85_FLOOR",
                        "detail": f"Subject occupancy={occupancy:.3f} < {min_occ:.2f} Amazon main image hard floor.",
                    })
                elif occupancy < min_occ:
                    warnings.append({
                        "code": "OCCUPANCY_BELOW_TARGET",
                        "detail": f"Subject occupancy={occupancy:.3f} < {min_occ:.2f} recommended target.",
                    })

    return {
        "file": path.name,
        "width": w,
        "height": h,
        "mode": mode,
        "mean_luma": round(mean_luma, 2),
        "border_median_rgb": border_median,
        "subject_occupancy": occupancy,
        "pixel_checks_run": True,
        "pass": len(findings) == 0,
        "errors": findings,
        "warnings": warnings,
    }


def _build_contact_grid(paths: list[Path], out_path: Path, gap_px: int = 6, tile_size: int = 360) -> dict[str, Any]:
    from PIL import Image, ImageOps

    cols = min(4, max(1, len(paths)))
    rows = math.ceil(len(paths) / cols)
    canvas_w = cols * tile_size + (cols + 1) * gap_px
    canvas_h = rows * tile_size + (rows + 1) * gap_px
    canvas = Image.new("RGB", (canvas_w, canvas_h), (235, 237, 240))
    for idx, p in enumerate(paths):
        r, c = divmod(idx, cols)
        x = gap_px + c * (tile_size + gap_px)
        y = gap_px + r * (tile_size + gap_px)
        with Image.open(p) as im:
            rgb = im.convert("RGB")
            fitted = ImageOps.contain(rgb, (tile_size, tile_size))
            tile = Image.new("RGB", (tile_size, tile_size), (255, 255, 255))
            tile.paste(fitted, ((tile_size - fitted.width) // 2, (tile_size - fitted.height) // 2))
            canvas.paste(tile, (x, y))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)
    return {"path": str(out_path), "width": canvas_w, "height": canvas_h, "gap_px": gap_px, "tiles": len(paths)}


def _build_mobile_preview(paths: list[Path], out_path: Path, target_width: int = 375, gap_px: int = 6) -> dict[str, Any]:
    from PIL import Image

    strips: list[Image.Image] = []
    for p in paths:
        with Image.open(p) as im:
            rgb = im.convert("RGB")
            new_h = max(1, int(round(rgb.height * (target_width / rgb.width))))
            strips.append(rgb.resize((target_width, new_h), Image.Resampling.LANCZOS))
    total_h = sum(s.height for s in strips) + gap_px * (max(0, len(strips) - 1))
    canvas = Image.new("RGB", (target_width, max(1, total_h)), (240, 240, 240))
    y = 0
    for s in strips:
        canvas.paste(s, (0, y))
        y += s.height + gap_px
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=90)
    return {"path": str(out_path), "width": target_width, "height": total_h, "images": len(strips)}


def probe_target(
    target: Path,
    *,
    role: str = "scene_hero",
    platform: str = "amazon_us",
    grid_out: Path | None = None,
    mobile_out: Path | None = None,
    force_stdlib: bool = False,
) -> dict[str, Any]:
    reserved_preview_names = {"qa_grid.jpg", "mobile_375_preview.jpg"}
    exclude_resolved = {
        p.resolve() for p in (grid_out, mobile_out) if p is not None and p.name.lower() in reserved_preview_names
    }

    if target.is_file():
        paths = [target]
    elif target.is_dir():
        paths = sorted(
            p
            for p in target.iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS and p.resolve() not in exclude_resolved
        )
    else:
        return {"pass": False, "error": f"Path not found: {target}", "results": []}
    if not paths:
        return {"pass": False, "error": f"No image files ({sorted(IMAGE_EXTS)}) found in {target}", "results": []}

    input_resolved = {p.resolve() for p in paths}
    for out_opt in (grid_out, mobile_out):
        if out_opt is not None and out_opt.resolve() in input_resolved:
            return {
                "pass": False,
                "error": f"OUTPUT_OVERWRITES_INPUT: preview output {out_opt} matches an input image.",
                "results": [],
            }

    results = [probe_single_image(p, role=role, platform=platform, force_stdlib=force_stdlib) for p in paths]
    batch_errors: list[dict[str, str]] = []
    batch_warnings: list[dict[str, str]] = []
    valid_dims = {(r["width"], r["height"]) for r in results if r["width"] > 0 and r["height"] > 0}
    if len(results) > 1 and len(valid_dims) > 1:
        batch_errors.append({
            "code": "SIBLING_DIMENSION_MISMATCH",
            "detail": f"Inconsistent sibling dimensions across batch: {sorted(valid_dims)}.",
        })
    lumas = [r["mean_luma"] for r in results if "mean_luma" in r]
    if len(lumas) > 1 and (max(lumas) - min(lumas) > 45.0):
        batch_warnings.append({
            "code": "SIBLING_LUMA_DRIFT",
            "detail": f"High luminance drift across batch ({min(lumas):.1f}..{max(lumas):.1f}).",
        })

    extras: dict[str, Any] = {}
    decodable_paths = [p for p, r in zip(paths, results) if r.get("pixel_checks_run")]
    if grid_out and decodable_paths:
        extras["contact_grid"] = _build_contact_grid(decodable_paths, grid_out, gap_px=6)
    if mobile_out and decodable_paths:
        extras["mobile_preview"] = _build_mobile_preview(decodable_paths, mobile_out, target_width=375)

    all_pass = all(r["pass"] for r in results) and len(batch_errors) == 0
    return {
        "pass": all_pass,
        "count": len(results),
        "platform": platform,
        "role": role,
        "results": results,
        "batch_errors": batch_errors,
        "batch_warnings": batch_warnings,
        **extras,
    }


def scaffold_suite(platform: str, out_dir: Path, suite_id: str | None = None) -> Path:
    preset = PLATFORM_PRESETS[platform]
    sid = suite_id or f"{platform.upper()}_DEMO_SUITE"
    w, h = int(preset["width"]), int(preset["height"])
    doc = {
        "schema_version": "1.1",
        "suite_id": sid,
        "platform": platform,
        "deliverable_format": preset["deliverable_format"],
        "color_space": "sRGB",
        "market_context": {
            "target_country": preset["country"],
            "language_locale": preset["locale"],
            "currency": preset["currency"],
            "unit_system": preset["unit_system"],
            "holiday_window": "evergreen",
            "ad_disclosure_tag": "",
        },
        "benchmark_notes": {
            "pre_gen_checked": False,
            "source_urls": [],
            "review_objections_addressed": [],
            "cold_sku_swap_candidate": False,
        },
        "product_refs": [
            {
                "item_id": "SKU-001",
                "color_name": "matte slate grey",
                "hex_color": "#4A4F55",
                "min_short_edge_px": 1000,
                "watermark_free": True,
                "visual_lock_anchors": ["Replace with exact physical product geometry and printed logo description."],
            }
        ],
        "capability_bindings": {
            "image.brand_commercial": ["primary_provider:image_commercial_default"],
            "image.realism_reflock": ["primary_provider:image_reflock_default"],
        },
        "shots": [
            {
                "id": "IMG01",
                "role": "white_bg_main",
                "capability": "image.brand_commercial",
                "aspect_ratio": preset["aspect_ratio"],
                "width": w,
                "height": h,
                "refs": ["refs/SKU-001_front.png"],
                "prompt": "Commercial product photo of the matte slate grey SKU centered upright on pure white RGB(255,255,255), occupying 86 percent of frame height, neutral 5400K key light, soft natural grounded contact shadow, zero overlaid badges or props.",
                "text_overlays": [],
                "est_cost": 0.05,
            },
            {
                "id": "IMG02",
                "role": "scene_hero",
                "capability": "image.realism_reflock",
                "aspect_ratio": preset["aspect_ratio"],
                "width": w,
                "height": h,
                "refs": ["@shot:IMG01", "refs/SKU-001_front.png"],
                "prompt": "Everyday candid desktop photo of the matte slate grey SKU on a light oak surface, neutral 5500K window light, strong dark contact shadow, clean uncluttered negative space on the left side reserved for vector overlay text.",
                "text_overlays": [
                    {
                        "id": "OV01",
                        "layer": "code_overlay",
                        "role": "headline",
                        "text": "Replace With Verified Feature",
                        "claim_evidence": "spec_sheet",
                        "safe_margin_pct": 8,
                        "max_width_px": math.floor(w * 0.80),
                        "auto_wrap": True,
                    }
                ],
                "est_cost": 0.05,
            },
        ],
        "budget_summary": {
            "image_est": 0.10,
            "total_est": 0.10,
            "cap_limit": 0.12,
            "require_user_approval_before_paid_run": True,
        },
        "qa_checklist": {k: False for k in sorted(REQUIRED_QA_KEYS)},
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "image_suite.json"
    out_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Static e-commerce image QA, planning & scaffold toolkit.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_env = sub.add_parser("env", help="Probe local image & shaping environment.")
    p_env.add_argument("--json", action="store_true")

    p_plan = sub.add_parser("plan", help="Validate and summarize an image_suite.json file.")
    p_plan.add_argument("suite", help="Path to image_suite.json")
    p_plan.add_argument("--json", action="store_true")

    p_probe = sub.add_parser("probe", help="Inspect static image file or batch directory.")
    p_probe.add_argument("target", help="Image file or directory path")
    p_probe.add_argument("--role", choices=sorted(ALLOWED_ROLES), default="scene_hero")
    p_probe.add_argument("--platform", choices=sorted(PLATFORM_PRESETS.keys()), default="amazon_us")
    p_probe.add_argument("--grid", default=None, help="Output path for 6px-gap contact sheet grid")
    p_probe.add_argument("--mobile-preview", default=None, help="Output path for 375px-wide mobile squint preview")
    p_probe.add_argument("--json", action="store_true")

    p_scaf = sub.add_parser("scaffold", help="Generate starter image_suite.json.")
    p_scaf.add_argument("--platform", choices=sorted(PLATFORM_PRESETS.keys()), default="amazon_us")
    p_scaf.add_argument("--out", required=True, help="Output directory")
    p_scaf.add_argument("--suite-id", default=None)

    args = parser.parse_args()
    if args.cmd == "env":
        print(json.dumps(_detect_env(), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "plan":
        fp = Path(args.suite)
        if not fp.exists():
            print(f"ERROR: file not found: {fp}", file=sys.stderr)
            return 1
        try:
            obj = load_json_strict(fp.read_text(encoding="utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: invalid JSON in {fp}: {exc}", file=sys.stderr)
            return 1
        res = analyze_image_suite(obj, label=fp.name)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1

    if args.cmd == "probe":
        res = probe_target(
            Path(args.target),
            role=args.role,
            platform=args.platform,
            grid_out=Path(args.grid) if args.grid else None,
            mobile_out=Path(args.mobile_preview) if args.mobile_preview else None,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("pass") else 1

    if args.cmd == "scaffold":
        print(str(scaffold_suite(args.platform, Path(args.out), args.suite_id)))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
