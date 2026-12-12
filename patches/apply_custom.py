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


def patch_literal(path, subs):
    """Exact literal replacements; fail loudly when a snippet is missing."""
    import shutil
    with open(path, encoding="utf-8") as f:
        src = f.read()
    orig = src
    for old, new, label in subs:
        if old not in src:
            print(f"FAIL: literal not found in {path}: {label}")
            sys.exit(1)
        src = src.replace(old, new, 1)
        print(f"OK: {path}: {label}")
    if src != orig:
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)


def copy_asset(src_path, dst_path, label):
    import shutil
    if not os.path.isfile(src_path):
        print(f"FAIL: asset missing: {src_path} ({label})")
        sys.exit(1)
    if not os.path.isdir(os.path.dirname(dst_path)):
        print(f"FAIL: asset target dir missing: {dst_path} ({label})")
        sys.exit(1)
    shutil.copyfile(src_path, dst_path)
    print(f"OK: {label}")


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

    # ---- UI customizations (Alex, 2026-12-11) ----
    # U2: tab-bar logo -> custom connection icon (loadIcon uses
    #     assets/icon.png first, falls back to icon.svg).
    copy_asset("patches/logo.png", "flutter/assets/icon.png",
               "flutter tab-bar logo replaced with custom icon")

    # U5: source-level icon replacement (Alex, 2026-12-12). The taskbar/
    #     preview icon comes from the INNER flutter runner exe
    #     (flutter/windows/runner/resources/app_icon.ico, IDI_APP_ICON),
    #     not the outer portable template exe that rcedit patches; the
    #     runner also prefers data/flutter_assets/assets/icon.ico at
    #     runtime when present. res/icon.ico feeds the portable template
    #     and the sciter/cargo exe; res/tray-icon.ico is the tray
    #     fallback compiled into the binary.
    for dst, label in [
        ("flutter/assets/icon.ico",
         "runtime window icon asset added (flutter/assets/icon.ico)"),
        ("flutter/windows/runner/resources/app_icon.ico",
         "inner runner icon replaced (app_icon.ico)"),
        ("res/icon.ico",
         "portable template / sciter icon source replaced (res/icon.ico)"),
        ("res/tray-icon.ico",
         "tray fallback icon replaced (res/tray-icon.ico)"),
    ]:
        copy_asset("nsis/app.ico", dst, label)

    # U1a: hide the whole tab strip (Home/Settings tabs) in the main
    #      window tab bar; window buttons and logo stay.
    # U1b: settings page can never be opened (kills the tab at the source).
    patch_literal("flutter/lib/desktop/widgets/tabbar_widget.dart", [
        ("                    Expanded(\n                        child: Listener(\n                            // handle mouse wheel",
         "                    Expanded(\n                        child: Offstage(\n                            offstage: true,\n                            child: Listener(\n                            // handle mouse wheel",
         "tab strip hidden (open)"),
        ("                              selectedBorderColor: selectedBorderColor,\n                            ))),\n                  ],",
         "                              selectedBorderColor: selectedBorderColor,\n                            )))),\n                  ],",
         "tab strip hidden (close)"),
    ])
    patch_literal("flutter/lib/desktop/pages/desktop_tab_page.dart", [
        ("  static void onAddSetting(\n      {SettingsTabKey initialPage = SettingsTabKey.general}) {\n    try {",
         "  static void onAddSetting(\n      {SettingsTabKey initialPage = SettingsTabKey.general}) {\n    // custom: settings page disabled entirely.\n    return;\n    try {",
         "onAddSetting() disabled"),
    ])

    # U3: remove the "..." (more_vert) settings button next to the ID.
    # U4: remove all install/update help cards (the red UAC/install block).
    patch_literal("flutter/lib/desktop/pages/desktop_home_page.dart", [
        ("buildPopupMenu(context)",
         "const SizedBox.shrink()",
         "home page more_vert settings button removed"),
        ("  Widget buildHelpCards(String updateUrl) {",
         "  Widget buildHelpCards(String updateUrl) {\n    // custom: no install/update help cards.\n    return const Offstage();",
         "help/install cards removed"),
    ])

    # Sciter (Win7) equivalents in src/ui/index.tis:
    # S4: the InstallMe prompt (install_tip + Install button) never shows.
    # S3: the MyIdMenu button next to the ID is removed (its settings
    #     entries were already hidden by is_disable_settings()).
    # (Sciter home has no tab bar and no logo image: nothing to do for
    #  U1/U2 there.)
    patch_literal("src/ui/index.tis", [
        ('{(!is_win || handler.is_installed() || disable_installation) ? "" : <InstallMe />}',
         '{""}',
         "sciter InstallMe prompt removed"),
        ("{!outgoing_only && <div .your-desktop>\n                            <MyIdMenu />",
         "{!outgoing_only && <div .your-desktop>",
         "sciter MyIdMenu button removed"),
    ])

    # U6: rename app to TeleDesk (Alex, 2026-12-12). APP_NAME drives
    #     window title, tray tooltip, config dir, service name and IPC.
    patch_literal("libs/hbb_common/src/config.rs", [
        ('RwLock::new("RustDesk".to_owned())',
         'RwLock::new("TeleDesk".to_owned())',
         "APP_NAME renamed to TeleDesk"),
    ])
    patch_literal("build.rs", [
        ('res.set_icon("res/icon.ico")',
         'res.set_icon("res/icon.ico")\n            .set("ProductName", "TeleDesk")\n            .set("FileDescription", "TeleDesk")',
         "version info ProductName/FileDescription set to TeleDesk"),
    ])
    patch_literal("libs/portable/build.rs", [
        ('res.set_icon("../../res/icon.ico")',
         'res.set_icon("../../res/icon.ico")\n        .set("ProductName", "TeleDesk")\n        .set("FileDescription", "TeleDesk")',
         "portable template version info set to TeleDesk"),
    ])

    # U7: hide "Powered by RustDesk" line and scrub remaining visible
    #     RustDesk text (Alex, 2026-12-12). Translated strings already
    #     auto-replace RustDesk with the app name in src/lang.rs, except
    #     powered_by_me which is deliberately excluded upstream.
    patch_literal("flutter/lib/common.dart", [
        ('if (bind.mainGetBuildinOption(key: "hide-powered-by-me") == \'Y\') {',
         'if (true) { // TeleDesk: always hide powered-by line',
         "powered-by line always hidden"),
        ('return platformFFI.translate(name, localeName);',
         "return platformFFI.translate(name, localeName).replaceAll('RustDesk', 'TeleDesk');",
         "visible RustDesk text scrubbed in Dart translate"),
    ])

    print("All custom patches applied.")


if __name__ == "__main__":
    main()
