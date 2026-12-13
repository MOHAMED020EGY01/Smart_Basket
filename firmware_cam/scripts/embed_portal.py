# Reads src/WIFI/portal_page.html and generates src/WIFI/portal_html.h.
# Runs as a PlatformIO pre-build extra_script (defined in platformio.ini [env]).
import os
Import("env")  # noqa: F821  (provided by PlatformIO)

def main():
    project = env["PROJECT_DIR"]
    src = os.path.join(project, "src", "WIFI", "portal_page.html")
    out = os.path.join(project, "src", "WIFI", "portal_html.h")

    with open(src, "r", encoding="utf-8") as f:
        html = f.read()

    delim = "rawhtml"
    while f'){delim}"' in html:   # ensure delimiter never collides with content
        delim += "x"

    content = (
        "#pragma once\n"
        "// AUTO-GENERATED from portal_page.html by scripts/embed_portal.py — DO NOT EDIT.\n"
        f"static const char PORTAL_HTML[] PROGMEM = R\"{delim}(\n"
        f"{html}\n"
        f"){delim}\";\n"
    )

    old = ""
    if os.path.exists(out):
        with open(out, "r", encoding="utf-8") as f:
            old = f.read()
    if old != content:
        with open(out, "w", encoding="utf-8") as f:
            f.write(content)

main()
