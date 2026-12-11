#!/usr/bin/env python3
"""Apply custom-client patches to the RustDesk source tree.

Run from the repository root AFTER checkout (submodules included).
Reads RENDEZVOUS_SERVER and RS_PUB_KEY from the environment (GitHub Secrets)
and fails loudly if any expected upstream snippet is not found, so an
upstream change can never silently produce an unpatched client.
"""
import os
import re
import sys


def patch_file(path, subs):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    orig = src
    for pattern, repl, label in subs:
        src2, n = re.subn(pattern, repl, src, count=1, flags=re.S | re.M)
        if n == 0:
            print(f"FAIL: pattern not found in {path}: {label}")
            sys.exit(1)
        src = src2
        print(f"OK: {path}: {label}")
    if src != orig:
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)


def main():
    server = os.environ.get("RENDEZVOUS_SERVER", "").strip()
    key = os.environ.get("RS_PUB_KEY", "").strip()
    if not server or not key:
        print("FAIL: RENDEZVOUS_SERVER / RS_PUB_KEY env vars are empty")
        sys.exit(1)

    cfg = "libs/hbb_common/src/config.rs"
    patch_file(cfg, [
        # 1. Lock the rendezvous server list to our own server.
        (r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[.*?\];',
         f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{server}"];',
         "RENDEZVOUS_SERVERS locked to custom server"),
        # 2. Lock the server public key.
        (r'pub const RS_PUB_KEY: &str = "[^"]*";',
         f'pub const RS_PUB_KEY: &str = "{key}";',
         "RS_PUB_KEY locked to custom key"),
        # 3. Incoming-only mode: hides the outgoing/right pane, ID-only home page.
        (r'pub fn is_incoming_only\(\) -> bool \{[\s\S]*?\n\}',
         'pub fn is_incoming_only() -> bool {\n    true\n}',
         "is_incoming_only() forced true"),
        # 4. Disable settings UI (home-page settings entry is offstaged).
        (r'pub fn is_disable_settings\(\) -> bool \{[\s\S]*?\n\}',
         'pub fn is_disable_settings() -> bool {\n    true\n}',
         "is_disable_settings() forced true"),
    ])

    pw = "libs/hbb_common/src/password_security.rs"
    patch_file(pw, [
        # 5. Approve mode: anything that is not explicit "password" becomes
        #    click-to-accept (default was "both"). Whitelist stays empty by
        #    default, i.e. no controller ID restriction.
        (r'if mode == "password" \{\s*ApproveMode::Password\s*\} else if mode == "click" \{\s*ApproveMode::Click\s*\} else \{\s*ApproveMode::Both\s*\}',
         'if mode == "password" {\n        ApproveMode::Password\n    } else {\n        ApproveMode::Click\n    }',
         "approve_mode() default locked to Click"),
    ])

    print("All custom patches applied.")


if __name__ == "__main__":
    main()
