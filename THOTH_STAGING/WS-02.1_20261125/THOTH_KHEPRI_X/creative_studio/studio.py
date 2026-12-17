import html
import time
from dataclasses import dataclass

from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, get_connection


@dataclass
class DesignTokens:
    brand_name: str = "T.H.O.T.H. KHEPRI-X"
    bg_color: str = "#0b0f14"
    primary_color: str = "#22d3ee"
    text_color: str = "#e6edf3"
    font_family: str = "ui-monospace, Menlo, monospace"


class CreativeStudio:
    """MODULE 08 / DATA STORE 10: Design System & Safe Artifact Export Engine."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH, tokens: DesignTokens | None = None):
        self.db_path = db_path
        self.tokens = tokens or DesignTokens()
        self._init_tables()

    def _init_tables(self) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS creative_artifacts ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "title TEXT NOT NULL, "
                "fmt TEXT NOT NULL, "
                "content TEXT NOT NULL, "
                "timestamp TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def export_svg_badge(self, title: str, subtitle: str) -> str:
        t = html.escape(title[:80])
        s = html.escape(subtitle[:120])
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="420" height="96" viewBox="0 0 420 96">'
            f'<rect width="420" height="96" rx="10" fill="{self.tokens.bg_color}" stroke="{self.tokens.primary_color}"/>'
            f'<text x="18" y="38" fill="{self.tokens.primary_color}" font-family="{self.tokens.font_family}" font-size="16" font-weight="bold">{t}</text>'
            f'<text x="18" y="66" fill="{self.tokens.text_color}" font-family="{self.tokens.font_family}" font-size="12">{s}</text>'
            f"</svg>"
        )
        self._save_artifact(title, "SVG", svg)
        return svg

    def export_html_report(self, title: str, body_text: str) -> str:
        t = html.escape(title)
        b = html.escape(body_text)
        doc = (
            "<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>{t}</title></head>"
            f"<body style='background:{self.tokens.bg_color};color:{self.tokens.text_color};font-family:{self.tokens.font_family};padding:24px;'>"
            f"<h1 style='color:{self.tokens.primary_color};'>{t}</h1><pre>{b}</pre></body></html>"
        )
        self._save_artifact(title, "HTML", doc)
        return doc

    def _save_artifact(self, title: str, fmt: str, content: str) -> int:
        conn = get_connection(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO creative_artifacts (title, fmt, content, timestamp) VALUES (?, ?, ?, ?)",
                (title, fmt, content, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            art_id = cur.lastrowid
            conn.commit()
            return art_id
        finally:
            conn.close()
