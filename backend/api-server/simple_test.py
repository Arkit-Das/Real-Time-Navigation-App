"""
RTNAi Backend API Test Suite

One comprehensive script for all testing needs:
- Modify TEST_CONFIG to define tests (edit in code)
- Run with CLI args for custom tests
- Interactive menu mode for real-time input

Usage:
  python simple_test.py                          # Run configured tests
  python simple_test.py -i                       # Interactive menu
  python simple_test.py --endpoint /health       # Custom endpoint
  python simple_test.py --test fluid_benchmark_hour8
"""

import sys
import argparse
import requests
import json
from typing import Dict, Any, Optional
from datetime import datetime

BASE_URL = "http://127.0.0.1:5000"
TIMEOUT = 60

# ============================================================================
# CONFIGURATION - Edit this to define your tests
# ============================================================================

TEST_CONFIG = {
    "health": {
        "enabled": True,
        "endpoint": "/health",
        "method": "GET",
    },
    
    "fluid_benchmark_hour8": {
        "enabled": True,
        "endpoint": "/debug/fluid-benchmark",
        "method": "GET",
        "params": {
            "hour": 8,
            "start_lat": 21.0047,
            "start_lon": 75.5619,
            "end_lat": 21.0191,
            "end_lon": 75.5648,
        },
    },
    
    "fluid_benchmark_hour14": {
        "enabled": True,
        "endpoint": "/debug/fluid-benchmark",
        "method": "GET",
        "params": {
            "hour": 14,
            "start_lat": 21.0047,
            "start_lon": 75.5619,
            "end_lat": 21.0191,
            "end_lon": 75.5648,
        },
    },
    
    "fluid_benchmark_hour18": {
        "enabled": True,
        "endpoint": "/debug/fluid-benchmark",
        "method": "GET",
        "params": {
            "hour": 18,
            "start_lat": 21.0047,
            "start_lon": 75.5619,
            "end_lat": 21.0191,
            "end_lon": 75.5648,
        },
    },
    
    "geocode": {
        "enabled": False,
        "endpoint": "/map/autocomplete",
        "method": "GET",
        "params": {"query": "Jalgaon"},
    },
    
    "route_plan": {
        "enabled": False,
        "endpoint": "/route/plan",
        "method": "POST",
        "payload": {
            "source": "Jalgaon Station",
            "destination": "Jalgaon City Center",
        },
    },
    
    "admin_status": {
        "enabled": False,
        "endpoint": "/api/admin/status",
        "method": "GET",
    },
    
    "assistant_plan_natural_language": {
        "enabled": False,
        "endpoint": "/assistant/plan",
        "method": "POST",
        "payload": {
            "input": "go to railway station via ATM",
            "source": "current_location",
        },
    },
}


def print_header(text):
    print(f"\n{'='*80}\n{text.center(80)}\n{'='*80}")


def run_test(name: str, config: Dict[str, Any]) -> bool:
    """Run a single test and return success status."""
    if not config.get("enabled", True):
        return None
    
    endpoint = config["endpoint"]
    method = config["method"].upper()
    params = config.get("params")
    payload = config.get("payload")
    url = f"{BASE_URL}{endpoint}"
    
    print(f"\n{'-'*80}")
    print(f"{name}")
    print(f"{'-'*80}")
    print(f"{method} {url}")
    if params:
        print(f"Params: {json.dumps(params)}")
    if payload:
        print(f"Payload: {json.dumps(payload)}")
    
    try:
        if method == "GET":
            response = requests.get(url, params=params, timeout=TIMEOUT)
        else:
            response = requests.post(url, json=payload, timeout=TIMEOUT)
        
        print(f"Status: {response.status_code}")
        
        try:
            data = response.json()
            print(f"Response: {json.dumps(data, indent=2)}")
        except:
            print(f"Response: {response.text}")
        
        return response.status_code in [200, 201]
    
    except requests.exceptions.ConnectionError:
        print(f"❌ ERROR: Cannot connect to {BASE_URL}")
        print(f"   Start server: python -m flask --app app.main:app run")
        return False
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False


