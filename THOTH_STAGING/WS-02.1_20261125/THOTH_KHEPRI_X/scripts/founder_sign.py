import argparse
import secrets
from THOTH_KHEPRI_X.founder.control import SovereignFounderControl


def main():
    parser = argparse.ArgumentParser(description="Founder offline HMAC signing helper")
    parser.add_argument("action", help="Action name, e.g. EXECUTE_SYSTEM_CRITICAL or RELEASE_KILL_SWITCH")
    parser.add_argument("--level", type=int, default=6, help="Risk level (default: 6)")
    parser.add_argument("--nonce", default="", help="Optional nonce (auto-generated if omitted)")
    args = parser.parse_args()
    nonce = args.nonce or secrets.token_hex(8)
    ctrl = SovereignFounderControl()
    sig = ctrl.sign_action(args.action, args.level, nonce)
    print(f"action={args.action}\nlevel={args.level}\nnonce={nonce}\nsignature={sig}")


if __name__ == "__main__":
    main()
