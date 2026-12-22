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
from collections import deque
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import math
import os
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
ZERO_DECIMAL_CURRENCIES = {"JPY", "KRW", "VND", "IDR"}
CAROUSEL_PLATFORMS = {"xiaohongshu", "ig_carousel", "tiktok_carousel"}
SOCIAL_ASPECT_RATIOS: dict[str, tuple[tuple[int, int], ...]] = {
    "tiktok_carousel": ((9, 16),),
    "xiaohongshu": ((3, 4),),
    "ig_carousel": ((4, 5), (1, 1)),
}
LAYERED_DELIVERY_SUBDIRS = ("01_white_bg", "02_hero_scenes", "03_pdp_gallery")
RESERVED_PREVIEW_NAMES = {"qa_grid.jpg", "mobile_375_preview.jpg"}
NON_SRGB_ICC_RE = re.compile(
    r"(?:display[\s_-]*p3|dci[\s_-]*p3|adobe[\s_-]*rgb|prophoto|romm[\s_-]*rgb|rec\.?\s*2020|bt\.?\s*2020|wide[\s_-]*gamut|swop|coated\s+fogra|japan\s+color)",
    re.IGNORECASE,
)
SRGB_ICC_RE = re.compile(r"(?:srgb|iec\s*61966-2\.1)", re.IGNORECASE)


def _to_decimal(val: object) -> Decimal | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        if not math.isfinite(val):
            return None
        return Decimal(str(val))
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            d = Decimal(s)
            return d if d.is_finite() else None
        except InvalidOperation:
            return None
    return None


def _quantize_money(val: Decimal, currency: str) -> Decimal:
    places = 0 if currency.upper() in ZERO_DECIMAL_CURRENCIES else 2
    quant = Decimal("1") if places == 0 else Decimal("1." + "0" * places)
    return val.quantize(quant, rounding=ROUND_HALF_UP)