def interactive_mode():
    """Interactive menu mode."""
    print_header("INTERACTIVE TEST MODE")
    
    menu = {
        "1": ("Health Check", "/health", "GET", None, None),
        "2": ("Benchmark (Hour 8)", "/debug/fluid-benchmark", "GET", 
              {"hour": 8, "start_lat": 21.0047, "start_lon": 75.5619, "end_lat": 21.0191, "end_lon": 75.5648}, None),
        "3": ("Benchmark (Hour 14)", "/debug/fluid-benchmark", "GET",
              {"hour": 14, "start_lat": 21.0047, "start_lon": 75.5619, "end_lat": 21.0191, "end_lon": 75.5648}, None),
        "4": ("Geocode", "/map/autocomplete", "GET", {"query": "Jalgaon"}, None),
        "5": ("Route Plan", "/route/plan", "POST", None, 
              {"source": "Jalgaon Station", "destination": "Jalgaon City Center"}),
        "6": ("Admin Status", "/api/admin/status", "GET", None, None),
        "7": ("Custom Request", None, None, None, None),
    }
    
    while True:
        print("\n" + "="*80)
        for key, (name, *_) in menu.items():
            print(f"{key}. {name}")
        print("0. Exit")
        
        choice = input("\nSelect (0-7): ").strip()
        
        if choice == "0":
            break
        
        if choice not in menu:
            print("Invalid choice")
            continue
        
        name, endpoint, method, params, payload = menu[choice]
        
        if choice == "7":
            endpoint = input("Endpoint: ")
            method = input("Method (GET/POST): ").upper() or "GET"
            if method == "GET":
                params_str = input("Query params (JSON, optional): ").strip()
                params = json.loads(params_str) if params_str else None
            else:
                payload_str = input("JSON payload (optional): ").strip()
                payload = json.loads(payload_str) if payload_str else None
        
        config = {
            "enabled": True,
            "endpoint": endpoint,
            "method": method,
        }
        if params:
            config["params"] = params
        if payload:
            config["payload"] = payload
        
        run_test(name, config)


def main():
    global BASE_URL
    
    parser = argparse.ArgumentParser(description="RTNAi Backend API Test")
    parser.add_argument("-i", "--interactive", action="store_true", help="Interactive mode")
    parser.add_argument("--test", help="Run specific test case")
    parser.add_argument("--endpoint", help="Test custom endpoint")
    parser.add_argument("--method", default="GET", help="HTTP method")
    parser.add_argument("--hour", type=int, help="Hour parameter")
    parser.add_argument("--lat1", type=float, help="Start latitude")
    parser.add_argument("--lon1", type=float, help="Start longitude")
    parser.add_argument("--lat2", type=float, help="End latitude")
    parser.add_argument("--lon2", type=float, help="End longitude")
    parser.add_argument("--query", help="Search query")
    parser.add_argument("--url", default=BASE_URL, help="Server URL")
    
    args = parser.parse_args()
    
    BASE_URL = args.url
    
    if args.interactive:
        interactive_mode()
    
    elif args.test:
        if args.test not in TEST_CONFIG:
            print(f"Unknown test: {args.test}")
            sys.exit(1)
        run_test(args.test, TEST_CONFIG[args.test])
    
    elif args.endpoint:
        params = {}
        if args.hour is not None:
            params["hour"] = args.hour
        if args.lat1 is not None:
            params["start_lat"] = args.lat1
        if args.lon1 is not None:
            params["start_lon"] = args.lon1
        if args.lat2 is not None:
            params["end_lat"] = args.lat2
        if args.lon2 is not None:
            params["end_lon"] = args.lon2
        if args.query:
            params["query"] = args.query
        
        config = {
            "enabled": True,
            "endpoint": args.endpoint,
            "method": args.method,
        }
        if params:
            config["params"] = params
        
        run_test(args.endpoint, config)
    
    else:
        print_header("RTNAi BACKEND API TEST")
        results = {}
        for name, config in TEST_CONFIG.items():
            result = run_test(name, config)
            if result is not None:
                results[name] = result
        
        print_header("SUMMARY")
        passed = sum(1 for v in results.values() if v)
        print(f"\nPassed: {passed}/{len(results)}")
        for name, success in results.items():
            status = "✓" if success else "✗"
            print(f"  {status} {name}")


if __name__ == "__main__":
    main()
