import json
import customtkinter as ctk
from typing import List, Dict, Any, Callable, Optional

from config import THEME
from engine import GENRE_LIST


class ExploreFilterBar:
    def __init__(self, parent: ctk.CTkFrame, on_apply: Callable[[List[Dict[str, Any]], int], None], get_tracks_fn: Callable[[], List[Dict[str, Any]]]):#configurare bara de filtre pt pagina exploreaza
        self.parent, self.on_apply, self.get_tracks_fn = parent, on_apply, get_tracks_fn
        self.is_open, self.panel_frame, self.toggle_btn = False, None, None

        #variabile pt campurile de filtrare
        self.genre_var = ctk.StringVar(value="Toate genurile")
        self.artist_var = ctk.StringVar(value="")
        self.year_min_var = ctk.StringVar(value="")
        self.year_max_var = ctk.StringVar(value="")
        self.bpm_min_var = ctk.StringVar(value="")
        self.bpm_max_var = ctk.StringVar(value="")

    def build_toggle_button(self, header_container: ctk.CTkFrame) -> ctk.CTkButton:#creare buton filtre in antetul paginii exploreaza
        if self.toggle_btn and self.toggle_btn.winfo_exists():
            self.toggle_btn.destroy()

        count = self.active_filter_count()
        active = self.is_open or count > 0
        self.toggle_btn = ctk.CTkButton(header_container, text=f"Filtre ({count})" if count > 0 else "Filtre", width=105, height=30,
                                        corner_radius=8, fg_color=THEME["accent"] if active else THEME["bg_card"],
                                        hover_color=THEME["accent_hover"] if active else THEME["bg_card_hover"],
                                        text_color="#000000" if active else THEME["text_main"],
                                        font=(THEME["font"], 12, "bold"), command=self.toggle_panel)
        self.toggle_btn.pack(side="right", padx=(0, 12))
        return self.toggle_btn

    def toggle_panel(self):#deschidere sau inchidere panou filtre
        self.is_open = not self.is_open
        self.show_panel() if self.is_open else self.hide_panel()
        self._update_toggle_appearance()

    def show_panel(self):#construire si afisare controale de filtrare
        for w in self.parent.winfo_children():
            w.destroy()

        self.parent.pack(fill="x", pady=(0, 10))
        self.panel_frame = ctk.CTkFrame(self.parent, fg_color=THEME["bg_header"], corner_radius=12, border_width=1, border_color=THEME["border"])
        self.panel_frame.pack(fill="x", padx=2, pady=2)

        grid = ctk.CTkFrame(self.panel_frame, fg_color="transparent")
        grid.pack(fill="x", padx=14, pady=12)
        grid.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="flt")

        #coloana gen muzical
        col_genre = ctk.CTkFrame(grid, fg_color="transparent")
        col_genre.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ctk.CTkLabel(col_genre, text="GEN MUZICAL", text_color=THEME["text_sub"], font=(THEME["font"], 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.genre_menu = ctk.CTkOptionMenu(col_genre, values=["Toate genurile"] + list(GENRE_LIST), variable=self.genre_var, height=32, corner_radius=8,
                                            fg_color=THEME["bg_input"], button_color=THEME["bg_card"], button_hover_color=THEME["bg_card_hover"],
                                            text_color=THEME["text_main"], dropdown_fg_color=THEME["bg_header"], dropdown_text_color=THEME["text_main"],
                                            dropdown_hover_color=THEME["bg_card_hover"], font=(THEME["font"], 12), command=lambda _: self.apply_filters())
        self.genre_menu.pack(fill="x")

        #coloana cautare artist
        col_artist = ctk.CTkFrame(grid, fg_color="transparent")
        col_artist.grid(row=0, column=1, padx=8, sticky="ew")
        ctk.CTkLabel(col_artist, text="ARTIST", text_color=THEME["text_sub"], font=(THEME["font"], 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.artist_entry = ctk.CTkEntry(col_artist, textvariable=self.artist_var, height=32, corner_radius=8, fg_color=THEME["bg_input"],
                                         border_color=THEME["border"], text_color=THEME["text_main"], placeholder_text="Ex: Daft Punk, Adele...", font=(THEME["font"], 12))
        self.artist_entry.pack(fill="x")
        self.artist_entry.bind("<Return>", lambda _: self.apply_filters())
        self._style_focus(self.artist_entry)

        #coloana interval an lansare
        col_year = ctk.CTkFrame(grid, fg_color="transparent")
        col_year.grid(row=0, column=2, padx=8, sticky="ew")
        ctk.CTkLabel(col_year, text="INTERVAL AN", text_color=THEME["text_sub"], font=(THEME["font"], 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        year_row = ctk.CTkFrame(col_year, fg_color="transparent")
        year_row.pack(fill="x")
        year_row.grid_columnconfigure((0, 2), weight=1)

        self.year_min_entry = ctk.CTkEntry(year_row, textvariable=self.year_min_var, width=65, height=32, corner_radius=8, fg_color=THEME["bg_input"],
                                           border_color=THEME["border"], text_color=THEME["text_main"], placeholder_text="Min (ex: 2000)", font=(THEME["font"], 11))
        self.year_min_entry.grid(row=0, column=0, sticky="ew")
        self.year_min_entry.bind("<Return>", lambda _: self.apply_filters())
        self._style_focus(self.year_min_entry)

        ctk.CTkLabel(year_row, text="-", text_color=THEME["text_muted"], width=16).grid(row=0, column=1)

        self.year_max_entry = ctk.CTkEntry(year_row, textvariable=self.year_max_var, width=65, height=32, corner_radius=8, fg_color=THEME["bg_input"],
                                           border_color=THEME["border"], text_color=THEME["text_main"], placeholder_text="Max (ex: 2024)", font=(THEME["font"], 11))
        self.year_max_entry.grid(row=0, column=2, sticky="ew")
        self.year_max_entry.bind("<Return>", lambda _: self.apply_filters())
        self._style_focus(self.year_max_entry)

        #coloana interval bpm
        col_bpm = ctk.CTkFrame(grid, fg_color="transparent")
        col_bpm.grid(row=0, column=3, padx=(8, 0), sticky="ew")
        ctk.CTkLabel(col_bpm, text="INTERVAL BPM", text_color=THEME["text_sub"], font=(THEME["font"], 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        bpm_row = ctk.CTkFrame(col_bpm, fg_color="transparent")
        bpm_row.pack(fill="x")
        bpm_row.grid_columnconfigure((0, 2), weight=1)

        self.bpm_min_entry = ctk.CTkEntry(bpm_row, textvariable=self.bpm_min_var, width=65, height=32, corner_radius=8, fg_color=THEME["bg_input"],
                                          border_color=THEME["border"], text_color=THEME["text_main"], placeholder_text="Min (ex: 90)", font=(THEME["font"], 11))
        self.bpm_min_entry.grid(row=0, column=0, sticky="ew")
        self.bpm_min_entry.bind("<Return>", lambda _: self.apply_filters())
        self._style_focus(self.bpm_min_entry)

        ctk.CTkLabel(bpm_row, text="-", text_color=THEME["text_muted"], width=16).grid(row=0, column=1)

        self.bpm_max_entry = ctk.CTkEntry(bpm_row, textvariable=self.bpm_max_var, width=65, height=32, corner_radius=8, fg_color=THEME["bg_input"],
                                          border_color=THEME["border"], text_color=THEME["text_main"], placeholder_text="Max (ex: 140)", font=(THEME["font"], 11))
        self.bpm_max_entry.grid(row=0, column=2, sticky="ew")
        self.bpm_max_entry.bind("<Return>", lambda _: self.apply_filters())
        self._style_focus(self.bpm_max_entry)

        #butoane aplicare si resetare filtre
        actions = ctk.CTkFrame(self.panel_frame, fg_color="transparent")
        actions.pack(fill="x", padx=14, pady=(0, 12))

        ctk.CTkButton(actions, text="Aplica filtrele", width=130, height=32, corner_radius=8, fg_color=THEME["accent"],
                      hover_color=THEME["accent_hover"], text_color="#000000", font=(THEME["font"], 12, "bold"),
                      command=self.apply_filters).pack(side="right", padx=(8, 0))

        ctk.CTkButton(actions, text="Reseteaza", width=100, height=32, corner_radius=8, fg_color=THEME["bg_card"],
                      hover_color=THEME["danger_hover"], text_color=THEME["text_main"], font=(THEME["font"], 12, "bold"),
                      command=self.reset_filters).pack(side="right")

    def _style_focus(self, entry: ctk.CTkEntry):#schimbare culoare contur cand dai click pe input
        entry.bind("<FocusIn>", lambda _: entry.configure(border_color=THEME["accent"]))
        entry.bind("<FocusOut>", lambda _: entry.configure(border_color=THEME["border"]))

    def hide_panel(self):#ascundere panou filtre
        self.is_open = False
        for w in self.parent.winfo_children():
            w.destroy()
        self.parent.pack_forget()
        self.panel_frame = None

    def active_filter_count(self) -> int:#calculare numar filtre active
        cnt = 0
        if self.genre_var.get() and self.genre_var.get() != "Toate genurile":
            cnt += 1
        if self.artist_var.get().strip():
            cnt += 1
        if self.year_min_var.get().strip() or self.year_max_var.get().strip():
            cnt += 1
        if self.bpm_min_var.get().strip() or self.bpm_max_var.get().strip():
            cnt += 1
        return cnt

    def _update_toggle_appearance(self):#actualizare text si culoare buton filtre
        if not self.toggle_btn or not self.toggle_btn.winfo_exists():
            return
        count = self.active_filter_count()
        active = self.is_open or count > 0
        self.toggle_btn.configure(text=f"Filtre ({count})" if count > 0 else "Filtre",
                                  fg_color=THEME["accent"] if active else THEME["bg_card"],
                                  hover_color=THEME["accent_hover"] if active else THEME["bg_card_hover"],
                                  text_color="#000000" if active else THEME["text_main"])

    @staticmethod
    def _parse_number(raw: str, cast_fn=int):#conversie text in numar intreg sau zecimal
        if not (txt := raw.strip().replace(",", ".")):
            return None
        try:
            return cast_fn(float(txt)) if cast_fn is int else cast_fn(txt)
        except ValueError:
            return None

    def filter_tracks(self, tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:#filtrare piese dupa gen, artist, an si bpm
        sel_genre = self.genre_var.get().strip()
        artist_q = self.artist_var.get().strip().lower()
        y_min, y_max = self._parse_number(self.year_min_var.get(), int), self._parse_number(self.year_max_var.get(), int)
        b_min, b_max = self._parse_number(self.bpm_min_var.get(), float), self._parse_number(self.bpm_max_var.get(), float)

        results: List[Dict[str, Any]] = []
        for tr in tracks:
            #verificare gen muzical si taguri
            if sel_genre and sel_genre != "Toate genurile":
                tr_genre = (tr.get("genre") or "").strip().lower()
                raw_tags = tr.get("tags") or []
                if isinstance(raw_tags, str):
                    try:
                        raw_tags = json.loads(raw_tags)
                    except json.JSONDecodeError:
                        raw_tags = [raw_tags]
                tags_lower = [str(t).strip().lower() for t in raw_tags]
                if sel_genre.lower() != tr_genre and sel_genre.lower() not in tags_lower:
                    continue

            #verificare nume artist
            if artist_q and artist_q not in (tr.get("artist") or "").lower():
                continue

            #verificare interval an lansare
            tr_year = tr.get("release_year")
            if y_min is not None and (tr_year is None or int(tr_year) < y_min):
                continue
            if y_max is not None and (tr_year is None or int(tr_year) > y_max):
                continue

            #verificare interval bpm
            tr_bpm = tr.get("bpm")
            if b_min is not None and (tr_bpm is None or float(tr_bpm) < b_min):
                continue
            if b_max is not None and (tr_bpm is None or float(tr_bpm) > b_max):
                continue

            results.append(tr)
        return results

    def apply_filters(self):#aplicare filtre si actualizare grila din dashboard
        filtered = self.filter_tracks(self.get_tracks_fn())
        self._update_toggle_appearance()
        self.on_apply(filtered, self.active_filter_count())

    def reset_filters(self):#golire toate filtrele si reafisare catalog complet
        self.genre_var.set("Toate genurile")
        self.artist_var.set("")
        self.year_min_var.set("")
        self.year_max_var.set("")
        self.bpm_min_var.set("")
        self.bpm_max_var.set("")
        self.apply_filters()


def attach_explore_filters(dashboard_ui) -> ExploreFilterBar:#legare buton si panou filtre pe pagina exploreaza
    from database import get_all_tracks

    filter_bar = ExploreFilterBar(
        parent=dashboard_ui.sub_filter_bar,
        get_tracks_fn=get_all_tracks,
        on_apply=lambda tracks, count: _render_filtered_explore(dashboard_ui, tracks, count),
    )
    dashboard_ui.explore_filter_bar = filter_bar

    orig_show_explore = dashboard_ui.show_explore_view
    orig_switch_tab = dashboard_ui.switch_tab

    def wrapped_show_explore():#afisare pagina exploreaza impreuna cu butonul de filtre
        orig_show_explore()
        filter_bar.build_toggle_button(dashboard_ui.header_bar)
        if filter_bar.is_open:
            filter_bar.show_panel()
            dashboard_ui.sub_filter_bar.pack(fill="x", pady=(0, 10), before=dashboard_ui.divider_line)
        if filter_bar.active_filter_count() > 0:
            filter_bar.apply_filters()

    def wrapped_switch_tab(tab_key: str):#ascundere buton filtre cand schimbi tab-ul
        if tab_key != "explore" and filter_bar.toggle_btn and filter_bar.toggle_btn.winfo_exists():
            filter_bar.toggle_btn.destroy()
            filter_bar.toggle_btn = None
        orig_switch_tab(tab_key)

    dashboard_ui.show_explore_view = wrapped_show_explore
    dashboard_ui.switch_tab = wrapped_switch_tab

    if dashboard_ui.current_view == "explore":
        filter_bar.build_toggle_button(dashboard_ui.header_bar)

    return filter_bar


def _render_filtered_explore(dashboard_ui, tracks: List[Dict[str, Any]], active_count: int):#reafisare piese filtrate in grila
    dashboard_ui.current_tracks = tracks
    if active_count > 0:
        dashboard_ui.section_title.configure(text="EXPLOREAZA CATALOGUL (FILTRAT)")
        dashboard_ui.section_subtitle.configure(text=f"{len(tracks)} piese gasite ({active_count} filtre)")
    else:
        dashboard_ui.section_title.configure(text="EXPLOREAZA CATALOGUL")
        dashboard_ui.section_subtitle.configure(text=f"{len(tracks)} piese")

    dashboard_ui.render_poster_grid(
        tracks,
        "Nicio piesa nu corespunde filtrelor",
        "Modifica intervalul de ani, BPM-ul, genul sau apasa Reseteaza.",
        "Reseteaza filtrele",
        dashboard_ui.explore_filter_bar.reset_filters,
    )
