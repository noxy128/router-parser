#!/usr/bin/env python3
import sys
import argparse
import json
from parser import parse_router

def main():
    parser = argparse.ArgumentParser(description="Manual router WebGUI scanner/parser")
    parser.add_argument("ip", help="Router IP address")
    parser.add_argument("login", help="Router login")
    parser.add_argument("password", help="Router password")
    parser.add_argument("--type", default="auto", help="Router type (auto, tplink, huawei, keenetic, etc.)")

    args = parser.parse_args()

    print(f"[*] Scanning {args.ip} as {args.type}...")
    try:
        result = parse_router(args.ip, args.login, args.password, args.type)
        print("[+] Success!")
        print(json.dumps(result, indent=4, ensure_ascii=False))
    except Exception as e:
        print(f"[-] Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
