"""Inline css/js/data into a single self-contained HTML file."""
import pathlib
import re

D = pathlib.Path("dashboard")
html = (D / "index.html").read_text()
css = (D / "style.css").read_text()
js = (D / "app.js").read_text()
i18n = (D / "i18n.js").read_text()
data = (D / "atlas_data.js").read_text()

out = html.replace('<link rel="stylesheet" href="style.css">', f"<style>\n{css}\n</style>")
out = out.replace('<script src="atlas_data.js"></script>\n<script src="app.js"></script>\n<script src="i18n.js"></script>',
                  f"<script>\n{data}\n</script>\n<script>\n{js}\n</script>\n<script>\n{i18n}\n</script>")
assert "src=" not in out, "unresolved external reference"
assert 'href="style.css"' not in out
assert "ATLAS_I18N" in out, "i18n not inlined"
(D / "atlas.html").write_text(out)
print(f"dashboard/atlas.html  {len(out)/1e6:.2f} MB self-contained")

# GitHub Pages serves /docs on the main branch; keep one self-contained file there.
docs = pathlib.Path("docs")
docs.mkdir(exist_ok=True)
(docs / "index.html").write_text(out)
print(f"docs/index.html       {len(out)/1e6:.2f} MB (Pages entry point)")
