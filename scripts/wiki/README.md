# Publishing the Wiki

Edit the source linked below each page on develop. Register new pages in
[pages.json](pages.json). Each numbered architecture section belongs to one
chapter page. Home and navigation templates live in [docs/wiki](../../docs/wiki).

From the repository root, preview in an empty directory with Python 3.11 or later.

```sh
python3 -m unittest discover -s scripts/wiki
python3 scripts/wiki/sync.py "$(mktemp -d)"
```

Markdown, publisher and workflow changes on develop trigger Publish Wiki.
Re-running a job checks out the latest develop. Manual dispatch becomes
available when the workflow is present on the default branch. The Wiki must
already have an initial commit and allow the workflow token to write.

The publisher recognizes the three original pages by their exact legacy hashes.
It checks generated pages against their embedded checksums before writing.
If a manual edit blocks publication, merge it into the source and restore the
last generated version in Wiki history before retrying. Unlisted pages remain
untouched. Review retired pages manually when renaming or removing sources.
