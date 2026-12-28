"""Illustrated/cartoon visual language for Pandora's Wave.

This module contains only presentation rules. Tracking, OSC, calibration and
hardware behavior intentionally remain outside this layer so the whole look can
be reskinned from the semantic theme tokens in :mod:`theme_engine`.
"""
from __future__ import annotations


def build_cartoon_qss(spec, check_url: str) -> str:
    """Return Pandora's global illustrated QSS for *spec*.

    The style deliberately uses solid fills and a single dark ``ink`` outline.
    Themes therefore only need to change semantic colors; geometry and widget
    language remain identical across Pandora, Sakura, Arctic, etc.
    """
    background = spec.background
    panel = spec.panel
    panel_alt = spec.panel_alt
    text = spec.text
    muted = spec.muted
    ink = getattr(spec, "ink", spec.border)
    accent = spec.accent
    accent_hover = spec.accent_hover
    accent_secondary = spec.accent_secondary
    accent_text = getattr(spec, "accent_text", "#ffffff")
    success = spec.success
    warning = spec.warning
    danger = spec.danger
    waiting = spec.waiting
    glow = spec.glow

    return f"""
    QWidget {{
        background-color: {background};
        color: {text};
        font-family: "Trebuchet MS", "Segoe UI Variable", "Segoe UI", "Yu Gothic UI", "Meiryo";
        font-size: 13px;
        font-weight: 600;
    }}
    QLabel {{ background: transparent; border: none; }}

    QToolTip {{
        background-color: {panel}; color: {text};
        border: 2px solid {ink}; border-radius: 9px; padding: 7px 9px;
        font-weight: 700;
    }}

    QTabWidget::pane {{ border: 0px; background: transparent; top: 2px; }}
    QTabBar {{ background: transparent; qproperty-drawBase: 0; }}
    QTabBar::tab {{
        background: {panel}; color: {text};
        border: 3px solid {ink}; border-radius: 15px;
        min-width: 104px; padding: 11px 19px; margin: 3px 3px 5px 0px;
        font-weight: 700;
    }}
    QTabBar::tab:hover {{ background: {panel_alt}; color: {text}; }}
    QTabBar::tab:selected {{
        background: {accent}; color: {accent_text};
        border: 3px solid {ink}; font-weight: 900;
    }}

    QFrame#panel {{
        background-color: {panel}; border: 3px solid {ink}; border-radius: 20px;
    }}
    QFrame#avatarSummaryCard {{
        background-color: {panel_alt}; border: 3px solid {ink}; border-radius: 17px;
    }}
    QFrame#ivyRestCard {{
        background-color: {panel_alt}; border: 2px solid {ink}; border-radius: 22px;
    }}

    QLabel#pageTitle {{
        font-size: 28px; font-weight: 900; color: {text}; letter-spacing: -0.3px;
    }}
    QLabel#pageSubtitle {{
        font-size: 13px; font-weight: 500; color: {muted}; padding-bottom: 7px;
    }}
    QLabel#sectionTitle {{
        font-size: 14px; font-weight: 900; color: {accent_secondary};
        letter-spacing: 0.3px; padding: 1px 0px 3px 0px;
    }}
    QLabel#heroStatus {{
        font-size: 17px; font-weight: 900; padding: 9px 12px;
        background: {panel_alt}; border: 2px solid {ink}; border-radius: 13px;
    }}
    QLabel#moduleStatus, QLabel#metricLabel, QLabel#statusBar {{
        background-color: {panel_alt}; border: 2px solid {ink};
        border-radius: 12px; padding: 9px 11px;
    }}
    QLabel#eyeBadge {{
        background-color: {panel_alt}; border: 2px solid {ink}; border-radius: 12px;
        padding: 7px 12px; font-size: 12px; font-weight: 900;
    }}
    QLabel#avatarSummaryName {{
        background: transparent; border: none; font-size: 15px; font-weight: 900;
    }}
    QLabel#avatarSummaryDetails {{
        background: transparent; border: none; color: {muted};
    }}
    QLabel#ivyRestBadge {{
        color: {accent_text}; font-size: 11px; font-weight: 900; letter-spacing: 0.6px;
        padding: 5px 10px; background: {accent}; border: 2px solid {ink}; border-radius: 10px;
    }}
    QLabel#ivyRestTitle {{
        color: {text}; font-size: 22px; font-weight: 900; background: transparent; border: none;
    }}
    QLabel#ivyRestMessage {{
        color: {muted}; font-size: 13px; background: transparent; border: none;
    }}
    QLabel#ivyRestIcon {{
        background: transparent; border: none; padding: 0px; margin: 0px;
    }}

    QFrame#homeHero {{
        background: transparent; border: none;
    }}
    QLabel#homeHeroTitle {{
        color: {text}; font-size: 28px; font-weight: 900; letter-spacing: 0.6px;
        background: transparent; border: none;
    }}
    QLabel#homeHeroSubtitle {{
        color: {accent}; font-size: 15px; font-weight: 900;
        background: transparent; border: none;
    }}
    QLabel#homeHeroMessage {{
        color: {muted}; font-size: 13px; font-weight: 600;
        padding: 12px 18px; background: {panel_alt}; border: 2px solid {accent}; border-radius: 14px;
    }}
    QFrame#homeMiniCard {{
        background: {panel}; border: 3px solid {ink}; border-radius: 16px;
    }}
    QLabel#homeMiniTitle {{
        color: {muted}; font-size: 10px; font-weight: 900; letter-spacing: 0.5px;
    }}
    QLabel#homeMiniValue {{
        color: {text}; font-size: 13px; font-weight: 900;
    }}
    QFrame#vrchatPanel {{
        background: {panel}; border: 3px solid {ink}; border-radius: 20px;
    }}

    QPushButton {{
        background-color: {panel_alt}; color: {text};
        border: 2px solid {ink}; border-radius: 12px;
        padding: 9px 14px; min-height: 20px; font-weight: 700;
    }}
    QPushButton:hover {{ background-color: {panel}; border-color: {ink}; }}
    QPushButton:pressed {{
        background-color: {accent_secondary}; padding-top: 11px; padding-bottom: 7px;
    }}
    QPushButton:disabled {{
        color: {muted}; background-color: {background}; border-color: {muted};
    }}
    QPushButton#primaryButton {{
        background-color: {accent}; color: {accent_text}; border: 2px solid {ink}; font-weight: 900;
    }}
    QPushButton#primaryButton:hover {{ background-color: {accent_hover}; }}
    QPushButton#primaryButton[pulse="true"] {{ border: 3px solid {ink}; padding: 8px 13px; }}
    QPushButton#secondaryButton {{
        background-color: {panel}; color: {text}; border: 2px solid {ink}; font-weight: 800;
    }}

    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
        background-color: {panel_alt}; color: {text};
        border: 2px solid {ink}; border-radius: 11px;
        padding: 8px 10px; selection-background-color: {accent}; selection-color: {accent_text};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
    QTextEdit:focus, QPlainTextEdit:focus {{ border: 3px solid {accent}; }}
    QComboBox::drop-down {{
        width: 28px; border: none; border-left: 2px solid {ink};
        background: {panel}; border-top-right-radius: 9px; border-bottom-right-radius: 9px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {panel}; color: {text}; selection-background-color: {accent};
        selection-color: {accent_text}; border: 2px solid {ink}; border-radius: 10px; padding: 4px;
    }}

    QGroupBox {{
        background: {panel}; border: 2px solid {ink}; border-radius: 16px;
        margin-top: 13px; padding: 15px 11px 11px 11px; font-weight: 900;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin; subcontrol-position: top left;
        left: 14px; padding: 2px 8px; color: {text}; background: {panel};
    }}
    QGroupBox#eyePanelGroup {{
        margin-top: 18px; padding-top: 16px;
    }}
    QGroupBox#eyePanelGroup::title {{
        subcontrol-origin: margin; subcontrol-position: top left;
        left: 14px; top: 2px; padding: 2px 9px; color: {text}; background: {panel};
        border: 2px solid {ink}; border-radius: 8px;
    }}

    /* Checkbox rows used to inherit QWidget's solid page background, which
       produced long black bars in Nightshade. Keep the row itself transparent
       and let the illustrated switch carry the state. */
    QCheckBox, QRadioButton {{
        spacing: 10px; min-height: 28px; font-weight: 700;
        background: transparent; border: none; padding: 2px 0px;
    }}
    QCheckBox::indicator {{
        width: 40px; height: 22px; border: 2px solid {ink};
        border-radius: 12px; background-color: {panel_alt};
    }}
    QCheckBox::indicator:hover {{ background-color: {glow}; }}
    QCheckBox::indicator:checked {{
        background-color: {accent}; border-color: {ink}; image: url("{check_url}");
    }}
    QCheckBox::indicator:disabled {{ background-color: {background}; border-color: {muted}; }}
    QRadioButton::indicator {{
        width: 20px; height: 20px; border: 2px solid {ink}; border-radius: 11px; background: {panel};
    }}
    QRadioButton::indicator:checked {{ background: {accent}; border: 5px solid {ink}; }}

    /* Cartoon sliders: the completed portion is a real solid color instead of
       one monochrome rail. Dynamic `tone` properties keep this theme-driven. */
    QSlider::groove:horizontal {{
        height: 10px; background: {panel_alt}; border: 2px solid {ink}; border-radius: 7px;
    }}
    QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 5px; }}
    QSlider::add-page:horizontal {{ background: {panel_alt}; border-radius: 5px; }}
    QSlider::handle:horizontal {{
        background: {accent}; border: 2px solid {ink}; width: 20px; height: 20px;
        margin: -7px 0px; border-radius: 12px;
    }}
    QSlider::handle:horizontal:hover {{ background: {accent_hover}; }}

    QSlider[tone="secondary"]::sub-page:horizontal {{ background: {accent_secondary}; }}
    QSlider[tone="secondary"]::handle:horizontal {{ background: {accent_secondary}; }}
    QSlider[tone="cool"]::sub-page:horizontal {{ background: {waiting}; }}
    QSlider[tone="cool"]::handle:horizontal {{ background: {waiting}; }}
    QSlider[tone="warm"]::sub-page:horizontal {{ background: {warning}; }}
    QSlider[tone="warm"]::handle:horizontal {{ background: {warning}; }}
    QSlider[tone="success"]::sub-page:horizontal {{ background: {success}; }}
    QSlider[tone="success"]::handle:horizontal {{ background: {success}; }}
    QSlider[tone="danger"]::sub-page:horizontal {{ background: {danger}; }}
    QSlider[tone="danger"]::handle:horizontal {{ background: {danger}; }}

    QProgressBar {{
        background-color: {panel_alt}; color: {text}; border: 2px solid {ink};
        border-radius: 9px; text-align: center; min-height: 18px; font-weight: 800;
    }}
    QProgressBar::chunk {{ background-color: {accent}; border-radius: 6px; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 15px; margin: 2px; }}
    QScrollBar::handle:vertical {{
        background: {accent_secondary}; min-height: 34px; border: 2px solid {ink}; border-radius: 7px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {accent}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; background: transparent; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QScrollBar:horizontal {{ background: transparent; height: 15px; margin: 2px; }}
    QScrollBar::handle:horizontal {{
        background: {accent_secondary}; min-width: 34px; border: 2px solid {ink}; border-radius: 7px;
    }}
    QScrollBar::handle:horizontal:hover {{ background: {accent}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; background: transparent; }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

    QListWidget, QListView, QTreeWidget, QTreeView, QTableWidget, QTableView {{
        background: {panel}; color: {text}; border: 2px solid {ink}; border-radius: 12px;
        alternate-background-color: {panel_alt}; selection-background-color: {accent};
        selection-color: {accent_text};
    }}
    QHeaderView::section {{
        background: {panel_alt}; color: {text}; border: 0px; border-right: 2px solid {ink};
        border-bottom: 2px solid {ink}; padding: 7px; font-weight: 900;
    }}
    QMenu {{
        background: {panel}; color: {text}; border: 2px solid {ink}; border-radius: 10px; padding: 5px;
    }}
    QMenu::item {{ padding: 7px 24px 7px 10px; border-radius: 7px; }}
    QMenu::item:selected {{ background: {accent}; color: {accent_text}; }}
    QMenu::separator {{ height: 2px; background: {ink}; margin: 5px 8px; }}

    QSplitter::handle {{ background: {ink}; }}
    """
