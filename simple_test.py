# -*- coding: utf-8 -*-
"""
simple_test.py -- RTNAi end-to-end smoke test
Run: python simple_test.py
Input: "Go to railway station via ATM"
Source: Jalgaon Junction (21.0047, 75.5619)
"""

import os
import sys
import json
import pprint
import time

# ── 1. Force UTF-8 output so tick marks print on Windows ─────────────────────
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ── 2. Load .env ──────────────────────────────────────────────────────────────
_env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(_env_path):
    with open(_env_path, encoding="utf-8") as _f:
        for _line in _f:
            _line = _line.strip()
            if "=" in _line and not _line.startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
    print("[OK] .env loaded from", _env_path)
else:
    print("[!!] .env not found")

# ── 3. Add engine paths ───────────────────────────────────────────────────────
_root = os.path.dirname(os.path.abspath(__file__))
_backend = os.path.join(_root, "backend")
for _p in [
    os.path.join(_backend, "ai-engine"),
    os.path.join(_backend, "routing-engine"),
    os.path.join(_backend, "api-server"),
]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

print("[OK] sys.path updated")

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")
MODEL = "gemini-2.5-flash"
TEST_INPUT = "Go to railway station via ATM"
# Use GCE Jalgaon as the origin (~2 km from the railway station)
# so the <50m proximity check doesn't reject the route.
SOURCE = "21.0191,75.5648"   # GCE Jalgaon campus

# ── STEP 1: Raw Gemini ping ───────────────────────────────────────────────────
print()
print("=" * 60)
print("STEP 1 -- Raw Gemini ping   (model: {})".format(MODEL))
print("=" * 60)

try:
    import google.generativeai as genai
    genai.configure(api_key=GOOGLE_API_KEY)

    gemini_ok = False
    for attempt in range(4):
        try:
            m = genai.GenerativeModel(MODEL)
            r = m.generate_content("Reply with exactly: OK")
            print("[PASS] Gemini {} works -> {!r}".format(MODEL, r.text.strip()))
            gemini_ok = True
            break
        except Exception as e:
            if "429" in str(e):
                wait = 25
                print("[WAIT] Rate limited (attempt {}), retrying in {}s...".format(attempt + 1, wait))
                time.sleep(wait)
            else:
                print("[FAIL] Gemini error: {}".format(str(e)[:200]))
                break

    if not gemini_ok:
        print("[SKIP] Gemini API unavailable -- continuing with fallback paths")

except ImportError:
    print("[FAIL] google-generativeai not installed")

# ── STEP 2: Intent parse ──────────────────────────────────────────────────────
print()
print("=" * 60)
print("STEP 2 -- Intent parse: {!r}".format(TEST_INPUT))
print("=" * 60)

try:
    from intent_agent.gemini_client import GeminiClient
    from intent_agent.prompt_templates import get_intent_prompt

    client = GeminiClient(api_key=GOOGLE_API_KEY, model_name=MODEL)
    prompt = get_intent_prompt(TEST_INPUT, context={"city": "Jalgaon"})
    raw = client.generate(prompt)

    print("Raw Gemini response:")
    print("-" * 40)
    print(raw[:1000])
    print("-" * 40)

    # Strip markdown fences and parse JSON
    cleaned = raw.strip()
    for prefix in ("```json", "```"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
        print()
        print("[PASS] Parsed intent JSON:")
        pprint.pprint(parsed, width=80)
    except json.JSONDecodeError as je:
        print("[WARN] Could not parse as JSON: {}".format(je))

except Exception as e:
    print("[FAIL] Intent parse: {}".format(e))
    import traceback
    traceback.print_exc()

# ── STEP 3: Full assistant pipeline ──────────────────────────────────────────
print()
print("=" * 60)
print("STEP 3 -- Full MobileAssistantService.build_plan()")
print("  input  : {!r}".format(TEST_INPUT))
print("  source : {}".format(SOURCE))
print("=" * 60)

try:
    from app.services.mobile_assistant_service import MobileAssistantService

    svc = MobileAssistantService()
    result = svc.build_plan(user_input=TEST_INPUT, source=SOURCE)

    print()
    print("[PASS] build_plan() returned")
    print()
    print("  module         :", result.get("module"))
    print("  intent_summary :", result.get("intent_summary"))
    print("  origin         :", result.get("origin"))
    print("  destination    :", result.get("destination"))
    print("  waypoints      :", result.get("waypoints"))

    route = result.get("route", {})
    options = route.get("options", [])
    ordered_stops = route.get("ordered_stops", [])

    print()
    print("  ordered_stops  :", ordered_stops)
    print("  options count  :", len(options))

    for idx, opt in enumerate(options):
        summary = opt.get("summary", {})
        polyline = opt.get("polyline", [])
        engine = opt.get("routing_engine", "unknown")
        traffic = opt.get("traffic_level", "unknown")
        dist = summary.get("distance_meters", 0)
        dur = summary.get("duration_seconds", 0)
        eta = summary.get("eta_text", "N/A")

        real = "REAL ROUTE" if len(polyline) > 5 else "STRAIGHT-LINE / MOCK"

        print()
        print("  -- Option {} --".format(idx))
        print("     routing_engine  :", engine)
        print("     traffic_level   :", traffic)
        print("     distance_m      : {:.0f} m".format(dist))
        print("     duration        : {:.0f} s  ({:.1f} min)".format(dur, dur / 60))
        print("     ETA             :", eta)
        print("     polyline pts    : {}  ({})".format(len(polyline), real))
        if polyline:
            print("     first coord     :", polyline[0])
            print("     last coord      :", polyline[-1])

    # Final verdict
    print()
    print("=" * 60)
    print("VERDICT")
    print("=" * 60)
    if options and len(options[0].get("polyline", [])) > 5:
        engine = options[0].get("routing_engine", "")
        if engine == "fluid_osmnx":
            print("[PASS] Real OSMnx Fluid route computed! System fully working.")
        elif engine == "google_directions_fallback":
            print("[PASS-fallback] Google Directions used (OSMnx graph still warming).")
            print("                Wait ~60s after startup and retry for fluid_osmnx.")
        else:
            print("[WARN] engine={!r}. Check graph warmup logs.".format(engine))
    else:
        print("[FAIL] Route has <=5 polyline points (mock / straight line).")
        print("       -> OSMnx graph failed to load OR Gemini intent failed.")

except Exception as e:
    print("[FAIL] build_plan() raised: {}".format(e))
    import traceback
    traceback.print_exc()
