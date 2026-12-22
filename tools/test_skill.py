#!/usr/bin/env python3
"""Zero-binary regression test suite for ai-image-production & image_qa_kit.py.

Suite A (stdlib only): validator, SSOT contracts, CLI env/plan/scaffold, and deterministic double-build.
Suite B (Pillow + NumPy synthesized fixtures in tempdir; fails under --strict if missing).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
KIT_PATH = REPO_ROOT / "skill" / "ai-image-production" / "scripts" / "image_qa_kit.py"
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(KIT_PATH.parent))

import build_release  # noqa: E402
import image_qa_kit  # noqa: E402
import validate_skill  # noqa: E402


def _assert(cond: bool, msg: str, passed: list[int]) -> None:
    if not cond:
        raise AssertionError(msg)
    passed[0] += 1


def _copy_repo(dst: Path) -> None:
    shutil.copytree(REPO_ROOT / "skill", dst / "skill")
    shutil.copytree(REPO_ROOT / "evals", dst / "evals")


def run_suite_a(passed: list[int]) -> None:
    print("[Suite A] Validator, SSOT contracts, CLI env/plan/scaffold & deterministic build...")
    errs, warns = validate_skill.validate_repo(REPO_ROOT)
    _assert(not errs, f"Expected 0 errors, got {errs}", passed)
    _assert(not warns, f"Expected 0 warnings, got {warns}", passed)

    # CLI env check
    env_proc = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "env", "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    env_data = json.loads(env_proc.stdout)
    _assert(
        env_data["typography_routing"]["complex_rtl_thai"] in ("pillow_raqm", "chromium_html_png", "fail_closed_refuse"),
        f"Unexpected complex_rtl_thai routing: {env_data}",
        passed,
    )

    with tempfile.TemporaryDirectory() as td:
        base = Path(td)

        # CLI scaffold -> plan -> validate --suite
        scaf_dir = base / "scaf"
        scaf_proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "scaffold", "--platform", "amazon_us", "--out", str(scaf_dir)],
            capture_output=True,
            text=True,
            check=True,
        )
        scaf_file = Path(scaf_proc.stdout.strip())
        _assert(scaf_file.exists(), "scaffold did not create image_suite.json", passed)
        scaf_doc = json.loads(scaf_file.read_text(encoding="utf-8"))
        _assert(scaf_doc["benchmark_notes"]["pre_gen_checked"] is False, "scaffold must not pre-mark pre_gen_checked=true", passed)
        plan_proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "plan", str(scaf_file)],
            capture_output=True,
            text=True,
            check=False,
        )
        _assert(plan_proc.returncode == 0 and json.loads(plan_proc.stdout)["valid"] is True, f"plan failed: {plan_proc.stdout} {plan_proc.stderr}", passed)

        # Missing exclusion clause
        r1 = base / "no_excl"
        _copy_repo(r1)
        smd = r1 / "skill" / "ai-image-production" / "SKILL.md"
        txt = smd.read_text(encoding="utf-8")
        smd.write_text(txt.replace("Do NOT use for videos,", "Covers static assets;").replace("and do NOT use for company-private", "and"), encoding="utf-8")
        e1, _ = validate_skill.validate_repo(r1)
        _assert(any("exclusion boundary" in x for x in e1), f"Missing exclusion should fail: {e1}", passed)

        # SKILL.md > 80 lines warning
        r2 = base / "long_skill"
        _copy_repo(r2)
        smd2 = r2 / "skill" / "ai-image-production" / "SKILL.md"
        smd2.write_text(smd2.read_text(encoding="utf-8") + ("\n" * 40), encoding="utf-8")
        e2, w2 = validate_skill.validate_repo(r2)
        _assert(not e2, f"Expected 0 errors on >80 lines test, got {e2}", passed)
        _assert(any("recommended <= 80" in x for x in w2), f"Expected >80 line warning, got {w2}", passed)

        # image_suite mutations
        suite_src = json.loads((REPO_ROOT / "skill" / "ai-image-production" / "assets" / "templates" / "image_suite.template.json").read_text(encoding="utf-8"))

        def _make_3hop(d: dict) -> None:
            s2 = copy.deepcopy(d["shots"][1])
            s2["id"] = "IMG04"
            s2["refs"] = ["@shot:IMG02"]
            s3 = copy.deepcopy(d["shots"][1])
            s3["id"] = "IMG05"
            s3["refs"] = ["@shot:IMG04"]
            d["shots"].extend([s2, s3])
            d["budget_summary"]["image_est"] = 0.25
            d["budget_summary"]["total_est"] = 0.25
            d["budget_summary"]["cap_limit"] = 0.30

        def _make_cycle(d: dict) -> None:
            d["shots"][0]["refs"] = ["@shot:IMG02"]

        for label, mutate, expected_sub in [
            ("banned_unbranded", lambda d: d["shots"][0].__setitem__("prompt", d["shots"][0]["prompt"] + " unbranded bottle"), "banned stem"),
            ("banned_warm_golden", lambda d: d["shots"][0].__setitem__("prompt", d["shots"][0]["prompt"] + " warm golden glow"), "banned stem"),
            ("video_cap", lambda d: d["capability_bindings"].__setitem__("video.i2v_workhorse", ["p:v"]), "ONLY image.*"),
            ("approval_false", lambda d: d["budget_summary"].__setitem__("require_user_approval_before_paid_run", False), "strictly be true"),
            ("bad_colorspace", lambda d: d.__setitem__("color_space", "CMYK"), "color_space"),
            ("bad_budget_sum", lambda d: d["budget_summary"].__setitem__("image_est", 9.99), "image_est"),
            ("missing_shot_ref", lambda d: d["shots"][1].__setitem__("refs", ["@shot:IMG99"]), "missing '@shot:IMG99'"),
            ("missing_cap_binding", lambda d: d["capability_bindings"].pop("image.dense_text"), "missing from capability_bindings"),
            ("missing_qa_key", lambda d: d["qa_checklist"].pop("logo_2x_verified"), "missing required keys"),
            ("white_bg_overlay", lambda d: d["shots"][0].__setitem__("text_overlays", [{"id": "X", "text": "SALE"}]), "empty text_overlays"),
            ("non_us_imperial", lambda d: d["market_context"].__setitem__("target_country", "DE"), "imperial unit_system forbidden"),
            ("overlay_overflow", lambda d: d["shots"][1]["text_overlays"][0].__setitem__("max_width_px", 1950), "exceeds 90% width limit"),
            ("missing_claim_evidence", lambda d: d["shots"][1]["text_overlays"][0].pop("claim_evidence"), "claim_evidence"),
            ("pct_claim_no_evidence", lambda d: d["shots"][1]["text_overlays"][0].update({"text": "99% Pure", "claim_evidence": ""}), "claim_evidence"),
            ("zh_ml_claim_no_evidence", lambda d: d["shots"][1]["text_overlays"][0].update({"text": "容量500ml", "claim_evidence": ""}), "claim_evidence"),
            ("three_hop_chain", _make_3hop, "exceeds max 2-hop"),
            ("circular_ref", _make_cycle, "circular @shot reference"),
        ]:
            mut = copy.deepcopy(suite_src)
            mutate(mut)
            me: list[str] = []
            validate_skill._validate_image_suite(mut, me, label=label)
            _assert(any(expected_sub in x for x in me), f"Mutation {label} should fail with {expected_sub!r}, got {me}", passed)

        # trigger_suite mutations
        trig_src = json.loads((REPO_ROOT / "evals" / "trigger_suite.json").read_text(encoding="utf-8"))

        for label, fn, expected_sub in [
            ("short", lambda arr: arr[:15], ">= 16"),
            ("dup_id", lambda arr: (arr[1].__setitem__("id", arr[0]["id"]), arr)[1], "duplicate id"),
            ("no_regression", lambda arr: [x.__setitem__("category", "positive") for x in arr if x["category"] == "regression"] and arr, "missing categories"),
            ("empty_inc", lambda arr: (arr[0].__setitem__("must_include_concepts", []), arr)[1], "must_include_concepts"),
            ("empty_avoid", lambda arr: (arr[0].__setitem__("must_avoid", []), arr)[1], "must_avoid"),
            ("all_none", lambda arr: [x.__setitem__("expected_route", "none") for x in arr] and arr, "positive ai-image-production"),
        ]:
            mut = copy.deepcopy(trig_src)
            res_arr = fn(mut)
            et: list[str] = []
            validate_skill._validate_trigger_suite(res_arr, et)
            _assert(any(expected_sub in x for x in et), f"Trigger mutation {label} failed: {et}", passed)

        # Deterministic double-build SHA-256 test
        rb = base / "build_repo"
        _copy_repo(rb)
        rc1 = build_release.build_release(rb, "0.3.2-beta")
        h1 = build_release.sha256_file(rb / "dist" / "ai-image-production-v0.3.2-beta.zip")
        hs1 = build_release.sha256_file(rb / "dist" / "ai-image-production-v0.3.2-beta.skill")
        hl1 = build_release.sha256_file(rb / "dist" / "ai-image-production.zip")
        rc2 = build_release.build_release(rb, "0.3.2-beta")
        h2 = build_release.sha256_file(rb / "dist" / "ai-image-production-v0.3.2-beta.zip")
        _assert(rc1 == 0 and rc2 == 0, "Double build failed", passed)
        _assert(h1 == hs1 == hl1 == h2, f"Deterministic SHA-256 mismatch: {h1} {hs1} {hl1} {h2}", passed)

        # CODE-09: evals/ secret, host path, and local blocklist scanning
        r_ev_sec = base / "evals_secret"
        _copy_repo(r_ev_sec)
        fake_key = "sk-" + "A" * 24
        (r_ev_sec / "evals" / "leak.txt").write_text(f"token={fake_key}\n", encoding="utf-8")
        e_sec, _ = validate_skill.validate_repo(r_ev_sec)
        _assert(any("Potential plaintext secret" in x and "evals" in x for x in e_sec), f"evals secret leak missed: {e_sec}", passed)

        r_ev_path = base / "evals_hostpath"
        _copy_repo(r_ev_path)
        fake_hp = "C:\\" + "Users" + "\\alice\\secret.json"
        (r_ev_path / "evals" / "path_leak.txt").write_text(fake_hp, encoding="utf-8")
        e_hp, _ = validate_skill.validate_repo(r_ev_path)
        _assert(any("Potential host path" in x and "evals" in x for x in e_hp), f"evals host path leak missed: {e_hp}", passed)

        r_ev_bl = base / "evals_blocklist"
        _copy_repo(r_ev_bl)
        (r_ev_bl / ".local-blocklist.txt").write_text("SECRETPRIVTERM\n", encoding="utf-8")
        (r_ev_bl / "evals" / "bl_leak.txt").write_text("mention SECRETPRIVTERM here\n", encoding="utf-8")
        e_bl, _ = validate_skill.validate_repo(r_ev_bl)
        _assert(any("Blocked private term" in x and "evals" in x for x in e_bl), f"evals blocklist leak missed: {e_bl}", passed)

        r_ev_in_skill = base / "evals_in_skill"
        _copy_repo(r_ev_in_skill)
        (r_ev_in_skill / "skill" / "ai-image-production" / "evals").mkdir()
        e_ins, _ = validate_skill.validate_repo(r_ev_in_skill)
        _assert(any("must NOT contain an evals/" in x for x in e_ins), f"skill/evals forbidden check broke: {e_ins}", passed)

        # CODE-10: _detect_env() Playwright Chromium binary detection
        pw_empty = base / "pw_empty"
        pw_empty.mkdir()
        with mock.patch.dict(os.environ, {"PLAYWRIGHT_BROWSERS_PATH": str(pw_empty)}), mock.patch.object(image_qa_kit.shutil, "which", return_value=None):
            env_none = image_qa_kit._detect_env()
            br_none = env_none["browser_rendering"]
            _assert(
                "playwright_module" in br_none
                and br_none["browser_binary"] is False
                and br_none["playwright_chromium_binary"] is False
                and br_none["system_browser_binary"] is False,
                f"Expected no browser binary: {env_none}",
                passed,
            )

        pw_hit = base / "pw_hit"
        fake_chrome = pw_hit / "chromium-1148" / "chrome-win" / "chrome.exe"
        fake_chrome.parent.mkdir(parents=True, exist_ok=True)
        fake_chrome.write_bytes(b"MZ")
        with mock.patch.dict(os.environ, {"PLAYWRIGHT_BROWSERS_PATH": str(pw_hit)}), mock.patch.object(image_qa_kit.shutil, "which", return_value=None):
            env_hit = image_qa_kit._detect_env()
            br_hit = env_hit["browser_rendering"]
            _assert(
                br_hit["browser_binary"] is True
                and br_hit["playwright_chromium_binary"] is True
                and br_hit["system_browser_binary"] is False,
                f"Expected Playwright Chromium hit: {env_hit}",
                passed,
            )

        # CODE-10: Multi-SKU-safe star-anchor & anchor_approval
        msku_ok = copy.deepcopy(suite_src)
        msku_ok["shots"][0]["item_id"] = "SKU-A"
        msku_ok["shots"][1]["item_id"] = "SKU-B"
        msku_ok["shots"][1]["refs"] = ["@shot:IMG01"]  # flat 1-hop fan-out from depth-0 anchor
        msku_ok["anchor_approval"] = {"anchor_shot_id": "IMG01", "approved": True}
        msku_ok["per_sku_anchors"] = {"SKU-A": "IMG01"}
        r_msku_ok = image_qa_kit.analyze_image_suite(msku_ok, label="msku_ok")
        _assert(r_msku_ok["valid"] is True, f"Valid multi-SKU fan-out failed: {r_msku_ok}", passed)

        msku_bad_chain = copy.deepcopy(suite_src)
        s_a1 = copy.deepcopy(msku_bad_chain["shots"][1])
        s_a1["id"] = "IMG04"
        s_a1["item_id"] = "SKU-A"
        s_a1["refs"] = ["@shot:IMG01"]
        s_b1 = copy.deepcopy(msku_bad_chain["shots"][1])
        s_b1["id"] = "IMG05"
        s_b1["item_id"] = "SKU-B"
        s_b1["refs"] = ["@shot:IMG04"]
        msku_bad_chain["shots"][0]["item_id"] = "SKU-A"
        msku_bad_chain["shots"].extend([s_a1, s_b1])
        msku_bad_chain["budget_summary"]["image_est"] = 0.25
        msku_bad_chain["budget_summary"]["total_est"] = 0.25
        msku_bad_chain["budget_summary"]["cap_limit"] = 0.30
        r_msku_bad = image_qa_kit.analyze_image_suite(msku_bad_chain, label="msku_bad")
        _assert(any("sequential multi-SKU chaining" in e for e in r_msku_bad["errors"]), f"Cross-SKU chaining missed: {r_msku_bad}", passed)

        msku_bad_anchor = copy.deepcopy(suite_src)
        msku_bad_anchor["anchor_approval"] = {"anchor_shot_id": "IMG99", "approved": False}
        msku_bad_anchor["per_sku_anchors"] = {"SKU-A": "IMG02"}  # depth 1, must be depth 0
        r_bad_anc = image_qa_kit.analyze_image_suite(msku_bad_anchor, label="bad_anc")
        _assert(
            any("anchor_shot_id" in e for e in r_bad_anc["errors"]) and any("depth-0" in e for e in r_bad_anc["errors"]),
            f"Bad anchor_approval/per_sku_anchors missed: {r_bad_anc}",
            passed,
        )

        # CODE-10: Bundle-price minor-unit arithmetic (USD & JPY)
        pr_usd_ok = copy.deepcopy(suite_src)
        pr_usd_ok["pricing"] = {"unit_price": 19.99, "quantity": 3, "shipping_min": 0, "displayed_total": 59.97}
        _assert(image_qa_kit.analyze_image_suite(pr_usd_ok)["valid"] is True, "Valid USD bundle failed", passed)

        pr_usd_bad = copy.deepcopy(suite_src)
        pr_usd_bad["pricing"] = {"unit_price": 19.99, "quantity": 3, "shipping_min": 0, "displayed_total": 59.98}
        r_usd_bad = image_qa_kit.analyze_image_suite(pr_usd_bad)
        _assert(any("BUNDLE_PRICE_MISMATCH" in e for e in r_usd_bad["errors"]), f"USD 1-cent mismatch missed: {r_usd_bad}", passed)

        pr_jpy_ok = copy.deepcopy(suite_src)
        pr_jpy_ok["market_context"]["currency"] = "JPY"
        pr_jpy_ok["price_bundles"] = [
            {
                "unit_price": 1980,
                "quantity": 2,
                "shipping_min": 500,
                "shipping_max": 800,
                "displayed_min": 4460,
                "displayed_max": 4760,
                "tax_included": True,
            }
        ]
        r_jpy_ok = image_qa_kit.analyze_image_suite(pr_jpy_ok)
        _assert(r_jpy_ok["valid"] is True and not r_jpy_ok["warnings"], f"Valid JPY range failed: {r_jpy_ok}", passed)

        pr_jpy_notax = copy.deepcopy(pr_jpy_ok)
        pr_jpy_notax["price_bundles"][0].pop("tax_included")
        r_jpy_nt = image_qa_kit.analyze_image_suite(pr_jpy_notax)
        _assert(r_jpy_nt["valid"] is True and any("tax_note" in w for w in r_jpy_nt["warnings"]), f"Missing tax_note warning missed: {r_jpy_nt}", passed)

        pr_jpy_frac = copy.deepcopy(suite_src)
        pr_jpy_frac["shots"][1]["text_overlays"][0]["price_calc"] = {
            "currency": "JPY",
            "unit_price": 1000,
            "quantity": 1,
            "shipping_min": 0,
            "displayed_total": 1000.5,
        }
        r_jpy_frac = image_qa_kit.analyze_image_suite(pr_jpy_frac)
        _assert(any("BUNDLE_PRICE_MISMATCH" in e for e in r_jpy_frac["errors"]), f"Fractional JPY missed: {r_jpy_frac}", passed)

        # CODE-10: Carousel scaffold & --force
        for c_plat in ("xiaohongshu", "ig_carousel", "tiktok_carousel"):
            c_dir = base / f"scaf_{c_plat}"
            cp = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "scaffold", "--platform", c_plat, "--out", str(c_dir)],
                capture_output=True,
                text=True,
                check=True,
            )
            c_file = Path(cp.stdout.strip())
            c_doc = json.loads(c_file.read_text(encoding="utf-8"))
            _assert(
                all(s["role"] == "carousel_slide" for s in c_doc["shots"])
                and c_doc["benchmark_notes"]["pre_gen_checked"] is False,
                f"Carousel scaffold bad for {c_plat}: {c_doc}",
                passed,
            )
            if c_plat == "tiktok_carousel":
                _assert(
                    c_doc["shots"][0]["text_overlays"][0].get("safe_bottom_px") == 180,
                    f"TikTok carousel missing safe_bottom_px=180: {c_doc}",
                    passed,
                )
            p_chk = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "plan", str(c_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            _assert(p_chk.returncode == 0 and json.loads(p_chk.stdout)["valid"] is True, f"Carousel plan failed for {c_plat}: {p_chk.stdout}", passed)

        # Refuse overwrite without --force, succeed with --force
        no_force = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "scaffold", "--platform", "amazon_us", "--out", str(scaf_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        _assert(no_force.returncode == 1 and "without force" in no_force.stderr, f"Expected overwrite refusal: {no_force.returncode} {no_force.stderr}", passed)
        with_force = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "scaffold", "--platform", "xiaohongshu", "--out", str(scaf_dir), "--force"],
            capture_output=True,
            text=True,
            check=False,
        )
        _assert(with_force.returncode == 0, f"Expected --force overwrite success: {with_force.stderr}", passed)
        _assert(json.loads(scaf_file.read_text(encoding="utf-8"))["platform"] == "xiaohongshu", "--force did not overwrite", passed)

    print(f"  PASS: Suite A ({passed[0]} assertions verified).")


def run_suite_b(passed: list[int], strict: bool) -> int:
    try:
        from PIL import Image, ImageDraw
        import numpy as np  # noqa: F401
    except Exception as exc:
        if strict:
            raise AssertionError(f"--strict requires Pillow + NumPy for Suite B: {exc}")
        print(f"  SKIP: Suite B (Pillow/NumPy unavailable: {exc})")
        return 1

    print("[Suite B] Synthesizing zero-binary Pillow/NumPy image QA fixtures...")
    before = passed[0]
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)

        def _make_white_bg(name: str, size: tuple[int, int], bg_rgb: tuple[int, int, int], box_frac: float, color=(40, 44, 52), mode="RGB") -> Path:
            im = Image.new("RGB", size, bg_rgb)
            dr = ImageDraw.Draw(im)
            w, h = size
            bh = int(round(h * box_frac))
            bw = int(round(w * min(0.55, box_frac * 0.6)))
            x0, y0 = (w - bw) // 2, (h - bh) // 2
            dr.rectangle([x0, y0, x0 + bw, y0 + bh], fill=color)
            out = d / name
            if mode == "CMYK":
                im.convert("CMYK").save(out, format="JPEG", quality=92)
            else:
                im.save(out)
            return out

        # 1. Valid 2000x2000 Amazon white_bg_main (86% height)
        f_ok = _make_white_bg("ok_2000.png", (2000, 2000), (255, 255, 255), 0.86)
        r_ok = image_qa_kit.probe_single_image(f_ok, role="white_bg_main", platform="amazon_us")
        _assert(r_ok["pass"] is True and r_ok["subject_occupancy"] >= 0.85, f"Valid Amazon main failed: {r_ok}", passed)

        # 2. Impure gray background #EBEBEB
        f_gray = _make_white_bg("gray.png", (1200, 1200), (235, 235, 235), 0.86)
        r_gray = image_qa_kit.probe_single_image(f_gray, role="white_bg_main", platform="amazon_us")
        _assert(any(e["code"] == "WHITE_BG_IMPURE" for e in r_gray["errors"]), f"Gray bg should fail: {r_gray}", passed)

        # 3. Clipped product touching outer edge
        f_clip = _make_white_bg("clipped.png", (1200, 1200), (255, 255, 255), 0.995)
        r_clip = image_qa_kit.probe_single_image(f_clip, role="white_bg_main", platform="amazon_us")
        _assert(any(e["code"] == "SUBJECT_CLIPPED" for e in r_clip["errors"]), f"Clipped should fail: {r_clip}", passed)

        # 4. Tiny 35% subject
        f_tiny = _make_white_bg("tiny.png", (1200, 1200), (255, 255, 255), 0.35)
        r_tiny = image_qa_kit.probe_single_image(f_tiny, role="white_bg_main", platform="amazon_us")
        _assert(any(e["code"] == "SUBJECT_OCCUPANCY_OUT_OF_RANGE" for e in r_tiny["errors"]), f"Tiny should fail: {r_tiny}", passed)

        # 5. Pure white image (no visible dark subject)
        f_blank = d / "blank.png"
        Image.new("RGB", (1200, 1200), (255, 255, 255)).save(f_blank)
        r_blank = image_qa_kit.probe_single_image(f_blank, role="white_bg_main", platform="amazon_us")
        _assert(any(e["code"] == "LOW_CONTRAST_SUBJECT" for e in r_blank["errors"]), f"Blank should fail: {r_blank}", passed)

        # 6. CMYK JPEG
        f_cmyk = _make_white_bg("cmyk.jpg", (1200, 1200), (255, 255, 255), 0.86, mode="CMYK")
        r_cmyk = image_qa_kit.probe_single_image(f_cmyk, role="white_bg_main", platform="amazon_us")
        _assert(any(e["code"] == "CMYK_FORBIDDEN" for e in r_cmyk["errors"]), f"CMYK should fail: {r_cmyk}", passed)

        # 7. Undersized 600x600 Amazon main
        f_small = _make_white_bg("small.png", (600, 600), (255, 255, 255), 0.86)
        r_small = image_qa_kit.probe_single_image(f_small, role="white_bg_main", platform="amazon_us")
        _assert(any(e["code"] == "RESOLUTION_TOO_LOW" for e in r_small["errors"]), f"Undersized should fail: {r_small}", passed)

        # 8. 3-SKU batch with 6px contact grid & 375px mobile preview
        bdir = d / "batch"
        bdir.mkdir()
        for idx, col in enumerate(((40, 44, 52), (139, 90, 43), (110, 133, 155)), start=1):
            im = Image.new("RGB", (1000, 1000), (255, 255, 255))
            ImageDraw.Draw(im).rectangle([250, 70, 750, 930], fill=col)
            im.save(bdir / f"sku_{idx}.png")
        grid_p = d / "contact.jpg"
        mob_p = d / "mobile.jpg"
        b_res = image_qa_kit.probe_target(bdir, role="white_bg_main", platform="amazon_us", grid_out=grid_p, mobile_out=mob_p)
        _assert(b_res["pass"] is True and grid_p.exists() and mob_p.exists(), f"Batch probe failed: {b_res}", passed)
        _assert(b_res["contact_grid"]["gap_px"] == 6, "Contact grid gap must be 6px", passed)
        with Image.open(mob_p) as mim:
            _assert(mim.width == 375, f"Mobile preview width expected 375, got {mim.width}", passed)

        # 9. Mismatched sibling dimensions MUST fail batch pass
        mdir = d / "mismatch"
        mdir.mkdir()
        Image.new("RGB", (1000, 1000), (240, 240, 240)).save(mdir / "a.png")
        Image.new("RGB", (800, 1200), (240, 240, 240)).save(mdir / "b.png")
        m_res = image_qa_kit.probe_target(mdir, role="scene_hero", platform="shopify_dtc")
        _assert(
            m_res["pass"] is False and any(w["code"] == "SIBLING_DIMENSION_MISMATCH" for w in m_res["batch_errors"]),
            f"Should fail mismatch: {m_res}",
            passed,
        )

        # 10. Transparent RGBA border + gray opaque border MUST still flag WHITE_BG_IMPURE
        f_rgba = d / "transp.png"
        rgba = Image.new("RGBA", (1200, 1200), (220, 220, 220, 255))
        ImageDraw.Draw(rgba).rectangle([0, 0, 80, 80], fill=(255, 255, 255, 0))
        ImageDraw.Draw(rgba).rectangle([280, 90, 920, 1110], fill=(30, 30, 35, 255))
        rgba.save(f_rgba)
        r_rgba = image_qa_kit.probe_single_image(f_rgba, role="white_bg_main", platform="amazon_us")
        _assert(any(w["code"] == "TRANSPARENT_BG_ON_WHITE_MAIN" for w in r_rgba["warnings"]), f"RGBA border should warn: {r_rgba}", passed)
        _assert(any(e["code"] == "WHITE_BG_IMPURE" for e in r_rgba["errors"]), f"Opaque gray ring must not bypass WHITE_BG_IMPURE: {r_rgba}", passed)

        # 11. Amazon 80% occupancy and 1:2 aspect ratio MUST fail
        f_80 = _make_white_bg("occ_80.png", (1200, 1200), (255, 255, 255), 0.80)
        r_80 = image_qa_kit.probe_single_image(f_80, role="white_bg_main", platform="amazon_us")
        _assert(r_80["pass"] is False and any(e["code"] == "BELOW_AMAZON_85_FLOOR" for e in r_80["errors"]), f"Amazon 80% must fail: {r_80}", passed)

        f_rect = _make_white_bg("rect_1x2.png", (1050, 1000), (255, 255, 255), 0.86)
        r_rect = image_qa_kit.probe_single_image(f_rect, role="white_bg_main", platform="amazon_us")
        _assert(r_rect["pass"] is False and any(e["code"] == "ASPECT_RATIO_MISMATCH" for e in r_rect["errors"]), f"Amazon 1050x1000 must fail: {r_rect}", passed)

        # 12. Same-dir grid/mobile preview MUST NOT self-consume or overwrite input
        sdir = d / "samedir"
        sdir.mkdir()
        src1 = sdir / "a.png"
        src2 = sdir / "b.png"
        Image.new("RGB", (1000, 1000), (255, 255, 255)).save(src1)
        ImageDraw.Draw(Image.open(src1))
        im1 = Image.new("RGB", (1000, 1000), (255, 255, 255))
        ImageDraw.Draw(im1).rectangle([250, 70, 750, 930], fill=(40, 44, 52))
        im1.save(src1)
        im1.save(src2)
        sd_grid = sdir / "qa_grid.jpg"
        sd_mob = sdir / "mobile_375_preview.jpg"
        sd1 = image_qa_kit.probe_target(sdir, role="white_bg_main", platform="amazon_us", grid_out=sd_grid, mobile_out=sd_mob)
        sd2 = image_qa_kit.probe_target(sdir, role="white_bg_main", platform="amazon_us", grid_out=sd_grid, mobile_out=sd_mob)
        _assert(sd1["pass"] is True and sd1["count"] == 2 and sd2["pass"] is True and sd2["count"] == 2, f"Same-dir re-run self-consumed: {sd1} / {sd2}", passed)
        ow_res = image_qa_kit.probe_target(src1, role="white_bg_main", platform="amazon_us", grid_out=src1)
        _assert(ow_res["pass"] is False and "OUTPUT_OVERWRITES_INPUT" in str(ow_res.get("error", "")), f"Should block file overwrite: {ow_res}", passed)
        ow_dir = image_qa_kit.probe_target(sdir, role="white_bg_main", platform="amazon_us", grid_out=src1)
        _assert(ow_dir["pass"] is False and "OUTPUT_OVERWRITES_INPUT" in str(ow_dir.get("error", "")), f"Should block dir overwrite: {ow_dir}", passed)

        # 13. Corrupt file must not crash batch & stdlib WebP fallback catches small WebP
        bad_dir = d / "corrupt_batch"
        bad_dir.mkdir()
        im1.save(bad_dir / "good.png")
        (bad_dir / "broken.png").write_bytes(b"not a valid png")
        cb_res = image_qa_kit.probe_target(bad_dir, role="white_bg_main", platform="amazon_us")
        _assert(cb_res["pass"] is False and cb_res["count"] == 2, f"Corrupt file broke batch: {cb_res}", passed)
        _assert(any(e["code"] == "CORRUPT_OR_UNSUPPORTED_IMAGE" for r in cb_res["results"] for e in r["errors"]), f"Missing corrupt error: {cb_res}", passed)

        small_webp = d / "small.webp"
        Image.new("RGB", (400, 400), (255, 255, 255)).save(small_webp, format="WEBP")
        sw_res = image_qa_kit.probe_single_image(small_webp, role="white_bg_main", platform="amazon_us", force_stdlib=True)
        _assert(sw_res["pass"] is False and sw_res["width"] == 400 and any(e["code"] == "RESOLUTION_TOO_LOW" for e in sw_res["errors"]), f"Stdlib WebP fallback failed: {sw_res}", passed)
        bad_hdr = image_qa_kit.probe_single_image(bad_dir / "broken.png", role="white_bg_main", platform="amazon_us", force_stdlib=True)
        _assert(bad_hdr["pass"] is False and any(e["code"] == "CORRUPT_OR_UNSUPPORTED_IMAGE" for e in bad_hdr["errors"]), f"Stdlib corrupt check failed: {bad_hdr}", passed)

        # 14. Near-white product 20% occupancy (248 and 252) warns AND fails occupancy floor; low-alpha gray border fails WHITE_BG_IMPURE
        for nw_val in (248, 252):
            nw = d / f"near_white_{nw_val}.png"
            im_nw = Image.new("RGB", (1000, 1000), (255, 255, 255))
            ImageDraw.Draw(im_nw).rectangle([420, 400, 580, 600], fill=(nw_val, nw_val, nw_val))
            im_nw.save(nw)
            r_nw = image_qa_kit.probe_single_image(nw, role="white_bg_main", platform="amazon_us")
            _assert(any(w["code"] == "WHITE_ON_WHITE_LOW_CONTRAST" for w in r_nw["warnings"]), f"Near-white {nw_val} should warn: {r_nw}", passed)
            _assert(r_nw["pass"] is False and any(e["code"] == "SUBJECT_OCCUPANCY_OUT_OF_RANGE" for e in r_nw["errors"]), f"Near-white {nw_val} 20% must fail occupancy: {r_nw}", passed)

        for sg_name, sg_rgba in [("semi_transp_gray_128.png", (120, 120, 120, 128)), ("semi_transp_gray_32.png", (230, 230, 230, 32))]:
            st_gray = d / sg_name
            im_sg = Image.new("RGBA", (1000, 1000), sg_rgba)
            ImageDraw.Draw(im_sg).rectangle([250, 70, 750, 930], fill=(40, 40, 45, 255))
            im_sg.save(st_gray)
            r_sg = image_qa_kit.probe_single_image(st_gray, role="white_bg_main", platform="amazon_us")
            _assert(r_sg["pass"] is False and any(e["code"] == "WHITE_BG_IMPURE" for e in r_sg["errors"]), f"Semi-transparent gray {sg_rgba} must fail: {r_sg}", passed)

        # 15. CODE-10: ICC profile parsing (sRGB confirmed vs Display P3 vs AdobeRGB1998 mluc vs missing)
        def _build_icc(desc_text: str, color_space: bytes = b"RGB ", use_mluc: bool = False) -> bytes:
            if use_mluc:
                u16 = desc_text.encode("utf-16-be")
                tag = b"mluc" + b"\x00\x00\x00\x00" + struct.pack(">II", 1, 12) + b"enUS" + struct.pack(">II", len(u16), 28) + u16
            else:
                asc = desc_text.encode("ascii") + b"\x00"
                tag = b"desc" + b"\x00\x00\x00\x00" + struct.pack(">I", len(asc)) + asc + b"\x00" * 16
            tag_off = 128 + 4 + 12
            total_len = tag_off + len(tag)
            hdr = bytearray(128)
            hdr[0:4] = struct.pack(">I", total_len)
            hdr[16:20] = color_space
            hdr[20:24] = b"XYZ "
            hdr[36:40] = b"acsp"
            table = struct.pack(">I", 1) + b"desc" + struct.pack(">II", tag_off, len(tag))
            return bytes(hdr) + table + tag

        _assert(any(w["code"] == "MISSING_ICC_PROFILE" for w in r_ok["warnings"]), f"Missing ICC should warn: {r_ok}", passed)

        f_srgb = d / "srgb_ok.png"
        im_srgb = Image.new("RGB", (1200, 1200), (255, 255, 255))
        ImageDraw.Draw(im_srgb).rectangle([300, 84, 900, 1116], fill=(40, 44, 52))
        im_srgb.save(f_srgb, icc_profile=_build_icc("sRGB IEC61966-2.1"))
        r_srgb = image_qa_kit.probe_single_image(f_srgb, role="white_bg_main", platform="amazon_us")
        _assert(
            r_srgb["pass"] is True
            and r_srgb["icc_profile"]["status"] == "srgb_confirmed"
            and not any(w["code"] == "MISSING_ICC_PROFILE" for w in r_srgb["warnings"]),
            f"sRGB ICC should pass cleanly: {r_srgb}",
            passed,
        )

        f_p3 = d / "display_p3.png"
        im_srgb.save(f_p3, icc_profile=_build_icc("Display P3"))
        r_p3 = image_qa_kit.probe_single_image(f_p3, role="white_bg_main", platform="amazon_us")
        _assert(r_p3["pass"] is False and any(e["code"] == "NON_SRGB_ICC_PROFILE" for e in r_p3["errors"]), f"Display P3 must fail: {r_p3}", passed)

        f_argb = d / "adobe_rgb.png"
        im_srgb.save(f_argb, icc_profile=_build_icc("AdobeRGB1998", use_mluc=True))
        r_argb = image_qa_kit.probe_single_image(f_argb, role="white_bg_main", platform="amazon_us")
        _assert(r_argb["pass"] is False and any(e["code"] == "NON_SRGB_ICC_PROFILE" for e in r_argb["errors"]), f"AdobeRGB1998 mluc must fail: {r_argb}", passed)

        # 16. CODE-10: Format-aware white-bg tolerance (PNG 254 fails; lossless WebP 254 fails; JPEG-90 white passes)
        f_png_254 = _make_white_bg("png_254.png", (1200, 1200), (254, 254, 254), 0.86)
        r_png_254 = image_qa_kit.probe_single_image(f_png_254, role="white_bg_main", platform="amazon_us")
        _assert(r_png_254["pass"] is False and any(e["code"] == "WHITE_BG_IMPURE" for e in r_png_254["errors"]), f"PNG 254 bg must fail strict lossless: {r_png_254}", passed)

        f_wpl_254 = d / "lossless_254.webp"
        im_254 = Image.new("RGB", (1200, 1200), (254, 254, 254))
        ImageDraw.Draw(im_254).rectangle([300, 84, 900, 1116], fill=(40, 44, 52))
        im_254.save(f_wpl_254, format="WEBP", lossless=True)
        r_wpl_254 = image_qa_kit.probe_single_image(f_wpl_254, role="white_bg_main", platform="amazon_us")
        _assert(r_wpl_254["pass"] is False and any(e["code"] == "WHITE_BG_IMPURE" for e in r_wpl_254["errors"]), f"Lossless WebP 254 bg must fail: {r_wpl_254}", passed)

        f_jpg_90 = d / "white_q90.jpg"
        im_srgb.save(f_jpg_90, format="JPEG", quality=90)
        r_jpg_90 = image_qa_kit.probe_single_image(f_jpg_90, role="white_bg_main", platform="amazon_us")
        _assert(r_jpg_90["pass"] is True, f"JPEG-90 pure white bg should pass: {r_jpg_90}", passed)

        # 17. CODE-10: Connected-component 2-dot bypass & dust speck filter
        f_dots = d / "two_dots.png"
        im_dots = Image.new("RGB", (1200, 1200), (255, 255, 255))
        dr_dots = ImageDraw.Draw(im_dots)
        dr_dots.rectangle([40, 40, 69, 69], fill=(20, 20, 20))
        dr_dots.rectangle([1130, 1130, 1159, 1159], fill=(20, 20, 20))
        im_dots.save(f_dots)
        r_dots = image_qa_kit.probe_single_image(f_dots, role="white_bg_main", platform="amazon_us")
        _assert(
            r_dots["pass"] is False
            and any(e["code"] == "FRAGMENTED_SUBJECT_BYPASS" for e in r_dots["errors"])
            and any(e["code"] == "SUBJECT_OCCUPANCY_OUT_OF_RANGE" for e in r_dots["errors"]),
            f"2-dot bypass must fail: {r_dots}",
            passed,
        )

        f_speck = d / "with_speck.png"
        im_speck = im_srgb.copy()
        ImageDraw.Draw(im_speck).rectangle([2, 2, 4, 4], fill=(10, 10, 10))
        im_speck.save(f_speck)
        r_speck = image_qa_kit.probe_single_image(f_speck, role="white_bg_main", platform="amazon_us")
        _assert(r_speck["pass"] is True and not any(e["code"] == "SUBJECT_CLIPPED" for e in r_speck["errors"]), f"Tiny dust speck should be filtered: {r_speck}", passed)

        # 18. CODE-10: Social aspect-ratio enforcement (Pillow & stdlib)
        for nm, size, plat, role, should_pass in [
            ("tt_ok.png", (1080, 1920), "tiktok_carousel", "carousel_slide", True),
            ("tt_bad.png", (1080, 1080), "tiktok_carousel", "carousel_slide", False),
            ("xhs_ok.png", (1242, 1660), "xiaohongshu", "carousel_slide", True),
            ("xhs_bad.png", (1080, 1080), "xiaohongshu", "carousel_slide", False),
            ("ig_45.png", (1080, 1350), "ig_carousel", "carousel_slide", True),
            ("ig_11.png", (1080, 1080), "ig_carousel", "carousel_slide", True),
            ("ig_bad.png", (1080, 1920), "ig_carousel", "carousel_slide", False),
        ]:
            fp = d / nm
            Image.new("RGB", size, (235, 235, 235)).save(fp)
            rr = image_qa_kit.probe_single_image(fp, role=role, platform=plat)
            has_ar_err = any(e["code"] == "ASPECT_RATIO_MISMATCH" for e in rr["errors"])
            _assert((not has_ar_err) == should_pass, f"Aspect ratio check wrong for {nm} ({plat}): {rr}", passed)
            if not should_pass:
                rs = image_qa_kit.probe_single_image(fp, role=role, platform=plat, force_stdlib=True)
                _assert(any(e["code"] == "ASPECT_RATIO_MISMATCH" for e in rs["errors"]), f"Stdlib aspect mismatch missed for {nm}: {rs}", passed)

        # 19. CODE-10: Taobao 750/790 variable-height slices
        tb_ok = d / "taobao_ok"
        tb_ok.mkdir()
        Image.new("RGB", (750, 400), (240, 240, 240)).save(tb_ok / "s1.png")
        Image.new("RGB", (750, 900), (240, 240, 240)).save(tb_ok / "s2.png")
        r_tb_ok = image_qa_kit.probe_target(tb_ok, role="pdp_callout", platform="taobao_pdp")
        _assert(r_tb_ok["pass"] is True, f"Taobao 750 variable slices should pass: {r_tb_ok}", passed)

        tb_tall = d / "tb_tall.png"
        Image.new("RGB", (750, 1600), (240, 240, 240)).save(tb_tall)
        r_tb_tall = image_qa_kit.probe_single_image(tb_tall, role="pdp_callout", platform="taobao_pdp")
        _assert(any(e["code"] == "TAOBAO_SLICE_HEIGHT_EXCEEDED" for e in r_tb_tall["errors"]), f"Taobao >1500 should fail: {r_tb_tall}", passed)
        r_tb_tall_std = image_qa_kit.probe_single_image(tb_tall, role="pdp_callout", platform="taobao_pdp", force_stdlib=True)
        _assert(any(e["code"] == "TAOBAO_SLICE_HEIGHT_EXCEEDED" for e in r_tb_tall_std["errors"]), f"Taobao stdlib >1500 should fail: {r_tb_tall_std}", passed)

        tb_short = d / "tb_short.png"
        Image.new("RGB", (790, 150), (240, 240, 240)).save(tb_short)
        r_tb_short = image_qa_kit.probe_single_image(tb_short, role="pdp_callout", platform="taobao_pdp")
        _assert(any(e["code"] == "RESOLUTION_TOO_LOW" for e in r_tb_short["errors"]), f"Taobao <200 should fail: {r_tb_short}", passed)

        tb_mix = d / "taobao_mix"
        tb_mix.mkdir()
        Image.new("RGB", (750, 400), (240, 240, 240)).save(tb_mix / "a.png")
        Image.new("RGB", (790, 400), (240, 240, 240)).save(tb_mix / "b.png")
        r_tb_mix = image_qa_kit.probe_target(tb_mix, role="pdp_callout", platform="taobao_pdp")
        _assert(
            r_tb_mix["pass"] is False and any(e["code"] == "SIBLING_DIMENSION_MISMATCH" for e in r_tb_mix["batch_errors"]),
            f"Taobao 750/790 mix must fail: {r_tb_mix}",
            passed,
        )

        # 20. CODE-10: verify_delivery() layered pass, missing, orphan, dim/format mismatch & CLI
        vd_suite_dir = d / "vd_suite"
        vd_suite_path = image_qa_kit.scaffold_suite("amazon_us", vd_suite_dir)
        vd_doc = json.loads(vd_suite_path.read_text(encoding="utf-8"))
        vd_doc["deliverable_format"] = "png"
        vd_doc["shots"][0]["width"] = 1000
        vd_doc["shots"][0]["height"] = 1000
        vd_doc["shots"][1]["width"] = 1000
        vd_doc["shots"][1]["height"] = 1000
        vd_doc["shots"][1]["text_overlays"][0]["max_width_px"] = 800
        vd_doc["anchor_approval"] = {"anchor_shot_id": "IMG01", "approved": False}
        vd_suite_path.write_text(json.dumps(vd_doc, indent=2), encoding="utf-8")

        vd_deliv = d / "vd_deliv"
        (vd_deliv / "01_white_bg").mkdir(parents=True)
        (vd_deliv / "02_hero_scenes").mkdir(parents=True)
        (vd_deliv / "04_overlays_source").mkdir(parents=True)
        im_vd_main = Image.new("RGB", (1000, 1000), (255, 255, 255))
        ImageDraw.Draw(im_vd_main).rectangle([250, 70, 750, 930], fill=(40, 44, 52))
        im_vd_main.save(vd_deliv / "01_white_bg" / "IMG01_main.png")
        Image.new("RGB", (1000, 1000), (235, 235, 235)).save(vd_deliv / "02_hero_scenes" / "IMG02_hero.png")
        Image.new("RGB", (200, 200), (0, 0, 0)).save(vd_deliv / "04_overlays_source" / "ignored.png")
        Image.new("RGB", (200, 200), (0, 0, 0)).save(vd_deliv / "02_hero_scenes" / "qa_grid.jpg")
        Image.new("RGB", (200, 200), (0, 0, 0)).save(vd_deliv / "02_hero_scenes" / "mobile_375_preview.jpg")

        r_vd_ok = image_qa_kit.verify_delivery(vd_suite_path, vd_deliv)
        _assert(
            r_vd_ok["pass"] is True
            and r_vd_ok["layered"] is True
            and any(w["code"] == "QA_CHECKLIST_INCOMPLETE" for w in r_vd_ok["warnings"])
            and any(w["code"] == "ANCHOR_APPROVAL_PENDING" for w in r_vd_ok["warnings"]),
            f"Layered verify_delivery should pass with pending warnings: {r_vd_ok}",
            passed,
        )

        # CLI plan --verify-delivery & probe --suite --verify-delivery
        cli_plan_vd = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "plan", str(vd_suite_path), "--verify-delivery", str(vd_deliv)],
            capture_output=True,
            text=True,
            check=False,
        )
        _assert(cli_plan_vd.returncode == 0 and json.loads(cli_plan_vd.stdout)["pass"] is True, f"CLI plan --verify-delivery failed: {cli_plan_vd.stdout} {cli_plan_vd.stderr}", passed)
        cli_probe_vd = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(KIT_PATH), "probe", str(vd_deliv), "--suite", str(vd_suite_path), "--verify-delivery"],
            capture_output=True,
            text=True,
            check=False,
        )
        _assert(cli_probe_vd.returncode == 0 and json.loads(cli_probe_vd.stdout)["pass"] is True, f"CLI probe --verify-delivery failed: {cli_probe_vd.stdout} {cli_probe_vd.stderr}", passed)

        # Missing + orphan + dimension mismatch + format mismatch
        (vd_deliv / "02_hero_scenes" / "IMG02_hero.png").unlink()
        Image.new("RGB", (800, 800), (235, 235, 235)).save(vd_deliv / "02_hero_scenes" / "extra_orphan.png")
        r_vd_miss = image_qa_kit.verify_delivery(vd_suite_path, vd_deliv)
        miss_codes = {e["code"] for e in r_vd_miss["errors"]}
        _assert(
            r_vd_miss["pass"] is False
            and "MISSING_DELIVERABLE_FOR_SHOT" in miss_codes
            and "ORPHAN_DELIVERABLE_FILE" in miss_codes,
            f"Missing/orphan check failed: {r_vd_miss}",
            passed,
        )

        # Dim mismatch + format mismatch (.png vs jpg)
        (vd_deliv / "02_hero_scenes" / "extra_orphan.png").unlink()
        Image.new("RGB", (800, 800), (235, 235, 235)).save(vd_deliv / "02_hero_scenes" / "IMG02_hero.jpg", format="JPEG")
        r_vd_dimfmt = image_qa_kit.verify_delivery(vd_suite_path, vd_deliv)
        df_codes = {e["code"] for e in r_vd_dimfmt["errors"]}
        _assert(
            "MANIFEST_DIMENSION_MISMATCH" in df_codes and "MANIFEST_FORMAT_MISMATCH" in df_codes,
            f"Dim/format mismatch missed: {r_vd_dimfmt}",
            passed,
        )

        # jpg / jpeg equivalence
        vd_doc_jpg = copy.deepcopy(vd_doc)
        vd_doc_jpg["deliverable_format"] = "jpg"
        vd_jpg_suite = vd_suite_dir / "image_suite_jpg.json"
        vd_jpg_suite.write_text(json.dumps(vd_doc_jpg, indent=2), encoding="utf-8")
        vd_jpg_deliv = d / "vd_jpg_deliv"
        vd_jpg_deliv.mkdir()
        im_vd_main.save(vd_jpg_deliv / "IMG01_main.jpeg", format="JPEG", quality=92)
        Image.new("RGB", (1000, 1000), (235, 235, 235)).save(vd_jpg_deliv / "IMG02_hero.jpg", format="JPEG", quality=92)
        r_vd_jpeg = image_qa_kit.verify_delivery(vd_jpg_suite, vd_jpg_deliv)
        _assert(r_vd_jpeg["pass"] is True, f"jpg/jpeg equivalence failed: {r_vd_jpeg}", passed)

    print(f"  PASS: Suite B ({passed[0] - before} image QA assertions verified).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ai-image-production regression tests.")
    parser.add_argument("--strict", action="store_true", help="Fail if Suite B (Pillow/NumPy) is skipped.")
    args = parser.parse_args()
    passed = [0]
    run_suite_a(passed)
    skipped = run_suite_b(passed, args.strict)
    print(f"\nSUMMARY: passed={passed[0]}, failed=0, skipped={skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
