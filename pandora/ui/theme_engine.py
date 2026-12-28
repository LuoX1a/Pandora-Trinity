"""Semantic solid-color themes for Pandora's illustrated UI.

1.0.26m treats each theme as a complete palette. There is no independent
light/dark switch: Pandora, Obsidian, Nightshade and Defeated are dark themes;
Sakura and Arctic are the intentionally light alternatives.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class ThemeSpec:
    name: str
    slug: str
    background: str
    panel: str
    panel_alt: str
    text: str
    muted: str
    border: str
    ink: str
    accent: str
    accent_hover: str
    accent_secondary: str
    accent_text: str
    success: str
    warning: str
    danger: str
    waiting: str
    glow: str
    fox_asset: str
    iris: str
    lid: str
    dark_title_bar: bool = True

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


THEMES: dict[str, ThemeSpec] = {
    # Main reference palette: deep aubergine + warm paper-pink cards + hot pink
    # accent. It intentionally matches the new illustrated dashboard direction.
    "Pandora": ThemeSpec(
        name="Pandora", slug="pandora",
        background="#171128", panel="#241A3B", panel_alt="#3A2857",
        text="#FFF5FB", muted="#C8B9D7", border="#0B0711", ink="#0B0711",
        accent="#FF5AA8", accent_hover="#FF78B8", accent_secondary="#FFD36A", accent_text="#241129",
        success="#66D89C", warning="#FFD05D", danger="#FF6680",
        waiting="#C06AF3", glow="#713C8C", fox_asset="Pandora",
        iris="#FF67B0", lid="#7251C9", dark_title_bar=True,
    ),
    "Obsidian": ThemeSpec(
        name="Obsidian", slug="obsidian",
        background="#111014", panel="#1D1A23", panel_alt="#292431",
        text="#FFF9F0", muted="#C5BBC7", border="#050406", ink="#050406",
        accent="#8F79FF", accent_hover="#A593FF", accent_secondary="#5ED1C8", accent_text="#111014",
        success="#70D5A6", warning="#E7C56B", danger="#FF7084",
        waiting="#7D9ED6", glow="#4A4168", fox_asset="Obsidian",
        iris="#AA99FF", lid="#342A42", dark_title_bar=True,
    ),
    "Sakura": ThemeSpec(
        name="Sakura", slug="sakura",
        # Petal-pastel surfaces: intentionally avoids near-white full-screen
        # areas so the light theme stays comfortable beside a VR headset.
        background="#F2CAD9", panel="#F7DCE6", panel_alt="#EABFD0",
        text="#3B2930", muted="#856D77", border="#35262C", ink="#35262C",
        accent="#F28EAE", accent_hover="#F6A8C0", accent_secondary="#F1C75B", accent_text="#3B2930",
        success="#70B88E", warning="#DDAF45", danger="#E45F7D",
        waiting="#D98BA8", glow="#F0BFD0", fox_asset="Sakura",
        iris="#D96592", lid="#F7C6D6", dark_title_bar=False,
    ),
    "Arctic": ThemeSpec(
        name="Arctic", slug="arctic",
        # Ice-blue pastel surfaces instead of near-white backgrounds.
        background="#C9E7F1", panel="#D9EEF5", panel_alt="#BBDDE9",
        text="#183541", muted="#607D89", border="#17333E", ink="#17333E",
        accent="#68C6E5", accent_hover="#83D3EC", accent_secondary="#91A7F5", accent_text="#17333E",
        success="#55B894", warning="#E1B44B", danger="#DF6272",
        waiting="#5DA6C2", glow="#ADDAE8", fox_asset="Arctic",
        iris="#419FC8", lid="#B9DDE8", dark_title_bar=False,
    ),
    "Nightshade": ThemeSpec(
        name="Nightshade", slug="nightshade",
        background="#120E18", panel="#20172B", panel_alt="#34213F",
        text="#FFF5E7", muted="#D2C1D0", border="#070409", ink="#070409",
        accent="#C06AF3", accent_hover="#D486FA", accent_secondary="#F0BE56", accent_text="#1C1420",
        success="#74D3A9", warning="#E8B64E", danger="#FF7490",
        waiting="#A77AD0", glow="#5E376D", fox_asset="Nightshade",
        iris="#DAB4FA", lid="#3B2445", dark_title_bar=True,
    ),
    "Defeated": ThemeSpec(
        name="Defeated", slug="defeated",
        background="#121315", panel="#1E2024", panel_alt="#2B2E34",
        text="#F3F1EE", muted="#A9A9AD", border="#070708", ink="#070708",
        accent="#C45E71", accent_hover="#D97789", accent_secondary="#7B86B9", accent_text="#150E10",
        success="#75B28D", warning="#C5A55D", danger="#DD6372",
        waiting="#8991A3", glow="#4A3A40", fox_asset="Defeated",
        iris="#8F99D5", lid="#44464C", dark_title_bar=True,
    ),
}

THEME_ALIASES = {
    "Pandora Dark": "Pandora",
    "Pandora Light": "Arctic",
    "Astralis": "Pandora",
}


def normalize_theme_name(name: str | None) -> str:
    candidate = str(name or "Pandora").strip()
    candidate = THEME_ALIASES.get(candidate, candidate)
    return candidate if candidate in THEMES else "Pandora"


def get_theme(name: str | None) -> ThemeSpec:
    return THEMES[normalize_theme_name(name)]


def theme_names() -> list[str]:
    return list(THEMES.keys())
