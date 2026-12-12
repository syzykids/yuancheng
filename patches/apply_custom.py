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

    # U8: Sciter UI also shows powered-by line, and its window icon is a
    #     hardcoded base64 PNG in src/ui.rs get_icon() (fifth icon layer).
    #     Hide the line and swap in the orange icon (Alex, 2026-12-12).
    patch_literal("src/ui/index.tis", [
        ('{is_custom_client && handler.get_builtin_option("hide-powered-by-me") != "Y" ?',
         '{false ?',
         "Sciter powered-by line hidden"),
    ])
    _icon_b64 = "iVBORw0KGgoAAAANSUhEUgAAAIAAAACACAYAAADDPmHLAABDXklEQVR4nO1deZxT1fX/nvteltkyJMwAEx0cARETxCK4FnVQ3HfbpK3WrbbQ2qrVamtt60usrdZf1eLaoVpcqm2Tqq1YrUplUNzBPaMiy7BlgIEMhMxke++e3x8vmclkMhsgrdqvH0zm5b1777v33HPPds8FPifQNE3ceuuVZQCwaJGmNjXNtpS6jzUI9kFhQHR/L/ynQWi5fwwQzH8AQKFQyDpYO0IhnzJ/vmbv5+fu8p6eO9e2SNNUZlAopA1abn9gZgqFtMqdfZ4Gv2WPgwDwcB9iZgoHApYIoHtbWsgXCkki6lUOA0TmBwDRc7XkpwkBwPBBAQB4wAgwF5c71PY1NweU9nYv10YitNwNazSKVDAYlMMta3dC3ZOVaZomAKDESxcO+rA7N48IIAPBIBPAKBokAkBk4VDw3Gn7b33r6+WZxD7S0LMskTJI6J06JXawkohlyz6JJpUNMZd7wzLHobGnbr9pC4V1A8g1OUgmBfkgTIIAEw3eZiLiJ59sstrtHUi6XEZ9PQynM6Yyc3ZnCGp3YY9ygDwBACWJYFdBmqZ1v09B+UQA8wdsfeeBQ27ed9vy7zlkwg7O/VzYA0xgg5AwyJCKpTNNlm1ZtWxNxlr+8Xars3Vr+d5vvNcw84Or5lzbBmSRp1UGRNgH8ochUYKAQyGfEol4uLGxUdja37J0OiutHR2JTEfHx/qcOfP0fO27uT+GhD1KAMxMJaidmDUKh6H6/cHMbq8TIGLGO9cceutB29+5El1ZgKDL3LsLgCVA3ZRJEKBcv+RXCgJACjLSgqRStjmtVry5vWLkx2vL9nn16UOvbL7tjFlbAMOszwcFHjAFwcgNKjObDIiIQ6GQBYigthYSzcDMYFDvWZr2PPY4Byia+RQK+URtrYdmzgwaMDth52QAgMCMQCBAgMkBNEAEIWT4Nxcdd/LH4X9VpHcIKQgEFgBQivEyAWQSBQSDQeCC1igQABQAgpBhG3aolas7y0a+sLFyn78dduOzz4MUA5AgAH/1QfGFIambEJBbnYhL9MV/BP9JIZAAMLMmwmEv+f1+o/sXBoHAzEzhcFj4fL4+Al1/yD/j9/uNRcdAndnM4r2rpt924LZl35c6DAKUYb90ruaccMEiv34wBAQIKiBhQ6dSvqyjou6FD6sP/PtJN/79FRhp8zYfFIQghyIr7GnscQLILwOapolAIMD5JgQCGrndbUo0Wmd4vQ5bJBJPB4NBblo6W40uqDMAoLEB1qoD3cb06XOyBe3vYbNEIJiEQ0TM2jGq/7A/OH/19OkP7Zf4+ERpQO4UAfT7LgCBpPkNAioICqHLsGe3l49cEq2c8OANZ4Qff3LGqB0AgzWIoQqNewqD9cVOseOh180oZMTm7A1YAKC2FrK5GfL0093K9OlzspoG0dCgWSsqvNkct8i3nXuX2fP3Iu0Y++8am+23PHFA08T4R77dTQCFYADMkML8qkAFQBZ0WJwfrHM0PHzfAXPm33nJd9oBCfZBoTCMQYrcIxCFkjn6EgSb69ZuR26gqHv2apommpsDSm0tJOBQ2tsdlsZGiAULorxokaYGoMEwyi2+SITnzp1ry0n8bBpSQgqHQkpTU5OaK5s0TRO2+MH0j0Zs31oxZhmEQhjOitstwhX8PcgLCeqWEBgGDGSy0pnaPHlKbNlvrn/tx6+//aODr/GENlVSGAYDxBrEwKV++hDBYJALiKDPa35K7Kp41sLb0kLNzZDt7S0cicSztbXxbHMz4PV6ubkZEoEgjx/flaRgUMZisay5fAABaORBRAkjogCApmkUCoVEIBDgI26/PUVE/M8xZz/WZqldKwQUZtLzPLt4jFHyYom/+7vW/TYgMBQQhDQgkTGMmtTWfb/U8fYtzQsPXPLiT475JpGNKQjJppHpPyaLmWbJp+faEok6vUAQG4j1k6ZptJsk2FL15K9RKKRZfPAazbURam6G9HpbqKNjlqivT4lTTrkiA4BDoZACRHKcA2hsDBiFgmNeDQxr/gtmbvz3PSMzsXLovepj5KX9HCQTCQIkmMhU0Xq3DvkWDvJ2vd/MtBEoUFi1YoN11FOv1R17re/6P0UIElKDoOCweNRuAQGmehYIBjmw+wZ2uG0oSWzdEiL3cKJ+rImkaRp5vVCBFiMS8VAw2K1WggGa8+TSsmOX/u7sae2vfmt0auNUVc9UK2ChEEOhoqlfaJM0v+cmBhGICYXL4jDnrjTlBMACkaCK7asrx98+5Qfv3oyJlP5PyAZkziDA5/fLBzTNVuFtyfr94V1txG4VHhct0tTGxqBRvByFQj7F5wvJvO7v9XopEomw1wt13Dg3T5s2W8+pjxTyQfhDLE+bt2zkyevnHTgy0dpgNaRDIFtWZnQdYIOu2PS0tYxT1RUyXWvXU64KmaouQ3aEXdFNy4BE3iJsmFyCC51Fvd9+IOSJiqDAqqBNHb3kzbEnf//Mn93/HmsQCOY0zj0A6jWjcvr3nqh4OBjIUqZpmvB6vQQAHR0LRTRaZwQCQQ6HQyISiXAwGJSsaQKBABMRr9YutL8yelLZGsMt0gopANBlVdUuAAnFITdJYYxJbbS7tm8sq4+3OvdOr92vLt120Mh0x4QRxo4DK43kuEolTZBsEgPBABMxWHSP+0AE0Fv6YTAkLFA6lcqtq6q910y5ddl8QAfvoSWBAHOGzZwZ1At16VDIp/j94ZK27f8yEDPjjjvusNbVKZba2vZUY2PQCAR6/ALelhZqmzFDdThipMZhzSRiNlRWokpPGdlMijMK2ap1ylZYtqeqommZdmxmAHozGq3BxkAGMy06OKvO/s1c93Gb/n10fXLNsXWZ9mkjje37V4mkDQYDBliCmChHCN2STFFrSyutJjewWLHaXn+/76QVly87g7pCPij+T3lJ6OYAgWCQwyFz1ni9LeSLeJj+C0yVQ4Ev5FNO6fRYRo928euvx7ItLS3k8XjI6/UyYHIGp7OONm+G1em0W/QYi85EXCoultYuOyVTabLWGrqyrjwbd8U4FnNxMBjMdKvABIIPBJ8P5AsxmmE9770/1Ry/4akDJyU+Pqs+FZ05Wm7bT+EMYJjrPAmYhNBH3ylC7nfJYAEwrCTabaOX/GvsORdfcN09KxYdA3Xm4iKxdTdC1NeXV7jdbiUcComOjg4BAJGIh5FTs4aJPe5cYmY6pdNjaWjo6SSfz1QfAVO2AaahsxNiVNphYPt2yMq0UeMaIYWwK6qArKmxkaKUKxW1UHVdFcit9ESmGmBaqMCBiIeZiHkmZf58xfnrL7ol9Mzh33r7B7864Prj/zXyqKs+Kdv39YRaxsICQQxICVlSzSxErscEgUAQyLBem9o447TVjz737HWnfGnmYuicj0f4FCAMg0U2GrVVtrWpirLC7vV6KRgMDtn2XoTdtVwMmZACgQBVVHizjY2QiUSMDzvMZQEOtyIcRiQSYTAjlfpAjB7t4ja1VSYUW1pVIeEE6srt3GUvo2zWztgGdFgg6+MOw93W1l1/U9NsNRz2CwCypaWF7ph7mTWgaTmdjomnk37PNT9Yc9qtzbf/5Mg/nfGc+9SLPiyfsCihlEuhQhBDSqaBOWmvuCOoUofhzGzbd8bG5udfufZYH4UVY3fYC3JeyV4QZSJZO6JeH7nOHlMMo9yojUSGWwkt0rR8YMmucoBS5t1uhHw+BeaaT8ygcPg2OwBRWxuxzJvXpkQikKNG2aXdXkm1l3rI7W5TTA1hAjZtitF+mACrFdK2HRIdgExYFFXdbk10pRSrzU51cKOzAaLe6xWhUEhh1gSidZaOiMd2661Xlp1+6KF2R8zVHU5EOf+QadI06O8XfHnzV379+EPfOP75c56rP2XOivJxrxlWmxAKCwBGj80b/XMDAgRBgYRRnu2qmbLptb+8evUR36OwYrA2cP8WWXXNqgpU1nA4bOGiMaJHHrnJmcmkkhUVcUqnHZYVK5AYpi2AcrLOTrtyByq7sLxuJ0+3s0cTzYBIHhZTRo2aLFetWigBoLbWQ+33tDB8PtTWRmjHcli3Whvk6NFx1nW7klobFVmn3SITht2mkq5LCLuV9FhWyRhGl1Ff7zI2bYoRAChKpRKPJ2hUOzKpykpLx9q1+pRzXEb7PS3sD/dRl8l0BIAlM/nCb9dcsuzarx/U8d7lYzKbJkBnlqY3sWeg+htSBiSTFMSUtNjpg5HTrjz0t6//jn36kGwFpl/FLyIRDwGQwWBQhkIhxe/358eWAUAkEq4EANjtk6i6GrrXCzVHSUOdzYU6624d/Jy9v0e7yi1L3ctTIMDNAE4++c7Mjh1R7uz0WMJhoLkZMuLxcCQSofZ2iDYAFRUx2rIlo8rN2xSrvZ7KM3YWhpJSVZI2u2JJpqxUbxWyrKySMtGUtaIT6mjVZbXHy8jptFssDSPKXW7dWre/y9L+VtzSNmOGWoKlcj6WgIj4b/6D20/6zfN3Bqbe3Lis8qCHd1gqIMjkBr3Yfj8QxEIyUJZJ8ZTYW7e/dvVhcyhMxlBlgnEds0RjY4Pa6K0tX9rUZIlEItzU1KSGQiFLvu0im43aMhm3kUo506efHkzW1prUgj2j/g3YBV5vSx+Oomma0DRNMGuCiNjrbeFwOCRmzgzqFRWQl17qoUDANAoFAIlwi5FKxYxIbTxbU2PVMw5VX9PZmclW7LVjS7a8qz2VThrbk9vc1pGJKruQhpEwrJ32jH2sW2bSKU45kmxJkMxm0pzRWcBSplTXusW+drtSZCTuhRyHJ9ZYNH3vog3T73z7wkXuk85bXzZmLRQokJClQ1J6QwAkCWzLJOWUrW/duejHjRdTWBih/omAAFAgEKAdE6Pc3l4h25E2NtfXi0AAmAagtrazmwOJUaOsZc5s1FadWmMPh0OitRVqU1OTZe7cy2zF68WngH47IBTyCZ8v3O9SRBSUAMjnC0mf3y9DIZ8ybpybly9vo3nz3EptrSnL+MIhabenJZohX389lo1E4ulYLJYFgFgsZkSjSGFxS7LxoovS61FvjI7HeJMjRlu3RqUYNcJIJhPcgWS2A8msVR0hs1AtmzsSylarVTZrmjJIH5kOHwYxEc781WN/fnDsnLM/qPS+AKtFgBmSSxBBof2AAAEICVBZNmmZvuXNe5762Wmz/GH0RwQcCvlEYyNEe7vXUtnWRrUWl03X1ymBAMS02VHjvffi3RFKFJp/y5iOTPVWp9MpayMRagTkMy6XZf6SJXq47xr3qaAgVrDb0RQKadbOzgZx8cUXpzAE2SIvALndbmViNMozg0EdAwiVzCCi3r+VEqICAJobId5LxpS6REPud5uyDmmjsieocyjcklgDURDy64++OvoHy6756ZTY25dXZTtJgqQgFr0GvkSJkiGFgNhurV733Livn+T/WVOLpkEES1oMmZ596OFyqz1OmWoHp1uTXGW1yvaKVtnR0cbRqBlkQ01NTZb6+pRIJJboHR1OMWfOvGzfwj5V9Irqya/vzEzNgYCSG8hBUWAu7hZK+wlCzcUPAoGA2d2BQE7fH2ggGRQKh4Tf7zc0TVMbG4GZM4fWtuK6hdk2y4KfnTHny5tfusmZ3lYpmWQv4bBfkAGFlc32uvdvP/LumTddeE6s0FmWh6Zp4sgjx5dVG6TomTSzmlG3tJdxtqKiq6NjIUejdQxAFrKvTzP6Z2fRQxwD+AOGCmYQ/BClpGgCIGHG+4cBRDzgwKcXvmUSKTMeCZz/tVltz945KtVeYxgkFRoKEUCHBepq+75/Hte04Vz+RUb0jkIGARrNm+dWDjzQqaY3ddq2k2FUVyvZ5Htx3uLMqIZRY1RUPJ39TwaFAgBY08RQTM7DIICShJxj+eaS/Yosu+vl748q05NKO1XpG2rHJ+/81uXbQdYM0Jujcy7m3/cpBHWa7l/FmB+85NQTo0/eX5fcOBqSDBAr+coHgAGrqrxbPfWKL92+7A72yV7qITOL5kCzsHnbLdIaV5MZQ3QgkQFsSnXKwa+sXJkEIP7jBJCHpkEEAsymU6dO9/v9ks1R2+VOzxPP1fPvGvOtd3///ZquTWdas8m9wawaJLI6KV2sWjfpwrK+U5St3Gobsa61bJ8lT4w+ek34ih+1I2dlZkBAAwpn2y63TYOgoJD3/vJ7jWdueOzRuq6NdZBkADygqicBFgTuspQnn9nrtNO/+svQomIP4qJFmtre7hW1gLXKCWXVx5uN2lFAJuXg7faV2dra3kvAp4acAaKkQMkMCgQ0agREs2mDF4FAwNhd26Xyg//I3B9NO/bjv/5pTLptErJGjyUu3wN5y4cAwAoS0pJJKGXrE9aq1zeX77Ww2fv1BT+7xCQGAiDN4I3doi5zLtJk3o1zTjxz3WMPj0q210o5iExAANiUBzZaR7/3+6MeOv6GC07czAUccOnSpZZVq1ZRbS2slu1xymYcvMPeIW3b4pQe4WB3Gz7VJSC348dL4zo6xPQ5c/oIl7nNEYWzifr5PiiYQX6/T4RCYQl0cw5iAJc/vbzqmgXHP1efWnMYMshKkALqMeIIJnMjCLFZH+ccM/kQT6jYRhUbtlpd//7ENfnx3x9/x+J/zNx3GwDkXLa7TAh5TvCgdt5pp0X/+bArFRshJbGgvvb7QkgJKawk3qr60qNXzXlrTvNk6sw9kCOCJsvmD8vLHFVpzmZSjNoKvb29Qlan1lis9TXGnuAAA9r3S93f1DRbHYZ6BZiRTaKysk1dty4i85qM2akkX7j+xAsb17/wAKUzBhMpQ1zKeyz2nCMHBUixHVvtrtejzvG3H3rTi4+DKJsXIHdZSAUEkSof//Fp3zxhy/P3V6Q61e4wNKC/KcFgcKelTD639xlfO+fGvz6eXwqYmZ555g5rIqFYrHE7VTgMkbQjW1VllTt2ZMTq1R8YeyIseQAnaMFNDNJyYdJOZ0f3jMpb/vorXNM0sXRpkxqJRKhsk4OczlnSZzqNAAAelta67WtnkcwwCH0DnvofsvyCYEb3SjB0GHY9hb2S0cMOaX/9L23fdb/4wrUnnTfqHa4ggHNh3js9qQiQ/FVdOefmJ/76RvXUW9lmEQD3dimXCkAj4gpOqodsXvKj05ZyOUwZBYFAgPR1dsVut0hgKzqQNWzb4tTeHqOqrVFZpzeIT5UAtH7i3pcubVKLBzYc0CyBgBmtXRyTOJBzqqWlhaLLohYAaK9olbW1EfL5PDnX6TFi4sINVcLQR/e7v6G/4Sq6LswrChMgDUikMnJMsu3wozY1/+nl+yY+/tCvrziMgkKa9oddIIIwDPaTvGLaPf/3nm38M7CQwoz8VrR+CJYV6CT3ym488ppHG39EzMQABYNBbsOybFsbsmVWIYG0kR7h4M7OOLdXQKZq5adLAKUtVMC0abP1YDAoCwe2trH0vYN5JkOhkGyDO3u6203hcIvR3t7CnZ0QzEAE7WJ53V7prKVs3QBm+9Io7mzq+RDmDmIhDUg1k5LjE5+ccNqqB59+5eov/5AVO4jA/RH/kBCG/OC8KR0P7X3+Veuso9cKAYHBYgoAkG5gUsf7l99147UzTGMTEI3WsdO5UH5gFxLrALRFcWDGbQBeo6Zjrf4f2ZlSSsKfOTOo74zkHwgEyGqNKqucCfXii2eo9g6PLR6HtfkBzZZqm8G1XqTWOPZfnBFlDAYkiIcuWQz8syAIJgjoMJzpba4jYq/fvvzSff5y7iMvOYNByAEcNoNVyxKg2372i48Wjzj8+oSlwigwcvaFaf4RkJCjuKPm4LZ/fY+ZbYLAgUDQ6OhwimM6KnXE40ZVFJlp0ajh9/vlyXVH7XEC2N1CJwFARQVkdUqKLVsyaioL4XAg0wpgQV0dNxMZT9d/e+HHZfu+AgsUIVkCMKSElAxZEOzdy/pTsqYSrc9dUiQTI5Mx9kss/9pvX/raM02/umqSP4whu25LlMsMSeef/MQjkbLxf4RFmHJIUcV9vuvM+3e1Hn/rL6+alL80e/Y8ffqcOVl4W4x2rzcf68mBSIT2KAEUZvDYTWCv10vweY2POqy6IyNFZbVLVFR4s62tyHi9XiaAa9a9vHGx+6TgB2UHLGOrVYEKRagQQoEQAiK3ydsM0mYYEiRlaXm7XwgwMUFBlvW6VPSwr6x58OnHfv7Ng2gXiAAM0EzS5026PLDOUrvGjCwacCkQYEgX4iOPaVv4bc5Vm7dg+vwhGYlEOOTzKYs0TXW73cNeGXfuPbrNsLsfoZBP6ez0WA6p8Mo3OyNCUSoVw0gYF18cTBXeN3++Zm9N1Iz98urHz9i3c/XR9kxXnYChCJZldujlqtSdlaRXgbKFPMGQRESFMf9DAUOHAnWb6li3aMyJXz3n1+E3dnbXD5srjXzymuO/ffyW5nn2TJqZiky4BT0rASkItEUd0T533Hdm3Hj9/31S4DEkoGcieltaPh0CKDTw5L/vxv2E3chbERsaYD0w4zZayuLWZNKRmQZgldMpi6yPZq4gCIBU4B/pcmzbSCe0v2TzJNfbvB1L3XtnooeP1tunuNKxLzmN+CSHSDpgSECCJcACQxfspCRDqKx0WKujC/c661R/8MF3dnKzh2nReoXtHz00/l/7p1YdDZ0McM5UXDSCZs4CSFiFeLFsyvXH3PPuL1njkvUy857hAJ8mNE1TvYDwAXrA3O1sIKeKleA6lDeVih4vY8GvCiB1cchdbzgv2njv/lNj759en9pwWp2MTc7F/EtJIJE3JwwQzwcAEmQIhZWYfeSKxxouPHX2dbct799/3z+6zdnaN846c/2Tf61IdVoKfVslYECB0qbUvOG+qv0omkyZQhNxr1ceTkP+25BPB9PR0SFmR6PGMDeydL+7ph2jBNAogaB5oXtvnorzb7577FfW/fnsycnl3xpvtE+Bkc1v8BS9SuknmEMyGcLKygZb/WtfvXDtsa8eSalS/vvB2soAaDlbP5w76clJnR+fgEyB17BwFLm7KZyxWOWzrhlfPeO2F/7eH/fZo3kCdzdyaqMBwJiTm91DMccWRiCZVxolmUtWd+cxQNB0QnLOerqL7/Dd9uDfZq/+w8VTOj+8bBTHRiEDyWRuAOkpGD3aQu66IFaQgb4XrT/8wUcOuJXIcikHsgIDt7N4tnIAEJhI6Xd/4Z9X37V+ZgU61ZJMiLojYqSVMsrExMpzQZa/I5gtWd9/PEPFbsSQd9QWRB0hFPIJ5HyAmqZRICcgEcABaKAgOBTwWx770UUbjr/rtRsfHHPuOS3W8UtgUUXOosDdg148GnmvDEFFho1xXau/9+I1x1xMQZIDZQdpampSi83fQfP9cNvEe56P2se8BguIQLncdOj75hIEHRiV3vrly28MjO7PQvmZXgI+RZgBpT6fyMVFEtDDHXz3hva6ouWWX01PfHChLZOCJGKBIq9dfnrmB4ZJQjDF7K72x6Zcefh3Lv9Fa0ADlZIHljbNtuyYWMczZwYNkxeZ1efdxv+89qTvztr0wj3WdBrmdt6CVvfmSJKtinixfOoljfcs/WMpTeTzxAF2Br0GzQw3Z9I0jWbPnq16PB4qcCx17wK6dOPdW++aeNV1LziP/L+ErdIQzKaFsRi9TMls6ugyNuq4jx/+KUFwoJ9GZZz7q2htUEOhkAiFwyIUCglomjCZDOOv+3xtwWbV1QoFxIV2geI1gcBEBsZmoqcAKhDuS2xfdALoNWgBM4cAAoEA19XVGcFg0PB4POzz+brzhRLA7d7vZy9unb99/uE33vxSzYxfJmwVpvOhFBH05gsCaci9utZ+8/lfnt1IQZRcCp6NxNOtra3ojEQstZ2dlo6ODsHmZl2WAD303Qs3ra/Y6wWoBAHuXWfvvwg6MEKPT5vd9Gh1t2zTq0H/QzdysgETUd4JxYFAgD0ej6JpmiUUCgkA8Pv9xn2HjUj9JPLr1Dzvj+56xXnIXRmrzUxtCQziYia2yVTZpA1vBsAs8q7bPJhBXm8LtQJytMvFrT1tK2yovtx5QHgHVaQBKP35CBgQMMBVnG44u+X2UwAA2ueUAPrViHe6uJxYRwR3Wxu7XDFat+5Va144C/vDcgGmpa544cbOB/f95q3LKj1PwyIEySI2W8SWGawgCzkqvWnGCzeccTpgRhUV3tHRMUt4AWA/AGhFIpFQQ5pm0bqXAeBv7q++s8Xi+hjCzC3Q/XiBMJqTZqUqstg7ufkYQOnWdPP43BAANI2WNjXlD4noQwz59b3g0mAEw3mx2dnRIevqXGyLO5QGwKrldkMHg0FubmjUz1r57OanRp+hrbTVr4BSwnVbMD9zg8JWTiv7tb13CUFlX7jnDiLi2bNn65EA9FHr7LKiFfIAVZVtsRgFCpaBBVPPiG0pH7MYiugJZSuqqxsSqM127AdN76N+fl4IgAIAVjkTakjTrIs0rdde+rwgR/3Ly6ULzS0J8PlQ2eaiUV5vBgBcLpeSt6cHAgGj1rE5++ufBZa9NOqoa+OW6nQv122xemiWKJAB16Tbj1vwq68dRegtCxARBykop0WjRmcDREJRLI6DXZRPhgUGMJ2yqxwT/tbFZRlwLjllYR05SIaABGx6cspPOi7Yu1gdLEkAoYKQqs8CGIDXC1VNpsvTE1z2dofDomka5b1evsMPtxbcWvg5JPj9fjnKHpEAjLjLxVMcMWpogFXTNAsR8czgYp39JC7+1sP/bKmc8A9YhQBzsTjW82lmA5F27ioft+n9ORAWlJIFwt4WymQg2ox20dkJ1UyD14OX6o9dscNasQECpbUQmHojDHAl6TUz5YqDASDs7xn3kgRQYt/7fyU4F1bWrC1SsBnWpEoylYqp2cp4xTS3247D97Y2A4jE47u63Y13TKzjyrY21W6PyOUZtzE6HmMvevYTUhiSHwhk/j3quFs3q652EAgg2cdIU8DsWQdGdrYd88vbfzu+tKHGh2gU+n5wpSvaoXdEoLIpozIBeOq4S2Jx64gWKOitDRSYpHvkAB11RuJggOArqOGzvATQPHdZ1fjKRNmHlc0uS8UINZNJsZqAzHRB3xaPU6XaIL1eLweDQWMgTyQziLkPs+6FxsaAkViyRJ84sY6d0SjNX7JR7wSEwxG3Ib+kBIP4+Um/eXtF5biHYVGol4ZWaCYGwGBBEuw04ntP2/DMVKD3zCQCRyIRbgRkoq6O464YZwExr2meGgqFlPc1n3XNeFuqw+ZsQXFkX77aXksPo9rYPr7YHvCZJQBzDU5mAcBmzXBXZpuqbKnMKnpltkI60kYiYWyKxQgIAyVYPjMod3oY5ZJBmYaefnLxEBH7w2Gjubmn8yq83mx9/RGZbiGcwZhO2ea9jrs/Jqq3gSD6Zc099nrsm1x/SPHMBMx4yHavl4EIlizZqFvc7nQi8ZGKSERpAeD7S9q6vmz0hylp5T5yQJ8XBiqNZB04o4gC3eQz5wzKxxd4vV7qjETkpkoozooRqeTWLQDKhbFyZSqZu3fZNKDJF8qfDgMGKOyD8IW79/kZgIpz7/mlsyG2yf7rn93eTkQD7vjNcZIsAA6Hw71+yx9JRlf/+qNzvv/4EpeMnSaykMAAEUHMcKW3es2Zme3LpcJhRDweCQDOhQul1VPOEThUd5sze3rlb62byuqjScW2w66nHP3KtrlMyDaZ2evK8LPVtwOxPAV8JjmAz+cTfr9ftgaR2UdIqShdWUdXeTrVtYZnNzXpc+bNy86ZN0+fN2de1swlZJ4PSAD7wzAIKms3/3jvly87+PtrvlX7z7tev+mdaz65/52Nl9S+8vL3DvrJoXMfduSqGsTjX+K6BgKRXF+x9xM62YBC1bOXaRjmwBhAud416bKH/+EoJQf4w2aSDI/HwxGPh1vRkAGaM9G6OqM+8VQ66pywNiXKtpibCvptF8EALJxxHbryGUdhW/6rCIBL+9SAnusUCAbZ4/Eopn0cQP0RmdZWZPzBYHZUS3uyx9MHsA+KAEBBSAqTgSc3lD/7o2NPX/7d+scv/7Dp7SO3v3fX2EzbKc5sfOyI7I5Ro1NbDjmyM3Jz0/s33AtmlXvqHjoCZtc21x6+uAMVMQCiZBaQfNkGYDHSY09dMW9S7vlS0V5mJnRzvITDcbAFgGhsWcwfl+/XkVJtW4ZCqkLXK8fGV1QCPbkR/qsIIOeK7RZh8oabgmBSJtM8mwVMduz3+/MCHvvDYRnKnQpKBKYwDCms+NPVZ37p3e9OurXtiYOWzdz8ypP7da4+25XeXoO0LqUOAxJSSrCUZCCt6wdl15z73NXHfZcgipW5wUEmxSw46MaNcUvlclNCh+wzN/NWAoa0Cd1Sm9jkBQC09B5KAtjb0kIA0AzA3dZGqqrLtrY2QhgyfOCp8aRiXw9Cb4NQTx35elhV2K5y50GAmfkE+C+QAUKhkBKJRBTkqDwUClEkEiGvuXc9C5hOmmAwCOQYZ0EgCAAgb0ShIKSZW1fBT+feUHvWJ49/w51s81VvXHhYFSUtMCRggEGQEhCCeuRn85MVSWQIPcN7d675+j6rjfsE0ZBS1OSRZ+NEls4dP5j0NtJ0eHeGwFIlEBgwUJVN7FeyGiJEPJ78RYlp05RYNEp1dTAPr8yAdWHf3P1oMSfoWewlsaGktsSmgdRHENQZ2IMEkI/WyUXjALnvOfOmbADUCkBGIhHd7XYLRKPdz5ZM85LL9oEwpBnqJDBh7lOOe9fcevQ+XavOr1l2y9FOdI6BrpukQjCkKfELgrk05BtW1GnEElRmZKoOePOZqjVAqsclPzSY6pxuJCzV74JUgLPUa2z7DBLDYqTGAgoQ1rn4t2AwmHczIRAIsMMRp8rKSaaF4Qhku/5i35w7AbGn5OLFVIKgMBxlioTMKoLIAEB7hACYmcJ+v9A8HuWOO+6gkM+n13o8dMcdlyteuNjuhrosikyjebvAsmVAR4dRfPwrYCZaQrA7dYsBqPjLz885yLMt8p1R71xwYo2emKAglT/YM5+PT6Bw0HuV2PtPkUuwkhK2+Ie+k3fkfcDDgc9jDnXMUvVu0lBkGXIhYNRn6HMdBCjZlMvMHlSSTzARkaZdaPN6T82uW/cqotEoIQggACOjKAmTh8leZRa9pznjjfTo/Csx9oAMoGmamDdvnlo5Y4bqBWC326UvFJLL3W6yJ8vtAFAVRaalpYXbzahefc68eXqBNZK0nBQPmGnXCBa+6abvjXvtiuk/jF4y6l+ntv7ztQPjLd8fndoyQcmkGFkYZpIAKMAwc+wyCCSw2T7q9TWKNSWHwf7zCOQ+t5c5EgZReuDaTd1RgSyHTFtEaUaeQ0PG7/fLeNyRDgaDWWgASGHDgCVX1MDtJMBiUe2Hvo5yI/deu4sAqDiGDTDXdwCIRqP0CVagA1DL4nFrIBCwZLNRW6Vqt6QqE5aZwaAxY8wYtXMEynPlsFagugVzUnztog8qn7762LM/+u7ej83+6NE3D+t45/a6dPTESr3TjgwbkCTZnGWK2Cn3MDEIYruo6Pq4ZsrTkPpwCulzqzBU4iFmDSApLXjVXJIHuj0UConeCTQZurBsZjMiUgz0rPmbUVaWbBV5QttpAsgPeCjkU+bP12yNjT3cxNzrr4lIJJJvj15Xd5RuBaRdCDnanq6wpWFNjuhKJxOVDAD2yZOloieyaG4WDAhz0GEws3j0uq9Mf+fSSbe///DMN4/f9Mrj+3euPseV2e5CRjegI382kAIq2sEz1NHruU9CANtszpaXZ/zkLdZ2boIEcqrg6hH7btOFpRMElr2c9IVggMFJxZ7GEaZg20+zORgMchhAR4fTPOMh9/wOS9VbKSmyufjAfp1QBKBL2NLOjs2KzAXC7lQQhaZpuUyUDktlWrUkbDHZ1ubK1sVi3OaKUV3MxRFADwaDsvuMXE0THAgwBQJ0Vy3KDSOWjcVcWQACCMpACwjwgcJhA1Bx3Y0/rjtjy7Pnu3dEz3amtx9cKVJW6H2k+IGZ3lCYd2/BzIAqlDccB8097J53f8iaHGwnDwFgn8+nhMPdWU3zQUFEzOrH35vw1MSulSfILOmCuJfMlXMa67Ar6iLHYT8/du5rvxpCnYVvRgTwV5uWVs99/eSX67LtXmmQIQoTTBEg2TzuNmWxK0/vffIPXtv3wodu+fZZCRqEAHJnrpnn++ZSs5rm1JBmqa2FbG+HvbazQV+eyRhOZ5Qq21yUqItxx8I2njOv/xQvuYAKGUCwYBOGgm80PVRzycr7G/eNrz7X1RWbMQKdtdB1M0mXgCFRtE+vP6m6sIuG0o3ILf3M6FTL5RN7nfi182954m/D2MpF6NFweggAxA9r559w6tp//M2Z3V4FCV3mJD1BYEgwLFA/sdR/cMt+V59837VXrB/uPkqzHsHP/OjY84/ZsuShsmwKQL4e8xYBBqxQ3in3PBM4/pFznzx76jbOq9QDFZ7T0bmxEaKxMWDMmzdPtVqjSkWFg4C4UdsJ0V4BCXiNzs6IBQAuuiiQzh/eXKqxyEvx3YY/FU/84qxpE7a1zKlNbJpVo+/YV+G0OejSVN1yp2lQcWElh2GAnhr4d5IQLNbZxqz81UE/mdV05ZWtedW1n5p4oOxn+fclKPzk1Sd/5fBtr82tzW7dyzwzNFeCULFCrXt3Qe2Jl1110/0vDVPW7N0YZuXfVxx93bTt71xTzTuquje8C8AQVrTY9124wPPtK35+xTUthbUMqAb6/X7DzDUHAcBwOqPU1ubiTMZuRKNxA4Bwu90UjUbY64X0wWsUG2mQV91aQBSGYQY+qLjpth+Mm7n2pa+O7Wyb5Wh9+ugKJG3QzY2YIEjJEIL6Ud1K9UB/6N9q3/t5YoZC2Gob+XrTD3+4lq+8so/2V3jku7kxNTLgiBHADIPot/987LYbrvhoxsZFc2qSm6erUrenLNZNG+xjXv7z3r6H5l177doBiG1QmGsBGccx33jfdRcumbb1jfNc2W0HgtmesJS3raloeHbhfuf/7dbNazb8rIg39tt1+WTKTU2zVau1Tmlthe71tnD+5M5PPlmBQ+oahMMTNyZPDmaLkzpqGkSgBaSEYchcVZ7Q+5V3Lv3hCfvEV57vSsaOdnKnC1LP2ftgwFT8xaAcsD/2XsoKNgQwAcTgjNWOZ0Ydde5Ztz7/l0L2nxN4BdCqAg2ZYDAomZnmzZunLly4UIbDYaOfAy3zzTAPIoUFCK2vHBmP0dZLJnWChMwp/rucYSxXj1kOWTHhoQ8cB/L79icmnLMDRypJKmGNBgbgAOFwSDD8MuycJTs7I8rpp7tp+rSgEQp7lE2bQHV1DbTZqqtHtJhxcuZJHiAEciw+CBkEAGFF+LqTph6w9eMLav91zKk1mc79BKeQk93znCKXkS/nChuUXQ/zeh79EA4zMRFTTFSsf27M0a8Cz5tOnWDPPV5AtLkcXFdnnlFIRPD5fDIv/OUGnhig4hNYTUcdCMhC+EcnYgDEtwFjNx8nb3IcEDgDcf7E+AogThg4hd2QtIBQSLOOG+fmBQuihtdrJn5c5VwoAZ95Kpe5roO6TVEqbr/pkoYZ0dfOq0tuOrk6GT+0UiQt0Lm3FD9cXb3YnFosBPa7Wg9yD2BAhfJ+xYRFU5o+OZGIsoWd5vP5FJ8PQMSjRADpbWnhnJu2fy/fwL/lsVsGvlQdRV3Tbz1DMgX7/cEMTGMP5YQegxkECpupz3Pr+sVzm2rPX//wsWPjrd+s+fDPM6rRNaJbiqccizd19cHX9sHYfOFvQ5n5A93HIFYsaLPXLQKJrOxm2T2IRDzkBVB4JvEAGNwe8+liyPr9sGZgXyleAGzQUzeef8T49nfmuBIbG2szO8YS0j22eNMKPvQEiqUGvr8BHEzVG2zgYUbTCjBttY9IPDL+G41XXH/vsnwSB2amOy6/3OpwuajCC4kIkLdvDOUt+juv4L8Jgw5K96AD6NGJLbjntu+PO3zDK99074ieUJXsOKQcXVZk2UynQmbS550yxw7b8r5rkCApFBbLK/Zdeu6cVce8NZ268uw/FAop69a9ao3HHYbX22KEwz74EP7MRE0PBf0uAZoGEUBu0IPmbL/wiX+PmP3qr0/aa8cqv/Pd+Y0O2emE0cPiJYgEsRADxcANhk9z8EsYjgSYoSjYZK9ZtGy60lUokZumbEd2fGWlrbJtDPk8EY7AI9BbzR0u9jCJD4w+BMA5p6UpxQvs//dI1S1vXvfl/Ts+PHPkk77ja7I7xiNvqMl3RLe7tei99sSrDqYxFN6H4nuJAVa2c3kqUnXA34A3kV/icjcIl8ulJJNR9RNAtwNqQ0N3tq2dfbP/msEH+hKAaYYkC+4NfvOgaVvevcD95LHHOzPbDyxHEr2keDOa5j+/g2g4i0zRvZLBQgXFbNUf3vydB9+jXz+UPwwCANAIoDUWo7jLzrGYnd1ud7a1NToUIfAzg0ICIAB8y9yfjT91+eM37/XJY6dUc2c5dMOc58KU4iG4dHBFqRmWn53FEvtggzaQjX845RSixL2CmCEE2i0jXlyzr0gV2/7bvS2MiAfOTMKoQyVqo1GO9i3mM41uAmAA/tDS6rNf+PoDE7pWzkCaIXPWOSIWxGY+igE7vtT1/iT6Uiil4w+EoRBKf4+alhnRyTb5cdnYfwEfIFwUkNmx0CnqpkG0oZJXJqB7vV4K+v2fm9kPoDsAQRCEfP5d7bTxibUzkGbdIFIEuO/hCkMZ/CGoX/2WwRja7N5F+YJBkgSLmFq1KjTpvKXA0/AVpVCJ1tVxNtouRqE2MzsYYALlW/e5QQ8nZ4Pc8TVHksywJJBSaEvIe692Bbuz6wpn/k62S4AZKqHd5nzjqe9euKXYHs/M5HDELRUNtTq83rzU/7kafKCHABiAkmWhAj3meAA9HTycju5vsPsrYzjLRP73UhxnKO3KfzBEmq28oWyvEFhH2FcUHxkIkCvu4NYHmvVIJJKf/Z87dL+01gyscez/alqUQbBpIOl1Z/GgDqc7ill6YVnFvw13Rg+Hs+SWDYYp0XQolRtCe3/1FQDwhXqzfwoGuRXIBJqbB9xZ/FmHuaEC4MYA4a0Dvr6wxTHpKdhURQELYkgpIbl4wAq/94dif3up60Nxl/R331A1heJ/AARYQgHarSPe/9PV3zPZf1+PnPl3YJcXv/9qdHOAxsUwjtz4SseLE8+64UXX4fPaykZtgMUihNKdmtwomUN/KBiK66Q/whqMyIrvHZr2QBIWbLDX/AtEsjhzFmB6AL1eL4W94d0hAQ0LRbmMPlWIUMinICcAGdaxutvYtjLUqF33wP5zzn6u9sjgCvveSxNKGaB0h1obAMk+/TzQOj6Yu7bwO6P4/I7+ny38Lb+UFGoSJSBzod8xKo+9NvKQ5wB0b+gsKI4A0xRcENm8x7AnHUh0661XluU2GuTXOWLtGCWCUWJyIMRfv+vPteesfPSUSYlPztkr2XaECztGQGdAQkqYpqE+5Fo44MP1fhc+M5BnsFR5Q1MNDShQPi5reG3WSauP3eCnJBc9mduylg/q+K+y3e9ulGQ1Pp9PCYXDEj4IhCBJKIxVuv2ehy/1Tmt7/bz6xNoz6vTt48HZwn13Pd6/waT9gbq0WMXrj2sMl5h6rklYFbHYMfXmxnvf+ilDDhSO9bkefKCfrWHhcNgggAMezdzYwgaJfSl16fX3Ljus6YOrbpl63QnPj/ryzz8pG7tsh1LGxctDnzU9j+KloNTqSiXuK0YpAbAU0fW9xgBEnO1d7zk9TwASgRLrf/7pfGbQPYWBDsj8tDAUjRsAWANEINf1YZ9P3H1pyLL38n85z/zkDyceEG/xj0lEv1yDHQ4Y/SwPu9ME3N8bDPKsZNP3v7rM/dY3z3y38dWzancMcuTr554D9N6pwkzNgYACAO2A6ABUpxd6JAL9MJfL4l+yRA+Hw1LzePjW5XOMaQvnbZ7zE36kKfLGgjNWNE2ZvuWtM/ZJrDvNbcQniPzyAJRW63Y2yqc/DOEZkQv93myrbX7lrNE7uETo1/BL/WyjF8sJBAKUdLmU1gao8fpym9Ph4EgEEoCK/QCfx6P4fD7RCIhlAAIejZsWkDH3qd/ucIyrf/XL97z94596rznu6epDLv9Q1C3dDlsWKEpnPZAVbzjOnSFI/IXl5G5RklyWXV3RsACQgNb3Ed9nLEnmrqLkytnU1KQ6s1Fb3F5O1g4hMRpwZKTYAmCUMcJYnfrAmBJzGY2BgBEIBCgQCLDJOZrRGFxsEIivuuLbZ3x/U/jRcXJbuaTus3d7MBAX+BQgQVIIFutto5dfNP3eI/992Tlbi+3/Bfjcs/48+hWAljY1qS+nPhAOh4vUOKzpVDkbzGJ0DclNRpdhjUJm3G3GwoUdEjAFx7w//Xc3a2PPWzEvXJNoOxQGJEQ/eQj2bBcbUKG87fA8cfC9ER8R5TdpfSEGuj/0J3XyKqdTOhwuymQgbAqktU7IMkXRhTHCqIMbFYBctgzw+XyYMWaMunT2NAsFIW+76dpx/uW/f7amq+1QaUDmwsVypRb920PIOX8oSzZssNc9BiJDahjs4KYvBPpVOyK1Ecpk3IbVagpJmbbNYoTDwVujUZmKRvUIIKdNM/cPTnG9Z0yftyx7992/rT9/5YN/rkttmgQduqAS5Q+py2nAP7vLGeLwMZvWv62iou0fY45fDKDY+ve5tvcPhH4JoLEZsFqjSgMakEpWssFCbN62TRntcnEkd7hqNFpnsA/KzOCL+u9+99PJvrdv/VdNou1QmSUDhRrGsGd87ubBjEFDcQQBEATT+WMb8dF9U37STsCw8/58XtFfWDg1A/KwuIvb9ZhIJhJcVqnrHdb1emLJRj2Y2xa1dPY0C4Upe8/vrp3s++CBUE1n2wHSIEMQ9y9JD9nyMMi1ofyWBzOxoiJqG/0sThFp2Xfff14k/cItCX04gKZpYtEiTXG7YV+lxCz2ykqqcwPtQsolSzbq+T1xrB2jTv/D29l7fnvVNP8H85+oSQxh8IGdZ7Y7YyCiHufPFpTveLf6gH8DXMj+iZnJ5/MpzLyzXrjPNC8pyOvD5Av5FC+gtrd7xWilXLHZYE0lErw1ChmPO7IeM2Ehsw8KBZpl003fneH/8KHwyMTGCVIWpSbZWZSKPRiOS7jv7wwFiNmcnzy3/zdWAygcMiYieDwe3gUP3GeaaxBgZgLp7Oy0OI3NFgCw2uyU1qXYom8T1WlkkI4bkbgj2+Zuo1kLl5DfFzHmr/zuUaeteOLRmsTmOsnDGPzdxWiH7hAyYFWUZseXbp35+3euZjZK6f7EzAiHw8Ln9+ezLX6mB3ao6OYAqtpq7WK9vDMj1Y4dXUo8sUkpz9q5I5FS7JWdBEDMWtVRHj4mYP3jR98+8fTljz9S01li8PcEQxxiHflcgXGUpVsqxy0AG/05fziQM4HTHldS/7NQQ6GQYu+I2CCgIm0h3d5ZBrYaVRUOfXssxeVJO6+trBNetFib6y81Tov98YRTWp+ZN7Jry0hDklQGW/OLMXDX5v3vAw/xEIbHXKuIoTBtVR3LQ57r3mWEqXDnT0E97G1pYbS0mH98Bnb17i6o6bZIRRpApQMyntKzSNpASlrhLBSrDdXJ8vL2se0vydD4y2jWJ/edcOraZ34/MhkbaTBJhUrk0duJbmMAxGCoJEwH0q73PQFQcs6fTXbny4svnr4NfReO7u/+gjOCvyiDDwDi/CuCcVsdUtkKhyizp1lVSCoKpGGB3pXEtn14pfj71GuVk1c+cPqpa5+5f2RXrNaQJMWuZhntZrTExJCwqPTvqoOea7OM2AyAB8ix3/P8QD+b5YsutssV5Q3PAUafUzNzxRRmOf3CDHweggFCuMVoa2vtXBd3JI1KNZPpgg5ZZlSn1iqvO6eVn/T2nV85cfWz99YkY06DSYrijJzDQa/4PWIwM6wW8XKV9y83TP3lD1ZX7bsIClGfM3GHXQ1JCNBWpWr1P/c56xUAfY5mg9kM/jyHfQ8GEdA0ing8HIu5DFVtlTUda/XObdCVeKtt1dgjbBPbms84rvXZu0YmYyMMaXrUaFfiZHPPSZiDb1gsYnHF5D//ccJ3rl08cumaN2qmhjaqI3cAoP4OXCpVXp8XI2YowGabc+lfrrx0E//P+FcSZs7ZQIC9Xi87Yi7aFHPR/mUtynuWSfb9Pn7Wd/yqp29xdW2rMEBSEbs483OQRCyYWbdYxEtVU/5499SfXnP/Gz9Y33x3UL5Rf+aLn1SPewSqICEH4AL5pDMl7sg5f0SWbIhW1D0BzubZ/xeOxQ8GNRgMMgBqa2sTVftVKYcl1tqeqT9fHPXR/HMa175w04iu7TZJJtsftLT+urjAsCOJWMCc+c2Vk//80MGzg6Flv9lMYTOHZtW5T21fUD/rD/vFV545xtg6BiCJ/uSNfoaTQUyCKSbKNzzqPuYloLlP2rf/wQQBIJ/PJwDgDI+14n3XoY5DNy782qwNi39ZnYyX5dd80BC4/iAEIEEsiDmrWsTiqil/emLiucFLX3ttbQtgRDwedsVilkPUjaLp6Ots3/r3nBuO7lh6GTKyt0t5sLpMGFCgvFc27vmD7l95EhHJ//n+S0MA4HA4LH0eKK9M/IZy+MZ/f2XW+sW/qu6Kl0n0DP6QMED3SuoZ/OaqKX960nNB4O74k62Tw+FMzr8gKva2W591eLIXvfP3xJK6o/+6UR25Bf0dvjiw+ZckqVhncT0HEvJ/vv/SmDv3MpsAANZAfzzsV3Tih/PPPi7afFN1Km6TIEkwBb5dkfnAuZnPzFnVKhZXT330qQP8N9yxZEkrBRfrOWeMcLvdtK5rczYYDBqNCMr5vv9buqJywh+hKBhQFiiCBDEERExUdLxWfdA/Ae4+weN/6I0rrrgzbYpSQfCXVi2onxZ99ReOVLxMEhmCctL+ziKn7uXX/IxqFc2OLz2wYP9zA7M6XtpAOcNLIBCwHHroWHs2GrW53UeaccRB8KqJlH56nxMeiVpc6yEgwFQ62W0RBFhCAFtUR8vjF9y3kgAES6h//4MJYarkxIeveeGw0amtDTDAxKwMe8pz0Sd6Zn7GYhWLRxz8wJ8OuvTnc594YvXpgQXJgrv1fRKVWUdlglOpD4SmaRTQNHpj9jRLZsyUjR9XTwyzqhTHFvc8XXyZQRAKNtpqFrZMFpn8yRiFt2iaJgpcv19o7TCnTBFq0lsnWUhn0JAOSOiNvoPQPfPTqlW84Jh6/9++dLH24PcuaqPFi/VwOJwfAAKADreb7UJKe8ylNABWt9utvGw7UpwWf6/r5b0a/9amjmzLBZYWtK2UVJo784ftnW+N8D4BMAJ9Q7/JC6jhcFho5vHzu7TCfdZhHr8KiZSlqtUwUwL1d7hZaZSwrOdnftpiE4ucUx/6p+e8X10eXbgx74b1+/2SiFjTNHK73QqiUQvqj8hEAT3jNiV+++TJsn1li/Hi1B+8+4lrUpPJBUpU3LutEgKIWas/fND78Ip+2b/XaxQd/PyFXSLUQO7Lq2OPb57c/tbW0dmtLs4JgL1i94eIXO5dTlts4gXHQfOfm3zhjXcq96+n4LLCI2QYMFOsN82erTjr6vTKtpdUh0MViHYi5YqJWMzFc24Pp9gRpss88x7ar+Pj8936pvGSB7JJMKAQNlldL713gdrJJXb+aJpGPr9f+r/Ag16IXFJk0C9++NOVLbUH/l/WXkbC4MGdMXkUEEh+8FMWm1hUffCDf596SeB25f51NGdZv+cHTayrYzgcypbMWLVaH6NaUSfrFJfF7W4z728BLZ180sYPq/d/mFUFolAWKN5qwlC62J5ZXtnweM750wfBYJCbNe0LtftnIJgziQCwgWN/u+h3L1ZPnZe12xXBzPnjLPqgOGwLQJ5lpCw2sbDioPnP7ue74fLo3I00Z1kWA8y2xkDAaFNVmXQkuKxKqsr4SqWtPSZSKa/QNE3xw4f7nv2R8eRe5zy6Qa1ZDgWiO39RL4EzF/qlVi6/e+rP3yMAVFr65+aB9wN+odCdIwgAmCgz69yXf/jiyINvTNnKhGDA6I8IgII1HywY6FRs9GzFl+b9Y/x51x/56n3rw/DpgzWAiPiKK65I16dixsbk5lRyZYLtbpe+rz2mAIDH42FvS9i449offfJx9cQ7DKFCcN8mCYChENrtI99444Kj4wOd+PlF9v4Vo9daSgDoSErOumvpLxa7pt6YtJWRwrnZBfR0Zy+2bxrqOxUbPW313P+XCd8M/mHZFW3+cEsm52cYEjY5Dqb9Kh2UrYVwZiHWRtuF12yfCHg0Zjbo5qMe+NNGteZ9CAgG9Zwebv6PMtIiV5fXPwPOFrVy12xZn2cUC1PMALHM0El3L/3Fi86Df5qw2EkwYORlggL2b675wA5h42crps59uv6c4J+7LttIYQw7sWJra2sm5fSmLRaTPVc01OpwOJRG9JzHs9A/cft7NQfO1VUrhGRhprKFQYwsVIh1FueKx8ee/HI3SRS813Da8kVCKWnaVNBlBifd8+bNz1VMublTtZMCJgkYkiElk5SAIcC0Q9joH+oB9/1l/2/ePF/9xYYhHrTYB8FgUNZGImSNQqYNiJEZt+iMx7nK7c5v5JGsGeKOg+8Ov1l14B+6rGUkFJj/WckSVV1tLzkO/skjV13dxgPv+v0fCtDfziAzokpmiE54/YYnFh6148vxd35Wi0R59+QiYJOsyL5YceCt/xx54p2hzh9s3tnBz6MZkLW1UMWOtJJObWO3y2W8H40qyJ1OQEFI1r7TddaJ9/344hd/vmRcfPksYWRccbX8o4WuL8+//pb7I6YpcDCp5X/IY2geXmb63SUnf216+pNza/TtDSBCzOJY/jqNffLvp13/+Ev+mYndIVUxMz0QCNhUF6xdyRQpJKWjqzwdyRFAIBBgotyJtiQYwgLoKQvIkgV0DDDz/4d+MCSWSACYCAfevcA5etPqMgBoHzG566wfNsZvoL45AwtP2BwO8gc0NjZAXZ6BsHbBOlq4kusidhmtixpAjwSf8+9DACwByo3+/wZ/mBho/20v9OpwDeKZ2EmWxFFVeiTiYbe7TYlG6xiAaACEUplQViYq00M8Yg0wI3MVVyym7DcBSCTL7ckKUi0GqQZZkzbdkUU8bvRzYtdg7Set6CDHob7z5xjd7///PAhanLfYjM8AAAAASUVORK5CYII="
    with open("src/ui.rs", encoding="utf-8") as _f:
        _ui_rs = _f.read()
    _new_ui_rs, _n = re.subn(r"data:image/png;base64,[A-Za-z0-9+/=]+",
                             "data:image/png;base64," + _icon_b64, _ui_rs)
    if _n != 2:
        print("FAIL: src/ui.rs get_icon: expected 2 embedded icons, found %d" % _n)
        sys.exit(1)
    with open("src/ui.rs", "w", encoding="utf-8") as _f:
        _f.write(_new_ui_rs)
    print("OK: src/ui.rs: Sciter window icon replaced with orange icon (2 places)")

    # U9: status tip "setup your own server" shows because
    #     using_public_server() checks the custom-rendezvous-server
    #     option, which is empty (we lock RENDEZVOUS_SERVERS instead).
    #     Also force incoming-only window height to 390 instead of the
    #     remembered full-UI height that leaves a blank middle.
    patch_literal("src/common.rs", [
        ('pub fn using_public_server() -> bool {\n    crate::get_custom_rendezvous_server(get_option("custom-rendezvous-server")).is_empty()\n}',
         'pub fn using_public_server() -> bool {\n    false // TeleDesk: always custom server\n}',
         "using_public_server always false"),
    ])
    patch_literal("src/ui/index.tis", [
        ('view.move(r[0], r[1], incoming_only ? scaleIt(incoming_only_width) : r[2], r[3]);',
         'view.move(r[0], r[1], incoming_only ? scaleIt(incoming_only_width) : r[2], incoming_only ? scaleIt(350) : r[3]);',
         "incoming-only window height fixed to 350"),
    ])

    # U10: restyle Sciter home to the clean sketch Alex approved
    #      (2026-12-12): orange logo, small ID label, big bold ID and
    #      password, no "Your Desktop" title or desk tip, no accent bar.
    patch_literal("src/ui/index.tis", [
        ("""<div .title style="flow:horizontal; position:relative; height:1.6em; line-height:1.6em">
                            <span>{translate('Your Desktop')}</span>
                            {outgoing_only ? <span .link #open-settings style="position:absolute; right:0; bottom:0; transform:scale(0.6); transform-origin:right bottom; opacity:0.85">{svg_menu}</span> : ""}
                        </div>
                        <div .lighter-text>{outgoing_only ? translate('outgoing_only_desk_tip') : translate('desk_tip')}</div>""",
         """<div style="margin-bottom:14px"><img src={handler.get_icon()} style="width:44px;height:44px" /></div>
                        <div .lighter-text>ID</div>""",
         "Sciter home: logo + ID label instead of title/tip"),
    ])
    patch_literal("src/ui/index.css", [
        (""".your-desktop {
    border-spacing: 0.5em;
    border-left: color(accent) solid 2px;
    padding-left: 0.5em;
}""",
         """.your-desktop {
    border-spacing: 0.5em;
}""",
         "Sciter home: remove accent bar"),
        (""".your-desktop input[type=text] {
    padding: 0;
    border: none;
    height: 1.5em;
}""",
         """.your-desktop input[type=text] {
    padding: 0;
    border: none;
    height: 1.5em;
    font-size: 1.5em;
    font-weight: bold;
    letter-spacing: 2px;
}""",
         "Sciter home: big bold ID/password"),
    ])

    # U11: S3 removed the MyIdMenu component, but checkConnectStatus
    #      still calls myIdMenu.update() when connect_status changes.
    #      myIdMenu is then undefined, the exception aborts the 1s
    #      timer before it re-arms and before key_confirmed updates,
    #      so the ID stays on "Generating ..." forever (Alex,
    #      2026-12-12). Guard every myIdMenu.update() call. Also widen
    #      the incoming-only window 180 -> 260 to match the sketch
    #      proportions (height 350 set in U9 above).
    with open("src/ui/index.tis", encoding="utf-8") as _f:
        _tis = _f.read()
    _new_tis, _n = re.subn(r"myIdMenu\.update\(\);",
                           "if (myIdMenu) myIdMenu.update();", _tis)
    if _n < 1:
        print("FAIL: src/ui/index.tis: no myIdMenu.update() found")
        sys.exit(1)
    with open("src/ui/index.tis", "w", encoding="utf-8") as _f:
        _f.write(_new_tis)
    print("OK: src/ui/index.tis: guarded %d myIdMenu.update() calls" % _n)
    patch_literal("src/ui/index.tis", [
        ("const incoming_only_width = 180;",
         "const incoming_only_width = 260;",
         "incoming-only window width 180 -> 260"),
    ])

    print("All custom patches applied.")


if __name__ == "__main__":
    main()