def _validate_price_entry(
    entry: object,
    ctx_label: str,
    default_currency: str,
    errors: list[str],
    warnings: list[str],
) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{ctx_label} must be an object.")
        return
    currency = str(entry.get("currency") or default_currency or "USD").strip().upper()
    qty = entry.get("quantity", 1)
    if not is_strict_int(qty) or int(qty) < 1:
        errors.append(f"{ctx_label}.quantity must be an integer >= 1 (got {qty!r}).")
        return
    qty_i = int(qty)

    unit_d = _to_decimal(entry.get("unit_price"))
    if unit_d is None or unit_d < 0:
        errors.append(f"{ctx_label}.unit_price must be a non-negative number.")
        return

    if "shipping_min" in entry:
        ship_min_d = _to_decimal(entry.get("shipping_min"))
    elif "shipping" in entry:
        ship_min_d = _to_decimal(entry.get("shipping"))
    else:
        ship_min_d = Decimal("0")

    if "shipping_max" in entry:
        ship_max_d = _to_decimal(entry.get("shipping_max"))
    elif ship_min_d is not None:
        ship_max_d = ship_min_d
    else:
        ship_max_d = None

    if ship_min_d is None or ship_min_d < 0:
        errors.append(f"{ctx_label}.shipping_min must be a non-negative number.")
        return
    if ship_max_d is None or ship_max_d < ship_min_d:
        errors.append(f"{ctx_label}.shipping_max must be >= shipping_min >= 0.")
        return

    expected_min = _quantize_money(unit_d * qty_i + ship_min_d, currency)
    expected_max = _quantize_money(unit_d * qty_i + ship_max_d, currency)

    disp_min_raw = entry.get("displayed_min") if "displayed_min" in entry else entry.get("displayed_total")
    disp_max_raw = entry.get("displayed_max")
    disp_min_d = _to_decimal(disp_min_raw) if disp_min_raw is not None else None
    disp_max_d = _to_decimal(disp_max_raw) if disp_max_raw is not None else None

    if disp_min_raw is not None:
        if disp_min_d is None or disp_min_d != expected_min:
            errors.append(
                f"{ctx_label}: BUNDLE_PRICE_MISMATCH displayed_min/total ({disp_min_raw!r}) != "
                f"expected {expected_min} {currency} ({unit_d} * {qty_i} + {ship_min_d})."
            )
    if disp_max_raw is not None:
        if disp_max_d is None or disp_max_d != expected_max:
            errors.append(
                f"{ctx_label}: BUNDLE_PRICE_MISMATCH displayed_max ({disp_max_raw!r}) != "
                f"expected {expected_max} {currency} ({unit_d} * {qty_i} + {ship_max_d})."
            )

    has_range = (ship_max_d > ship_min_d) or (
        disp_min_d is not None and disp_max_d is not None and disp_max_d > disp_min_d
    )
    if has_range:
        has_tax_note = isinstance(entry.get("tax_note"), str) and bool(entry["tax_note"].strip())
        has_tax_flag = isinstance(entry.get("tax_included"), bool)
        if not (has_tax_note or has_tax_flag):
            warnings.append(
                f"{ctx_label}: price range lacks 'tax_note' or 'tax_included' declaration."
            )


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
    shot_sku_map: dict[str, str] = {}
    shot_summaries: list[dict[str, Any]] = []
    default_currency = str(mc.get("currency") or "USD").strip().upper() if isinstance(mc, dict) else "USD"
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
                    if "price_calc" in ov and ov["price_calc"] is not None:
                        _validate_price_entry(
                            ov["price_calc"],
                            f"{label}.shots[{i}].text_overlays[{oi}].price_calc",
                            default_currency,
                            errors,
                            warnings,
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
                raw_sku = s.get("item_id") if s.get("item_id") is not None else s.get("sku_id")
                if isinstance(raw_sku, str) and raw_sku.strip():
                    shot_sku_map[sid] = raw_sku.strip()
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

        shot_depths: dict[str, int] = {}
        for sid in sorted(shot_refs_map):
            d = _depth(sid, set())
            shot_depths[sid] = d
            if 2 < d < 99:
                errors.append(f"{label}.shots '{sid}' exceeds max 2-hop star anchor chain (depth={d}).")

        # Multi-SKU-safe anchor checks
        for sid in sorted(shot_refs_map):
            sku_b = shot_sku_map.get(sid)
            if not sku_b:
                continue
            for p in shot_refs_map[sid]:
                if p not in seen_ids:
                    continue
                sku_a = shot_sku_map.get(p)
                if sku_a and sku_a != sku_b and shot_refs_map.get(p):
                    errors.append(
                        f"{label}.shots '{sid}' (SKU '{sku_b}') references '@shot:{p}' (SKU '{sku_a}') "
                        f"which itself references another @shot: sequential multi-SKU chaining is forbidden."
                    )

        anchor_approval = obj.get("anchor_approval")
        if anchor_approval is not None:
            if not isinstance(anchor_approval, dict):
                errors.append(f"{label}.anchor_approval must be an object when provided.")
            elif "anchor_shot_id" in anchor_approval and anchor_approval["anchor_shot_id"] is not None:
                aid = anchor_approval["anchor_shot_id"]
                if not isinstance(aid, str) or not aid.strip() or aid not in seen_ids:
                    errors.append(f"{label}.anchor_approval.anchor_shot_id {aid!r} does not exist in shots.")

        per_sku_anchors = obj.get("per_sku_anchors")
        if per_sku_anchors is not None:
            if not isinstance(per_sku_anchors, dict):
                errors.append(f"{label}.per_sku_anchors must be an object mapping SKU to shot id.")
            else:
                for sku_key, anchor_id in sorted(per_sku_anchors.items()):
                    if not isinstance(anchor_id, str) or not anchor_id.strip() or anchor_id not in seen_ids:
                        errors.append(f"{label}.per_sku_anchors[{sku_key!r}] shot id {anchor_id!r} does not exist in shots.")
                    elif shot_depths.get(anchor_id, 0) != 0:
                        errors.append(
                            f"{label}.per_sku_anchors[{sku_key!r}] shot '{anchor_id}' must be a depth-0 anchor (got depth={shot_depths[anchor_id]})."
                        )

    pricing_obj = obj.get("pricing")
    if pricing_obj is not None:
        if isinstance(pricing_obj, list):
            for pi, pe in enumerate(pricing_obj):
                _validate_price_entry(pe, f"{label}.pricing[{pi}]", default_currency, errors, warnings)
        else:
            _validate_price_entry(pricing_obj, f"{label}.pricing", default_currency, errors, warnings)

    bundles_obj = obj.get("price_bundles")
    if bundles_obj is not None:
        if not isinstance(bundles_obj, list):
            errors.append(f"{label}.price_bundles must be an array when provided.")
        else:
            for bi, be in enumerate(bundles_obj):
                _validate_price_entry(be, f"{label}.price_bundles[{bi}]", default_currency, errors, warnings)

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


def _find_playwright_chromium() -> Path | None:
    """Zero-subprocess scan for Playwright-managed Chromium / headless_shell executables."""
    env_path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip()
    roots: list[Path] = []
    if env_path and env_path != "0":
        roots.append(Path(env_path))
    else:
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app:
            roots.append(Path(local_app) / "ms-playwright")
        home = Path.home()
        roots.append(home / ".cache" / "ms-playwright")
        roots.append(home / "Library" / "Caches" / "ms-playwright")

    rel_candidates = (
        "chrome-win/chrome.exe",
        "chrome-win64/chrome.exe",
        "chrome-win/headless_shell.exe",
        "chrome-headless-shell-win64/chrome-headless-shell.exe",
        "chrome-linux/chrome",
        "chrome-linux64/chrome",
        "chrome-linux/headless_shell",
        "chrome-headless-shell-linux64/chrome-headless-shell",
        "chrome-mac/Chromium.app/Contents/MacOS/Chromium",
        "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chrome-headless-shell-mac-arm64/chrome-headless-shell",
        "chrome-headless-shell-mac-x64/chrome-headless-shell",
        "chrome.exe",
        "chrome",
        "headless_shell.exe",
        "headless_shell",
        "chrome-headless-shell.exe",
        "chrome-headless-shell",
    )
    for root in roots:
        if not root.is_dir():
            continue
        try:
            subdirs = sorted(root.iterdir())
        except OSError:
            continue
        for sub in subdirs:
            if not sub.is_dir():
                continue
            lname = sub.name.lower()
            if not (lname.startswith("chromium") or "headless_shell" in lname or "headless-shell" in lname):
                continue
            for rel in rel_candidates:
                cand = sub / rel
                if cand.is_file() and (cand.suffix.lower() == ".exe" or os.access(cand, os.X_OK)):
                    return cand
    return None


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
    pw_chromium_bin = _find_playwright_chromium()
    browser_ok = bool(chromium_bin) or bool(pw_chromium_bin)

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
        "browser_rendering": {
            "playwright_module": playwright_ok,
            "browser_binary": browser_ok,
            "playwright_chromium_binary": bool(pw_chromium_bin),
            "system_browser_binary": bool(chromium_bin),
        },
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


def _parse_icc_profile(
    icc_bytes: bytes | None,
    *,
    png_has_srgb: bool = False,
    exif_colorspace: int | None = None,
) -> dict[str, Any]:
    """Pure-Python ICC profile / sRGB metadata classifier."""
    if icc_bytes:
        color_space_sig = ""
        desc = ""
        if len(icc_bytes) >= 128:
            color_space_sig = icc_bytes[16:20].decode("ascii", errors="ignore").strip()
            if len(icc_bytes) >= 132:
                tag_count = struct.unpack(">I", icc_bytes[128:132])[0]
                max_tags = min(tag_count, max(0, (len(icc_bytes) - 132) // 12))
                for idx in range(max_tags):
                    off_ent = 132 + idx * 12
                    sig = icc_bytes[off_ent : off_ent + 4]
                    if sig != b"desc":
                        continue
                    t_off, t_size = struct.unpack(">II", icc_bytes[off_ent + 4 : off_ent + 12])
                    if t_off + 8 <= len(icc_bytes) and t_size >= 8:
                        t_end = min(len(icc_bytes), t_off + t_size)
                        tag_data = icc_bytes[t_off:t_end]
                        tag_type = tag_data[:4]
                        if tag_type == b"desc" and len(tag_data) >= 12:
                            ascii_len = struct.unpack(">I", tag_data[8:12])[0]
                            raw_desc = tag_data[12 : 12 + min(ascii_len, len(tag_data) - 12)]
                            desc = raw_desc.split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()
                        elif tag_type == b"mluc" and len(tag_data) >= 16:
                            rec_count, rec_size = struct.unpack(">II", tag_data[8:16])
                            texts: list[str] = []
                            for ridx in range(min(rec_count, 8)):
                                r_off = 16 + ridx * rec_size
                                if rec_size >= 12 and r_off + 12 <= len(tag_data):
                                    s_len, s_off = struct.unpack(">II", tag_data[r_off + 4 : r_off + 12])
                                    if s_off + s_len <= len(tag_data):
                                        txt = tag_data[s_off : s_off + s_len].decode("utf-16-be", errors="ignore").strip("\x00 ").strip()
                                        if txt:
                                            texts.append(txt)
                            if texts:
                                desc = texts[0]
                    break

        probe_text = desc if desc else icc_bytes.decode("latin-1", errors="ignore")
        if color_space_sig.upper() == "CMYK":
            return {
                "status": "non_srgb",
                "is_srgb": False,
                "source": "icc_profile",
                "color_space": color_space_sig,
                "description": desc or "CMYK ICC profile",
            }
        if NON_SRGB_ICC_RE.search(probe_text):
            return {
                "status": "non_srgb",
                "is_srgb": False,
                "source": "icc_profile",
                "color_space": color_space_sig or "unknown",
                "description": desc or probe_text[:64].strip(),
            }
        if SRGB_ICC_RE.search(probe_text) and color_space_sig.upper() in ("", "RGB"):
            return {
                "status": "srgb_confirmed",
                "is_srgb": True,
                "source": "icc_profile",
                "color_space": color_space_sig or "RGB",
                "description": desc or "sRGB",
            }
        return {
            "status": "unrecognized",
            "is_srgb": False,
            "source": "icc_profile",
            "color_space": color_space_sig or "unknown",
            "description": desc,
        }

    if png_has_srgb:
        return {
            "status": "srgb_confirmed",
            "is_srgb": True,
            "source": "png_srgb_chunk",
            "color_space": "RGB",
            "description": "sRGB (PNG sRGB chunk)",
        }
    if exif_colorspace == 1:
        return {
            "status": "srgb_confirmed",
            "is_srgb": True,
            "source": "exif_colorspace",
            "color_space": "RGB",
            "description": "sRGB (EXIF ColorSpace=1)",
        }
    return {
        "status": "missing",
        "is_srgb": None,
        "source": "none",
        "color_space": "unknown",
        "description": "",
    }


def _is_lossless_image(path: Path, pil_format: str | None) -> bool:
    """Detect lossless formats (PNG, lossless VP8L WebP) vs lossy (JPEG, lossy VP8 WebP)."""
    fmt = (pil_format or "").upper()
    if fmt == "PNG":
        return True
    if fmt == "JPEG":
        return False
    if fmt == "WEBP":
        try:
            with path.open("rb") as fh:
                data = fh.read(4096)
        except OSError:
            return False
        if len(data) >= 20 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            off = 12
            while off + 8 <= len(data):
                fourcc = data[off : off + 4]
                size = struct.unpack("<I", data[off + 4 : off + 8])[0]
                if fourcc == b"VP8L":
                    return True
                if fourcc == b"VP8 ":
                    return False
                off += 8 + size + (size & 1)
        return False
    ext = path.suffix.lower()
    if ext == ".png":
        return True
    return False


def _check_dimensions_and_aspect(
    w: int,
    h: int,
    role: str,
    platform: str,
    min_edge: int,
    preset: dict[str, Any],
    findings: list[dict[str, str]],
) -> None:
    if platform == "taobao_pdp" and role == "pdp_callout" and w in (750, 790):
        if h > 1500:
            findings.append({
                "code": "TAOBAO_SLICE_HEIGHT_EXCEEDED",
                "detail": f"taobao_pdp pdp_callout slice height {h}px exceeds 1500px limit ({w}x{h}).",
            })
        elif h < 200:
            findings.append({
                "code": "RESOLUTION_TOO_LOW",
                "detail": f"taobao_pdp pdp_callout slice height {h}px < 200px minimum ({w}x{h}).",
            })
    elif min(w, h) < min_edge:
        findings.append({"code": "RESOLUTION_TOO_LOW", "detail": f"{w}x{h} short edge < {min_edge}px for {platform}/{role}."})

    if role == "white_bg_main" and preset.get("require_square_main") and w != h:
        findings.append({
            "code": "ASPECT_RATIO_MISMATCH",
            "detail": f"{platform} white_bg_main must be exact 1:1 square (got {w}x{h}).",
        })
        return
    allowed_ratios = SOCIAL_ASPECT_RATIOS.get(platform)
    if allowed_ratios and h > 0:
        actual = w / h
        if not any(abs(actual - (rw / rh)) / (rw / rh) <= 0.02 for rw, rh in allowed_ratios):
            opts = " or ".join(f"{rw}:{rh}" for rw, rh in allowed_ratios)
            findings.append({
                "code": "ASPECT_RATIO_MISMATCH",
                "detail": f"{platform} expects aspect ratio {opts} (±2%), got {w}x{h} ({actual:.4f}).",
            })


def _compute_fg_components(fg_mask: Any, w: int, h: int) -> tuple[tuple[int, int, int, int] | None, bool, int, int]:
    """Block-aggregate fg_mask onto <=256x256 grid and run 8-connected BFS in pure Python."""
    import numpy as np

    cell_h = max(1, math.ceil(h / 256))
    cell_w = max(1, math.ceil(w / 256))
    gh = math.ceil(h / cell_h)
    gw = math.ceil(w / cell_w)

    pad_h = gh * cell_h - h
    pad_w = gw * cell_w - w
    if pad_h or pad_w:
        padded = np.pad(fg_mask, ((0, pad_h), (0, pad_w)), mode="constant", constant_values=False)
    else:
        padded = fg_mask
    cell_counts = padded.reshape(gh, cell_h, gw, cell_w).sum(axis=(1, 3))
    nonzero_coords = np.argwhere(cell_counts > 0)
    if nonzero_coords.size == 0:
        return None, False, 0, 0

    counts_list = cell_counts.tolist()
    visited = [[False] * gw for _ in range(gh)]
    components: list[tuple[int, list[tuple[int, int]]]] = []
    neighbors = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

    for sr_np, sc_np in nonzero_coords:
        sr, sc = int(sr_np), int(sc_np)
        if visited[sr][sc]:
            continue
        visited[sr][sc] = True
        q: deque[tuple[int, int]] = deque([(sr, sc)])
        cells: list[tuple[int, int]] = []
        area = 0
        while q:
            r, c = q.popleft()
            cells.append((r, c))
            area += counts_list[r][c]
            for dr, dc in neighbors:
                nr, nc = r + dr, c + dc
                if 0 <= nr < gh and 0 <= nc < gw and not visited[nr][nc] and counts_list[nr][nc] > 0:
                    visited[nr][nc] = True
                    q.append((nr, nc))
        components.append((area, cells))

    largest_area = max(a for a, _ in components)
    min_rel_area = max(16.0, 0.02 * largest_area)
    min_abs_area = max(16.0, 0.0005 * w * h)
    substantive = [(a, cs) for a, cs in components if a >= min_rel_area and a >= min_abs_area]

    img_area = w * h
    fragmented_bypass = False
    if not substantive:
        all_cells = [cell for _, cs in components for cell in cs]
        total_all = sum(a for a, _ in components)
        if len(components) >= 2 and total_all / img_area < 0.005:
            tmp_mask = np.zeros((gh, gw), dtype=bool)
            for r, c in all_cells:
                tmp_mask[r, c] = True
            full_tmp = np.repeat(np.repeat(tmp_mask, cell_h, axis=0), cell_w, axis=1)[:h, :w]
            ys_all, xs_all = np.where(fg_mask & full_tmp)
            if ys_all.size > 0:
                ba = (int(xs_all.max()) - int(xs_all.min()) + 1) * (int(ys_all.max()) - int(ys_all.min()) + 1)
                if ba > 0 and total_all / ba < 0.02:
                    fragmented_bypass = True
        chosen = [max(components, key=lambda x: x[0])]
    else:
        chosen = substantive

    sub_cell_mask = np.zeros((gh, gw), dtype=bool)
    total_sub_area = 0
    for a, cs in chosen:
        total_sub_area += a
        for r, c in cs:
            sub_cell_mask[r, c] = True

    full_sub_mask = np.repeat(np.repeat(sub_cell_mask, cell_h, axis=0), cell_w, axis=1)[:h, :w]
    ys, xs = np.where(fg_mask & full_sub_mask)
    if ys.size == 0:
        return None, fragmented_bypass, 0, 0
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    bbox_area = (x1 - x0 + 1) * (y1 - y0 + 1)

    if (
        substantive
        and total_sub_area / img_area < 0.005
        and bbox_area > 0
        and total_sub_area / bbox_area < 0.02
    ):
        fragmented_bypass = True
        largest_area_comp, largest_cells = max(substantive, key=lambda x: x[0])
        lg_mask = np.zeros((gh, gw), dtype=bool)
        for r, c in largest_cells:
            lg_mask[r, c] = True
        full_lg_mask = np.repeat(np.repeat(lg_mask, cell_h, axis=0), cell_w, axis=1)[:h, :w]
        lys, lxs = np.where(fg_mask & full_lg_mask)
        if lys.size > 0:
            x0, y0, x1, y1 = int(lxs.min()), int(lys.min()), int(lxs.max()), int(lys.max())
        total_sub_area = largest_area_comp

    return (x0, y0, x1, y1), fragmented_bypass, total_sub_area, len(substantive)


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
        _check_dimensions_and_aspect(w, h, role, platform, min_edge, preset, findings)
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
        _check_dimensions_and_aspect(w, h, role, platform, min_edge, preset, findings)

        exif_cs: int | None = None
        try:
            ex = img.getexif()
            if ex:
                val = ex.get(0xA001)
                if val is None and hasattr(ex, "get_ifd"):
                    val = ex.get_ifd(0x8769).get(0xA001)
                if isinstance(val, int):
                    exif_cs = val
        except Exception:
            exif_cs = None
        icc_raw = img.info.get("icc_profile")
        if not isinstance(icc_raw, (bytes, bytearray)):
            icc_raw = None
        icc_info = _parse_icc_profile(
            bytes(icc_raw) if icc_raw else None,
            png_has_srgb=("srgb" in img.info),
            exif_colorspace=exif_cs,
        )
        if icc_info["status"] == "non_srgb":
            findings.append({
                "code": "NON_SRGB_ICC_PROFILE",
                "detail": f"Non-sRGB ICC profile detected ({icc_info['color_space']} / {icc_info['description']}); convert to sRGB.",
            })
        elif icc_info["status"] == "missing":
            warnings.append({
                "code": "MISSING_ICC_PROFILE",
                "detail": "No embedded ICC profile or PNG sRGB chunk found; embed sRGB profile for consistent rendering.",
            })
        elif icc_info["status"] == "unrecognized":
            warnings.append({
                "code": "UNRECOGNIZED_ICC_PROFILE",
                "detail": f"Embedded ICC profile could not be confirmed as sRGB ({icc_info['description'] or icc_info['color_space']}).",
            })

        is_lossless = _is_lossless_image(path, img.format)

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
            comp_median = [int(v) for v in np.median(ring, axis=0)]
            if is_lossless:
                med_floor = 255
                px_floor = 255
                ratio_limit = 0.005
            else:
                med_floor = 253
                px_floor = 252
                ratio_limit = 0.02
            impure_ratio = float(np.mean(np.any(opaque_ring < px_floor, axis=1)))
            comp_impure = float(np.mean(np.any(ring < px_floor, axis=1)))
            raw_tint_impure = False
            if raw_alpha_ring is not None and raw_rgb_ring is not None:
                visible_raw = raw_rgb_ring[raw_alpha_ring > 0]
                if visible_raw.size > 0 and (
                    int(np.min(np.median(visible_raw, axis=0))) < px_floor
                    or float(np.mean(np.any(visible_raw < px_floor, axis=1))) > ratio_limit
                ):
                    raw_tint_impure = True
            if raw_tint_impure or min(border_median) < med_floor or impure_ratio > ratio_limit or min(comp_median) < med_floor or comp_impure > ratio_limit:
                findings.append({
                    "code": "WHITE_BG_IMPURE",
                    "detail": (
                        f"Border median RGB={border_median} (composited={comp_median}), "
                        f"non-white ratio={max(impure_ratio, comp_impure):.3f} "
                        f"(mode={'lossless' if is_lossless else 'lossy'}, limit={ratio_limit}), "
                        f"raw_tint_impure={raw_tint_impure}."
                    ),
                })
            elif not is_lossless and (min(border_median) < 255 or min(comp_median) < 255):
                warnings.append({
                    "code": "WHITE_BG_NEAR_WHITE_LOSSY",
                    "detail": f"Lossy border median RGB={border_median} is slightly below 255 (within JPEG tolerance).",
                })

            fg_mask = np.any(rgb_arr < 245, axis=2)
            is_near_white = False
            active_mask = fg_mask
            if not np.any(fg_mask):
                soft_mask = np.any(rgb_arr < 254, axis=2)
                if np.any(soft_mask):
                    active_mask = soft_mask
                    is_near_white = True
                    warnings.append({
                        "code": "WHITE_ON_WHITE_LOW_CONTRAST",
                        "detail": "Near-white subject on white background detected; verify silhouette & contact shadow manually.",
                    })
                else:
                    active_mask = None
                    findings.append({
                        "code": "LOW_CONTRAST_SUBJECT",
                        "detail": "No non-white foreground pixels detected on white_bg_main.",
                    })
            if active_mask is not None:
                bbox, fragmented_bypass, _sub_area, _sub_cnt = _compute_fg_components(active_mask, w, h)
                if fragmented_bypass:
                    findings.append({
                        "code": "FRAGMENTED_SUBJECT_BYPASS",
                        "detail": "Sparse fragmented foreground dots detected across canvas; cannot substitute for a cohesive product subject.",
                    })
                if bbox is not None:
                    x0, y0, x1, y1 = bbox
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
        "icc_profile": icc_info,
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
    exclude_resolved = {
        p.resolve() for p in (grid_out, mobile_out) if p is not None and p.name.lower() in RESERVED_PREVIEW_NAMES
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
    valid_widths = {w for w, _ in valid_dims}
    if len(results) > 1 and len(valid_dims) > 1:
        if platform == "taobao_pdp" and role == "pdp_callout" and valid_widths.issubset({750, 790}):
            if len(valid_widths) > 1:
                batch_errors.append({
                    "code": "SIBLING_DIMENSION_MISMATCH",
                    "detail": f"Inconsistent Taobao slice widths across batch (do not mix 750px and 790px): {sorted(valid_widths)}.",
                })
        else:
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


def _norm_fmt(ext_or_fmt: str) -> str:
    s = ext_or_fmt.lower().lstrip(".")
    return "jpg" if s == "jpeg" else s


def verify_delivery(
    suite_path: Path,
    delivery_dir: Path,
    *,
    force_stdlib: bool = False,
) -> dict[str, Any]:
    """Verify delivered image files against an image_suite.json manifest."""
    if not suite_path.exists():
        return {
            "pass": False,
            "error": f"Suite file not found: {suite_path}",
            "errors": [{"code": "SUITE_NOT_FOUND", "detail": f"Suite file not found: {suite_path}"}],
            "warnings": [],
            "shots": [],
        }
    try:
        suite_obj = load_json_strict(suite_path.read_text(encoding="utf-8"))
    except (ValueError, json.JSONDecodeError) as exc:
        return {
            "pass": False,
            "error": f"Invalid JSON in {suite_path}: {exc}",
            "errors": [{"code": "INVALID_SUITE_JSON", "detail": str(exc)}],
            "warnings": [],
            "shots": [],
        }

    plan_res = analyze_image_suite(suite_obj, label=suite_path.name)
    errors: list[dict[str, str]] = [
        {"code": "INVALID_SUITE", "detail": e} for e in plan_res["errors"]
    ]
    warnings: list[dict[str, str]] = [
        {"code": "SUITE_WARNING", "detail": w} for w in plan_res["warnings"]
    ]
    if not isinstance(suite_obj, dict):
        return {"pass": False, "errors": errors, "warnings": warnings, "shots": []}

    if not delivery_dir.is_dir():
        errors.append({"code": "DELIVERY_DIR_NOT_FOUND", "detail": f"Delivery directory not found: {delivery_dir}"})
        return {
            "pass": False,
            "suite_id": suite_obj.get("suite_id"),
            "platform": suite_obj.get("platform"),
            "delivery_dir": str(delivery_dir),
            "layered": False,
            "expected_shots": len(suite_obj.get("shots", [])) if isinstance(suite_obj.get("shots"), list) else 0,
            "matched_shots": 0,
            "errors": errors,
            "warnings": warnings,
            "shots": [],
        }

    qa = suite_obj.get("qa_checklist")
    if isinstance(qa, dict):
        for k, v in sorted(qa.items()):
            if v is False:
                warnings.append({"code": "QA_CHECKLIST_INCOMPLETE", "detail": f"qa_checklist.{k} is false."})
    aa = suite_obj.get("anchor_approval")
    if isinstance(aa, dict) and aa.get("approved") is False:
        warnings.append({"code": "ANCHOR_APPROVAL_PENDING", "detail": "anchor_approval.approved is false."})

    present_layers = [delivery_dir / name for name in LAYERED_DELIVERY_SUBDIRS if (delivery_dir / name).is_dir()]
    collected: list[Path] = []
    if present_layers:
        for layer_dir in present_layers:
            for p in sorted(layer_dir.iterdir()):
                if p.is_file() and p.suffix.lower() in IMAGE_EXTS and p.name.lower() not in RESERVED_PREVIEW_NAMES:
                    collected.append(p)
    else:
        for p in sorted(delivery_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS and p.name.lower() not in RESERVED_PREVIEW_NAMES:
                collected.append(p)

    shots = suite_obj.get("shots") if isinstance(suite_obj.get("shots"), list) else []
    suite_platform = str(suite_obj.get("platform") or "amazon_us")
    suite_fmt = _norm_fmt(str(suite_obj.get("deliverable_format") or ""))
    matched_files: set[Path] = set()
    shot_results: list[dict[str, Any]] = []
    matched_count = 0

    for shot in shots:
        if not isinstance(shot, dict):
            continue
        sid = str(shot.get("id") or "")
        role = str(shot.get("role") or "scene_hero")
        exp_w = shot.get("width")
        exp_h = shot.get("height")
        exp_fmt = _norm_fmt(str(shot.get("deliverable_format") or suite_fmt))

        output_file = shot.get("output_file")
        if isinstance(output_file, str) and output_file.strip():
            norm_out = output_file.strip().replace("\\", "/")
            out_name = Path(norm_out).name
            matches = [
                p for p in collected
                if p.relative_to(delivery_dir).as_posix() == norm_out or p.name == out_name
            ]
        else:
            tok_re = re.compile(rf"(?<![A-Za-z0-9]){re.escape(sid)}(?![A-Za-z0-9])")
            matches = [p for p in collected if tok_re.search(p.stem)]

        if not matches:
            errors.append({
                "code": "MISSING_DELIVERABLE_FOR_SHOT",
                "detail": f"No deliverable image found for shot '{sid}'.",
            })
            shot_results.append({"id": sid, "role": role, "status": "missing", "files": []})
            continue
        if len(matches) > 1:
            rel_names = [p.relative_to(delivery_dir).as_posix() for p in matches]
            matched_files.update(matches)
            errors.append({
                "code": "DUPLICATE_DELIVERABLE_FOR_SHOT",
                "detail": f"Multiple deliverable images matched shot '{sid}': {rel_names}.",
            })
            shot_results.append({"id": sid, "role": role, "status": "duplicate", "files": rel_names})
            continue

        fp = matches[0]
        matched_files.add(fp)
        matched_count += 1
        rel_fp = fp.relative_to(delivery_dir).as_posix()
        probe_res = probe_single_image(fp, role=role, platform=suite_platform, force_stdlib=force_stdlib)
        shot_errs: list[dict[str, str]] = list(probe_res.get("errors", []))
        shot_warns: list[dict[str, str]] = list(probe_res.get("warnings", []))

        pw, ph = probe_res.get("width", 0), probe_res.get("height", 0)
        if pw > 0 and ph > 0 and is_strict_int(exp_w) and is_strict_int(exp_h):
            if pw != int(exp_w) or ph != int(exp_h):
                shot_errs.append({
                    "code": "MANIFEST_DIMENSION_MISMATCH",
                    "detail": f"Shot '{sid}' ({rel_fp}) expected {exp_w}x{exp_h}, got {pw}x{ph}.",
                })
        actual_fmt = _norm_fmt(fp.suffix)
        if exp_fmt and actual_fmt != exp_fmt:
            shot_errs.append({
                "code": "MANIFEST_FORMAT_MISMATCH",
                "detail": f"Shot '{sid}' ({rel_fp}) expected format '{exp_fmt}', got '{actual_fmt}'.",
            })

        errors.extend(shot_errs)
        warnings.extend(shot_warns)
        shot_results.append({
            "id": sid,
            "role": role,
            "file": rel_fp,
            "status": "ok" if not shot_errs else "failed",
            "probe": probe_res,
            "errors": shot_errs,
            "warnings": shot_warns,
        })

    for p in collected:
        if p not in matched_files:
            rel_fp = p.relative_to(delivery_dir).as_posix()
            errors.append({
                "code": "ORPHAN_DELIVERABLE_FILE",
                "detail": f"Deliverable file '{rel_fp}' does not match any shot in {suite_path.name}.",
            })

    return {
        "pass": len(errors) == 0,
        "suite_id": suite_obj.get("suite_id"),
        "platform": suite_platform,
        "delivery_dir": str(delivery_dir),
        "layered": bool(present_layers),
        "expected_shots": len(shots),
        "matched_shots": matched_count,
        "errors": errors,
        "warnings": warnings,
        "shots": shot_results,
    }


def scaffold_suite(
    platform: str,
    out_dir: Path,
    suite_id: str | None = None,
    *,
    force: bool = False,
) -> Path:
    out_path = out_dir / "image_suite.json"
    if out_path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing {out_path} without force=True (--force).")

    preset = PLATFORM_PRESETS[platform]
    sid = suite_id or f"{platform.upper()}_DEMO_SUITE"
    w, h = int(preset["width"]), int(preset["height"])
    if platform in CAROUSEL_PLATFORMS:
        ov_cover: dict[str, Any] = {
            "id": "OV01",
            "layer": "code_overlay",
            "role": "headline",
            "text": "Replace With Verified Hook",
            "claim_evidence": "spec_sheet",
            "safe_margin_pct": 8,
            "max_width_px": math.floor(w * 0.80),
            "auto_wrap": True,
        }
        ov_slide2: dict[str, Any] = {
            "id": "OV02",
            "layer": "code_overlay",
            "role": "callout",
            "text": "Replace With Verified Feature",
            "claim_evidence": "spec_sheet",
            "safe_margin_pct": 8,
            "max_width_px": math.floor(w * 0.80),
            "auto_wrap": True,
        }
        if platform == "tiktok_carousel":
            ov_cover["safe_bottom_px"] = 180
            ov_slide2["safe_bottom_px"] = 180
        shots = [
            {
                "id": "IMG01",
                "role": "carousel_slide",
                "capability": "image.brand_commercial",
                "aspect_ratio": preset["aspect_ratio"],
                "width": w,
                "height": h,
                "refs": ["refs/SKU-001_front.png"],
                "prompt": "Everyday candid cover photo of the matte slate grey SKU centered in clean natural 5500K window light on a matte countertop, grounded contact shadow, clear upper negative space reserved for vector headline overlay, zero baked-in text.",
                "text_overlays": [ov_cover],
                "est_cost": 0.05,
            },
            {
                "id": "IMG02",
                "role": "carousel_slide",
                "capability": "image.realism_reflock",
                "aspect_ratio": preset["aspect_ratio"],
                "width": w,
                "height": h,
                "refs": ["@shot:IMG01", "refs/SKU-001_front.png"],
                "prompt": "Everyday candid detail photo of the matte slate grey SKU on a light oak surface matching the cover lighting, neutral 5500K window light, strong dark contact shadow, clean uncluttered side negative space reserved for vector overlay text.",
                "text_overlays": [ov_slide2],
                "est_cost": 0.05,
            },
        ]
    else:
        shots = [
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
        ]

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
        "shots": shots,
        "budget_summary": {
            "image_est": 0.10,
            "total_est": 0.10,
            "cap_limit": 0.12,
            "require_user_approval_before_paid_run": True,
        },
        "qa_checklist": {k: False for k in sorted(REQUIRED_QA_KEYS)},
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Static e-commerce image QA, planning & scaffold toolkit.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_env = sub.add_parser("env", help="Probe local image & shaping environment.")
    p_env.add_argument("--json", action="store_true")

    p_plan = sub.add_parser("plan", help="Validate and summarize an image_suite.json file.")
    p_plan.add_argument("suite", help="Path to image_suite.json")
    p_plan.add_argument("--verify-delivery", default=None, help="Verify delivered images in directory against suite manifest.")
    p_plan.add_argument("--json", action="store_true")

    p_probe = sub.add_parser("probe", help="Inspect static image file or batch directory.")
    p_probe.add_argument("target", help="Image file or directory path")
    p_probe.add_argument("--role", choices=sorted(ALLOWED_ROLES), default="scene_hero")
    p_probe.add_argument("--platform", choices=sorted(PLATFORM_PRESETS.keys()), default="amazon_us")
    p_probe.add_argument("--grid", default=None, help="Output path for 6px-gap contact sheet grid")
    p_probe.add_argument("--mobile-preview", default=None, help="Output path for 375px-wide mobile squint preview")
    p_probe.add_argument("--suite", default=None, help="Suite manifest path (required when --verify-delivery is set)")
    p_probe.add_argument("--verify-delivery", action="store_true", help="Verify delivery directory against --suite manifest")
    p_probe.add_argument("--json", action="store_true")

    p_scaf = sub.add_parser("scaffold", help="Generate starter image_suite.json.")
    p_scaf.add_argument("--platform", choices=sorted(PLATFORM_PRESETS.keys()), default="amazon_us")
    p_scaf.add_argument("--out", required=True, help="Output directory")
    p_scaf.add_argument("--suite-id", default=None)
    p_scaf.add_argument("--force", action="store_true", help="Overwrite existing image_suite.json")

    args = parser.parse_args()
    if args.cmd == "env":
        print(json.dumps(_detect_env(), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "plan":
        fp = Path(args.suite)
        if not fp.exists():
            print(f"ERROR: file not found: {fp}", file=sys.stderr)
            return 1
        if args.verify_delivery:
            res = verify_delivery(fp, Path(args.verify_delivery))
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res.get("pass") else 1
        try:
            obj = load_json_strict(fp.read_text(encoding="utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: invalid JSON in {fp}: {exc}", file=sys.stderr)
            return 1
        res = analyze_image_suite(obj, label=fp.name)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1

    if args.cmd == "probe":
        if args.verify_delivery:
            if not args.suite:
                print("ERROR: --suite is required with --verify-delivery", file=sys.stderr)
                return 1
            res = verify_delivery(Path(args.suite), Path(args.target))
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res.get("pass") else 1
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
        try:
            out_path = scaffold_suite(args.platform, Path(args.out), args.suite_id, force=args.force)
        except FileExistsError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(str(out_path))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
