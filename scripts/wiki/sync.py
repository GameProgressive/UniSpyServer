"""Render tracked documentation into a separate GitHub Wiki checkout."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPO = "GameProgressive/UniSpyServer"
MARK = "<!-- UniSpy Wiki sync sha256="
LINK = re.compile(r"(!?\[[^\]\n]*\]\()([^\s)]+)\)")
CHAPTER = re.compile(r"^## (\d+)\. (.*)$", re.MULTILINE)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def slug(heading):
    return re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")


def render(repository=DEFAULT_REPO):
    repo = "https://github.com/" + repository
    wiki = repo + "/wiki"
    manifest = json.loads((ROOT / "scripts/wiki/pages.json").read_text())
    groups = manifest["sections"]
    paths = {}
    pages = {}
    for group in groups.values():
        for name, source in group.items():
            path = ROOT / source
            if name in pages or path in paths:
                raise ValueError(f"Duplicate page or source: {name}")
            paths[path] = name
            pages[name] = (path, path.read_text())
    for path in (ROOT / "docs").rglob("*.md"):
        if path not in paths and path.parent != ROOT / "docs/wiki":
            raise ValueError(f"Add {path} to pages.json")

    arch, full = pages["Architecture"]
    chapters = {}
    targets = {}
    for match, body in zip(
        CHAPTER.finditer(full), re.split(r"(?m)(?=^## \d+\. )", full)[1:]
    ):
        chapters[int(match[1])] = (slug(match[0][3:]), body.strip())
    names = []
    for name, numbers in manifest["chapters"].items():
        if name in pages:
            raise ValueError(f"Duplicate chapter page: {name}")
        parts = []
        for number in numbers:
            anchor, body = chapters[number]
            targets[anchor] = name
            parts.append(body)
            names.append(number)
        pages[name] = (arch, "\n\n".join(parts))
    if sorted(names) != sorted(chapters):
        raise ValueError("Map each architecture section exactly once")

    def convert(source, match):
        prefix, url = match.groups()
        if url.startswith(("https://", "http://", "mailto:")):
            return match[0]
        raw, _, anchor = url.partition("#")
        target = (source.parent / unquote(raw)).resolve() if raw else source
        rel = target.relative_to(ROOT)
        if not target.exists():
            raise ValueError(f"{source}: broken target {url}")
        if target in paths:
            dest = paths[target]
            if anchor and target == arch and anchor in targets:
                dest = targets[anchor]
            if anchor:
                text = pages[dest][1]
                headings = {
                    slug(h) for h in re.findall(r"^#+ (.+)$", text, re.MULTILINE)
                }
                if unquote(anchor) not in headings and f'name="{anchor}"' not in text:
                    raise ValueError(f"{source}: missing heading {url}")
            href = f"{wiki}/{dest}"
        else:
            kind = "tree" if target.is_dir() else "blob"
            href = f"{repo}/{kind}/develop/{quote(rel.as_posix())}"
        return prefix + href + ("#" + anchor if anchor else "") + ")"

    output = {}
    for name, (source, text) in pages.items():
        # OFFLINE.md lives at the root of the release archive.
        if source == ROOT / "docker/OFFLINE.md":
            text = text.replace("](docs/", "](../docs/").replace(
                "{{VERSION}}", "VERSION"
            )
        lines = []
        fence = None
        for line in text.strip().splitlines():
            if fence:
                if re.fullmatch(r"\s*" + fence + r"\s*", line):
                    fence = None
            elif opening := re.match(r"^\s*(`{3,}|~{3,})", line):
                fence = opening[1]
            else:
                line = LINK.sub(lambda m, source=source: convert(source, m), line)
            lines.append(line)
        if fence:
            raise ValueError(f"Unclosed code block: {source}")
        link = f"{repo}/blob/develop/{source.relative_to(ROOT).as_posix()}"
        output[name] = "\n".join(lines) + f"\n\n---\n\n[Source on develop]({link})\n"

    sections = []
    for title, group in groups.items():
        entries = list(group)
        if title == "Architecture":
            entries.extend(manifest["chapters"])
        links = [f"- [{n.replace('-', ' ')}]({wiki}/{n})" for n in entries]
        sections.append(f"**{title}**\n\n" + "\n".join(links))
    for name in ("Sidebar", "Footer"):
        template = (ROOT / f"docs/wiki/{name.lower()}.md").read_text()
        output["_" + name] = template.format(
            repo=repo, wiki=wiki, sections="\n\n".join(sections)
        )
    return output, manifest["legacy"]


def publish(directory, pages, legacy):
    """Preflight every collision before writing. Never remove unmanaged files."""
    changes = {}
    directory.mkdir(parents=True, exist_ok=True)
    for name, body in pages.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError(f"Invalid page name: {name}")
        path = directory / (name + ".md")
        if path.is_symlink():
            raise ValueError(f"Refusing symlink: {path}")
        data = body.encode()
        new = f"{MARK}{digest(data)} -->\n".encode() + data
        if path.exists():
            old = path.read_bytes()
            if old == new:
                continue
            header, _, content = old.partition(b"\n")
            if (
                digest(old) != legacy.get(name)
                and header != f"{MARK}{digest(content)} -->".encode()
            ):
                raise ValueError(
                    f"Manual edit or unmanaged page: {path}. Reconcile before publishing."
                )
        changes[path] = new
    for path, data in changes.items():
        path.write_bytes(data)
    return len(changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--repository", default=DEFAULT_REPO)
    args = parser.parse_args()
    pages, legacy = render(args.repository)
    count = publish(args.directory, pages, legacy)
    print(f"{len(pages) - 2} pages plus sidebar and footer, {count} files changed")
