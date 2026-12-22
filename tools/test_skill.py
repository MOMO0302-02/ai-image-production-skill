#!/usr/bin/env python3
"""Zero-binary regression test suite for ai-image-production & image_qa_kit.py.

Suite A (stdlib only): validator, SSOT contracts, CLI env/plan/scaffold, and deterministic double-build.
Suite B (Pillow + NumPy synthesized fixtures in tempdir; fails under --strict if missing).
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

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
        rc1 = build_release.build_release(rb, "0.3.1-beta")
        h1 = build_release.sha256_file(rb / "dist" / "ai-image-production-v0.3.1-beta.zip")
        hs1 = build_release.sha256_file(rb / "dist" / "ai-image-production-v0.3.1-beta.skill")
        hl1 = build_release.sha256_file(rb / "dist" / "ai-image-production.zip")
        rc2 = build_release.build_release(rb, "0.3.1-beta")
        h2 = build_release.sha256_file(rb / "dist" / "ai-image-production-v0.3.1-beta.zip")
        _assert(rc1 == 0 and rc2 == 0, "Double build failed", passed)
        _assert(h1 == hs1 == hl1 == h2, f"Deterministic SHA-256 mismatch: {h1} {hs1} {hl1} {h2}", passed)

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
