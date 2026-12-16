"""Shared visual building blocks for the Tkinter interface."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable

# Colour palette ---------------------------------------------------------
NAVY = "#102A43"
NAVY_LIGHT = "#1D3B57"
AMBER = "#F2B134"
AMBER_DARK = "#D99A1F"
BACKGROUND = "#F4F6F8"
SURFACE = "#FFFFFF"
BORDER = "#DDE4EB"
TEXT = "#102A43"
MUTED = "#627D98"
SUBTLE = "#829AB1"
DANGER = "#B42318"
SUCCESS = "#067647"
INFO = "#175CD3"


def detect_font(root: tk.Misc) -> str:
    """Choose a clean font that is likely to be installed."""

    available = {
        family.casefold(): family for family in tkfont.families(root)
    }
    for candidate in (
        "Inter",
        "Segoe UI",
        "Helvetica Neue",
        "DejaVu Sans",
        "Liberation Sans",
        "Arial",
        "Nimbus Sans L",
        "TeX Gyre Heros",
        "Latin Modern Sans",
    ):
        match = available.get(candidate.casefold())
        if match:
            return match
    return tkfont.nametofont("TkDefaultFont").actual("family")


def configure_styles(root: tk.Misc, font_family: str) -> ttk.Style:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=(font_family, 10), background=BACKGROUND, foreground=TEXT)
    style.configure("TFrame", background=BACKGROUND)
    style.configure("Surface.TFrame", background=SURFACE)
    style.configure("TLabel", background=BACKGROUND, foreground=TEXT)
    style.configure("Surface.TLabel", background=SURFACE, foreground=TEXT)
    style.configure("Muted.TLabel", background=BACKGROUND, foreground=MUTED)
    style.configure("SurfaceMuted.TLabel", background=SURFACE, foreground=MUTED)
    style.configure(
        "PageTitle.TLabel",
        background=BACKGROUND,
        foreground=TEXT,
        font=(font_family, 24, "bold"),
    )
    style.configure(
        "PageSubtitle.TLabel",
        background=BACKGROUND,
        foreground=MUTED,
        font=(font_family, 10),
    )
    style.configure(
        "CardTitle.TLabel",
        background=SURFACE,
        foreground=TEXT,
        font=(font_family, 12, "bold"),
    )
    style.configure(
        "CardValue.TLabel",
        background=SURFACE,
        foreground=TEXT,
        font=(font_family, 24, "bold"),
    )

    style.configure(
        "TEntry",
        padding=7,
        fieldbackground=SURFACE,
        foreground=TEXT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", AMBER)],
        lightcolor=[("focus", AMBER)],
        darkcolor=[("focus", AMBER)],
    )
    style.configure(
        "TCombobox",
        padding=5,
        fieldbackground=SURFACE,
        background=SURFACE,
        foreground=TEXT,
        arrowcolor=NAVY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", SURFACE)],
        foreground=[("readonly", TEXT)],
        bordercolor=[("focus", AMBER)],
    )

    style.configure(
        "Accent.TButton",
        background=AMBER,
        foreground=NAVY,
        borderwidth=0,
        focusthickness=0,
        padding=(16, 9),
        font=(font_family, 10, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[
            ("active", AMBER_DARK),
            ("pressed", AMBER_DARK),
            ("disabled", "#EAD9B3"),
        ],
        foreground=[("disabled", "#8A7A55")],
    )
    style.configure(
        "Secondary.TButton",
        background="#E8EEF3",
        foreground=NAVY,
        borderwidth=0,
        focusthickness=0,
        padding=(14, 8),
        font=(font_family, 9, "bold"),
    )
    style.map(
        "Secondary.TButton",
        background=[("active", "#D7E1EA"), ("pressed", "#D7E1EA")],
    )
    style.configure(
        "Danger.TButton",
        background="#FEE4E2",
        foreground=DANGER,
        borderwidth=0,
        focusthickness=0,
        padding=(14, 8),
        font=(font_family, 9, "bold"),
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#FDD5D2"), ("pressed", "#FDD5D2")],
    )
    style.configure(
        "Ghost.TButton",
        background=NAVY_LIGHT,
        foreground="#FFFFFF",
        borderwidth=0,
        focusthickness=0,
        padding=(12, 7),
        font=(font_family, 9, "bold"),
    )
    style.map(
        "Ghost.TButton",
        background=[("active", "#294A69"), ("pressed", "#294A69")],
        foreground=[("active", "#FFFFFF")],
    )

    style.configure(
        "Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=TEXT,
        rowheight=31,
        font=(font_family, 10),
        borderwidth=0,
        relief="flat",
    )
    style.configure(
        "Treeview.Heading",
        background="#E8EEF3",
        foreground=MUTED,
        font=(font_family, 9, "bold"),
        padding=(6, 7),
        borderwidth=0,
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", "#FDF0CE")],
        foreground=[("selected", NAVY)],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", "#DCE6EF")],
    )

    style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background="#E8EEF3",
        foreground=MUTED,
        padding=(18, 9),
        font=(font_family, 9, "bold"),
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", SURFACE)],
        foreground=[("selected", NAVY)],
    )

    style.configure(
        "Vertical.TScrollbar",
        background="#D9E2EC",
        troughcolor=SURFACE,
        arrowcolor=MUTED,
        bordercolor=SURFACE,
        borderwidth=0,
    )
    return style


class DataTable(tk.Frame):
    """A reusable Treeview with a scrollbar and an empty-state row."""

    def __init__(
        self,
        parent: tk.Misc,
        columns: list[tuple[str, str, int, str]],
        *,
        height: int = 10,
    ) -> None:
        super().__init__(parent, bg=SURFACE)
        self.columns = columns
        self._placeholder_id = "__placeholder__"

        self.tree = ttk.Treeview(
            self,
            columns=[column[0] for column in columns],
            show="headings",
            selectmode="browse",
            height=height,
        )
        for key, heading, width, anchor in columns:
            self.tree.heading(key, text=heading, anchor=anchor)
            self.tree.column(
                key,
                width=width,
                minwidth=40,
                anchor=anchor,
                stretch=True,
            )

        scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.tag_configure("placeholder", foreground=SUBTLE)
        for name, colour in {
            "Pending": "#B54708",
            "Assigned": INFO,
            "Completed": SUCCESS,
            "Cancelled": DANGER,
            "Active": SUCCESS,
            "Inactive": SUBTLE,
        }.items():
            self.tree.tag_configure(name, foreground=colour)

    def set_rows(
        self,
        rows: list[tuple[object, ...]],
        *,
        tags: list[str] | None = None,
        placeholder: str = "No records to display",
    ) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)

        if not rows:
            values: list[object] = [placeholder] + [""] * (len(self.columns) - 1)
            self.tree.insert(
                "",
                "end",
                iid=self._placeholder_id,
                values=values,
                tags=("placeholder",),
            )
            return

        for index, row in enumerate(rows):
            iid = str(row[0])
            tag = tags[index] if tags and index < len(tags) else ""
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=tuple(row),
                tags=(tag,) if tag else (),
            )

    def selected_id(self) -> str | None:
        selection = self.tree.selection()
        if not selection:
            return None
        selected = selection[0]
        if selected == self._placeholder_id:
            return None
        return selected

    def select_first(self) -> None:
        children = self.tree.get_children()
        if not children:
            return
        first = children[0]
        if first == self._placeholder_id:
            return
        self.tree.selection_set(first)
        self.tree.focus(first)


def center_window(
    root: tk.Misc, window: tk.Toplevel, width: int, height: int
) -> None:
    window.update_idletasks()
    root_width = root.winfo_width()
    root_height = root.winfo_height()
    if root_width <= 1 or root_height <= 1:
        x = (window.winfo_screenwidth() - width) // 2
        y = (window.winfo_screenheight() - height) // 2
    else:
        x = root.winfo_rootx() + (root_width - width) // 2
        y = root.winfo_rooty() + (root_height - height) // 2
    x = max(0, x)
    y = max(0, y)
    window.geometry(f"{width}x{height}+{x}+{y}")


def make_link(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    *,
    bg: str = SURFACE,
    font: tuple | None = None,
) -> tk.Label:
    label = tk.Label(
        parent,
        text=text,
        bg=bg,
        fg=INFO,
        font=font or ("TkDefaultFont", 10, "underline"),
        cursor="hand2",
    )
    label.bind("<Button-1>", lambda _event: command())
    return label
