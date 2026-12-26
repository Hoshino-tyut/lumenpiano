"""Bundle the in-app guide player and screenshots into one offline HTML file."""
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GUIDES = ROOT / "web_ui" / "guides"


def build():
    page = (GUIDES / "index.html").read_text(encoding="utf-8")
    data = (GUIDES / "data.js").read_text(encoding="utf-8")
    for shot in sorted(GUIDES.glob("*.jpg")):
        encoded = b64encode(shot.read_bytes()).decode("ascii")
        data = data.replace(f'"{shot.name}"', f'"data:image/jpeg;base64,{encoded}"')
    return page.replace('<script src="data.js"></script>', f"<script>{data}</script>")


if __name__ == "__main__":
    (ROOT / "docs" / "interactive-demo.html").write_text(build(), encoding="utf-8")
