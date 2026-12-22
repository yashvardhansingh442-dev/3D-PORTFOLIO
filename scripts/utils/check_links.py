"""Verify all relative links and image references in Markdown and HTML files."""
import os
import re
import sys
import urllib.parse


def check_links(root: str) -> list[tuple[str, str, str]]:
    broken = []
    for dirpath, _, filenames in os.walk(root):
        if ".git" in dirpath.split(os.sep):
            continue
        for fn in filenames:
            if not fn.endswith((".md", ".html")):
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
            for m in re.finditer(r"\[[^\]]*\]\(([^)\s]+)", text):
                t = m.group(1)
                if t.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                t_clean = urllib.parse.unquote(t.split("#")[0])
                if not t_clean:
                    continue
                target = os.path.normpath(os.path.join(dirpath, t_clean))
                if not os.path.exists(target):
                    broken.append((os.path.relpath(fp, root), t, os.path.relpath(target, root)))
            for m in re.finditer(r'(?:src|href)=["\']([^"\']+)["\']', text):
                t = m.group(1)
                if t.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                t_clean = urllib.parse.unquote(t.split("#")[0])
                if not t_clean:
                    continue
                target = os.path.normpath(os.path.join(dirpath, t_clean))
                if not os.path.exists(target):
                    broken.append((os.path.relpath(fp, root), t, os.path.relpath(target, root)))
    return broken


if __name__ == "__main__":
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    issues = check_links(repo_root)
    for src, raw, resolved in issues:
        print(f"BROKEN in {src}: {raw} -> {resolved}")
    if issues:
        sys.exit(1)
    print("All relative links OK.")
