"""Spanish desktop interface for Pitch Replay's tracking and video workflows."""

from __future__ import annotations

import csv
import json
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from .export import render_video
from .importers import import_open_data
from .renderer import RenderOptions
from .stats import summary
from .synthetic import synthetic_clip
from .tracking import load_clip, save_clip
from .viewer import run_viewer


class PitchReplayApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Pitch Replay | Análisis de fútbol")
        self.root.geometry("800x590")
        self.root.minsize(680, 500)
        self.clip = None
        self.clip_path: Path | None = None
        self.player_identities: dict[str, dict[str, str]] = {}
        self.tactical_annotations: list[dict] = []
        self.video_annotations: dict = {}
        self.movement_sequences: list[dict] = []
        self.video_path: Path | None = None
        self.calibration_path: Path | None = None
        self.events: queue.Queue = queue.Queue()
        self.busy = False

        self._style()
        self._build()
        self.root.after(120, self._drain_events)

    def _style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        style.configure("Sub.TLabel", font=("Segoe UI", 10))
        style.configure("Action.TButton", font=("Segoe UI", 10), padding=(12, 10))
        style.configure("Status.TLabel", font=("Segoe UI", 9))

    def _build(self):
        outer = ttk.Frame(self.root, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="PITCH REPLAY", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Análisis, visualización y preparación de vídeo futbolístico",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(2, 18))

        current = ttk.LabelFrame(outer, text="Partido seleccionado", padding=14)
        current.pack(fill="x", pady=(0, 14))
        self.match_label = ttk.Label(
            current, text="Ningún partido cargado", wraplength=700
        )
        self.match_label.pack(anchor="w")
        self.detail_label = ttk.Label(current, text="Abre un análisis o crea una demo.")
        self.detail_label.pack(anchor="w", pady=(5, 0))

        actions = ttk.LabelFrame(outer, text="Herramientas", padding=12)
        actions.pack(fill="both", expand=True)
        grid = ttk.Frame(actions)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        buttons = [
            ("Crear demostración", self.create_demo),
            ("Abrir análisis", self.open_clip),
            ("Importar datos abiertos", self.import_data),
            ("Calibrar vídeo", self.calibrate_video),
            ("Extraer tracking", self.extract_video),
            ("Reproducir partido", self.play_clip),
            ("Identificar jugadores", self.manage_players),
            ("Plantillas de equipos", self.manage_team_rosters),
            ("Editor táctico", self.open_tactical_editor),
            ("Anotar vídeo original", self.open_video_tactical_editor),
            ("Secuencias de movimiento", self.open_sequence_editor),
            ("Ver estadísticas", self.show_stats),
            ("Exportar vídeo MP4", self.export_video),
        ]
        for index, (label, command) in enumerate(buttons):
            ttk.Button(grid, text=label, command=command, style="Action.TButton").grid(
                row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5
            )

        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(14, 5))
        self.status = ttk.Label(
            outer, text="Listo", style="Status.TLabel", wraplength=730
        )
        self.status.pack(anchor="w")

    def _set_status(self, message: str):
        self.status.configure(text=message)

    def _require_clip(self) -> bool:
        if self.clip is None:
            messagebox.showinfo(
                "Selecciona un partido",
                "Primero crea una demostración, abre un análisis o extrae tracking.",
                parent=self.root,
            )
            return False
        return True

    def _run_background(self, task, success_message: str, on_success=None):
        if self.busy:
            return
        self.busy = True
        self.progress.start(12)
        self._set_status("Procesando…")

        def worker():
            try:
                result = task()
                self.events.put(("success", success_message, result, on_success))
            except Exception as exc:
                self.events.put(("error", str(exc), None, None))

        threading.Thread(target=worker, daemon=True).start()

    def _drain_events(self):
        try:
            while True:
                kind, message, result, callback = self.events.get_nowait()
                self.busy = False
                self.progress.stop()
                self._set_status(message)
                if kind == "error":
                    messagebox.showerror("No se pudo completar", message, parent=self.root)
                elif callback is not None:
                    callback(result)
        except queue.Empty:
            pass
        self.root.after(120, self._drain_events)

    def _update_match(self):
        if self.clip is None:
            return
        meta = self.clip.meta
        self.match_label.configure(text=meta.source)
        self.detail_label.configure(
            text=f"{meta.n_frames} fotogramas · {meta.fps:g} FPS · "
            f"{self.clip.duration:.1f} segundos · "
            f"{meta.home.name} vs {meta.away.name}"
        )

    def create_demo(self):
        folder = filedialog.askdirectory(
            title="Elige dónde guardar la demostración", parent=self.root
        )
        if not folder:
            return
        destination = Path(folder) / "pitch-replay-demo"
        clip = synthetic_clip()

        def completed(_result):
            self.clip = clip
            self.clip_path = destination
            self.video_path = None
            self._load_player_identities()
            self._update_match()

        self._run_background(
            lambda: save_clip(clip, destination),
            f"Demostración creada en {destination}",
            completed,
        )

    def open_clip(self):
        folder = filedialog.askdirectory(
            title="Selecciona la carpeta que contiene match.json", parent=self.root
        )
        if not folder:
            return

        def completed(clip):
            self.clip = clip
            self.clip_path = Path(folder)
            self.video_path = Path(clip.meta.source_video) if clip.meta.source_video else None
            self._load_player_identities()
            self._update_match()

        self._run_background(
            lambda: load_clip(Path(folder)),
            f"Análisis cargado: {folder}",
            completed,
        )

    def import_data(self):
        provider = simpledialog.askstring(
            "Proveedor", "Escribe metrica o skillcorner:", initialvalue="metrica", parent=self.root
        )
        if provider is None:
            return
        provider = provider.strip().lower()
        if provider not in ("metrica", "skillcorner"):
            messagebox.showwarning("Proveedor no válido", "Usa metrica o skillcorner.", parent=self.root)
            return
        identifier = simpledialog.askstring("ID del partido", "Introduce el ID público del partido:", parent=self.root)
        if not identifier:
            return
        start_s = simpledialog.askfloat("Inicio", "Segundo inicial:", initialvalue=0.0, minvalue=0.0, parent=self.root)
        if start_s is None:
            return
        end_s = simpledialog.askfloat("Final", "Segundo final:", initialvalue=60.0, minvalue=0.01, parent=self.root)
        if end_s is None:
            return
        if end_s <= start_s:
            messagebox.showwarning("Intervalo no válido", "El final debe ser posterior al inicio.", parent=self.root)
            return
        parent = filedialog.askdirectory(title="Dónde guardar el partido importado", parent=self.root)
        if not parent:
            return
        safe_id = identifier.strip().replace("/", "_").replace("\\", "_")
        destination = Path(parent) / ("pitch-replay-" + provider + "-" + safe_id)
        def task():
            clip = import_open_data(provider, identifier.strip(), start_s, end_s)
            save_clip(clip, destination)
            return clip
        def completed(clip):
            self.clip = clip
            self.clip_path = destination
            self.video_path = None
            self._load_player_identities()
            self._update_match()
        self._run_background(task, "Partido importado en " + str(destination), completed)
    def calibrate_video(self):
        video = filedialog.askopenfilename(
            title="Selecciona el vídeo del partido",
            parent=self.root,
            filetypes=[("Vídeos", "*.mp4 *.mov *.mkv *.avi"), ("Todos", "*.*")],
        )
        if not video:
            return
        calibration = filedialog.asksaveasfilename(
            title="Guardar calibración del campo",
            parent=self.root,
            defaultextension=".json",
            filetypes=[("Archivo JSON", "*.json")],
        )
        if not calibration:
            return
        if self.busy:
            return

        # The calibration window uses Pygame and must run on Windows' main thread.
        self.video_path = Path(video)
        self._set_status("Abriendo calibración. Marca y confirma los puntos del campo.")
        try:
            from .cli import main as cli_main

            code = cli_main(["calibrate", video, "-o", calibration])
            if code != 0:
                messagebox.showerror(
                    "No se pudo calibrar",
                    "La calibración no ha terminado. Comprueba que está instalado el extra de vídeo (extract).",
                    parent=self.root,
                )
                self._set_status("Calibración no completada.")
                return
            self.calibration_path = Path(calibration)
            self._set_status(f"Calibración guardada: {calibration}")
        except Exception as exc:
            messagebox.showerror("Error de calibración", str(exc), parent=self.root)
            self._set_status("No se pudo calibrar el vídeo.")

    def extract_video(self):
        if self.video_path is None or self.calibration_path is None:
            messagebox.showinfo(
                "Falta la calibración",
                "Primero utiliza Calibrar vídeo y guarda la calibración del campo.",
                parent=self.root,
            )
            return
        folder = filedialog.askdirectory(
            title="Elige dónde guardar el tracking extraído", parent=self.root
        )
        if not folder:
            return
        destination = Path(folder) / f"{self.video_path.stem}-tracking"
        video, calibration = self.video_path, self.calibration_path

        def task():
            from .cli import main as cli_main

            code = cli_main(
                ["extract", str(video), "-o", str(destination), "--calibration", str(calibration)]
            )
            if code != 0:
                raise RuntimeError(
                    "La extracción no ha terminado. Comprueba las dependencias opcionales, "
                    "los pesos del detector y la calibración."
                )
            return load_clip(destination)

        def completed(clip):
            self.clip = clip
            self.clip_path = destination
            self.video_path = video
            self._load_player_identities()
            self._update_match()

        self._run_background(
            task,
            f"Tracking extraído en {destination}",
            completed,
        )

    def play_clip(self):
        if not self._require_clip():
            return
        if self.busy:
            return
        self._set_status("Reproduciendo. Cierra la ventana del visor para volver.")
        try:
            run_viewer(self.clip, player_identities=self.player_identities, tactical_annotations=self.tactical_annotations, movement_sequences=self.movement_sequences)
            self._set_status("Reproducción finalizada.")
        except Exception as exc:
            messagebox.showerror("Error de reproducción", str(exc), parent=self.root)
            self._set_status("No se pudo reproducir el análisis.")

    def _load_player_identities(self):
        self.player_identities = {}
        self.tactical_annotations = []
        self.video_annotations = {}
        self.movement_sequences = []
        if self.clip_path is None:
            return

        path = self.clip_path / "players.json"
        if path.exists():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if payload.get("version") != 1 or not isinstance(payload.get("players"), dict):
                    raise ValueError("Formato de players.json no compatible.")
                valid_ids = {str(track_id) for track_id in summary(self.clip)["tracks"]}
                self.player_identities = {
                    str(track_id): {
                        "name": str(value.get("name", "")).strip(),
                        "number": str(value.get("number", "")).strip(),
                    }
                    for track_id, value in payload["players"].items()
                    if str(track_id) in valid_ids and isinstance(value, dict)
                }
            except (OSError, ValueError, TypeError, AttributeError) as exc:
                messagebox.showwarning("Identificaciones no cargadas", f"No se ha podido leer players.json: {exc}", parent=self.root)

        video_annotation_path = self.clip_path / "video_annotations.json"
        if video_annotation_path.exists():
            try:
                payload = json.loads(video_annotation_path.read_text(encoding="utf-8"))
                if payload.get("version") != 1 or not isinstance(payload.get("annotations"), list):
                    raise ValueError("Formato de video_annotations.json no compatible.")
                self.video_annotations = payload
            except (OSError, ValueError, TypeError) as exc:
                messagebox.showwarning("Anotaciones de vídeo no cargadas", str(exc), parent=self.root)

        sequence_path = self.clip_path / "movement_sequences.json"
        if sequence_path.exists():
            try:
                from .sequences import validate_sequences
                payload = json.loads(sequence_path.read_text(encoding="utf-8"))
                if payload.get("version") != 1 or not isinstance(payload.get("sequences"), list):
                    raise ValueError("Formato de movement_sequences.json no compatible.")
                self.movement_sequences = validate_sequences(payload["sequences"], self.clip.meta.n_frames)
            except (OSError, ValueError, TypeError, AttributeError) as exc:
                messagebox.showwarning("Secuencias de movimiento no cargadas", str(exc), parent=self.root)

        annotation_path = self.clip_path / "annotations.json"
        if annotation_path.exists():
            try:
                payload = json.loads(annotation_path.read_text(encoding="utf-8"))
                if payload.get("version") != 1 or not isinstance(payload.get("annotations"), list):
                    raise ValueError("Formato de annotations.json no compatible.")
                self.tactical_annotations = [item for item in payload["annotations"] if isinstance(item, dict)]
            except (OSError, ValueError, TypeError) as exc:
                messagebox.showwarning("Anotaciones no cargadas", f"No se ha podido leer annotations.json: {exc}", parent=self.root)

    def _save_player_identities(self):
        if self.clip_path is None:
            raise RuntimeError("Este análisis no tiene una carpeta donde guardar los datos.")
        path = self.clip_path / "players.json"
        temporary = path.with_suffix(".json.tmp")
        payload = {"version": 1, "players": self.player_identities}
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
        temporary.replace(path)

    def _roster_file(self) -> Path:
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "PitchReplay" / "rosters.json"

    def _load_team_rosters(self) -> dict[str, list[dict[str, str]]]:
        path = self._roster_file()
        if not path.exists():
            return {}
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("version") != 1 or not isinstance(payload.get("teams"), dict):
            raise ValueError("Formato de rosters.json no compatible.")
        result = {}
        for team, players in payload["teams"].items():
            if not isinstance(team, str) or not isinstance(players, list):
                continue
            clean = []
            for player in players:
                if isinstance(player, dict):
                    name = str(player.get("name", "")).strip()
                    number = str(player.get("number", "")).strip()
                    if name or number:
                        clean.append({"name": name, "number": number})
            result[team] = clean
        return result

    def _save_team_rosters(self, rosters: dict[str, list[dict[str, str]]]):
        path = self._roster_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        payload = {"version": 1, "teams": rosters}
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
        temporary.replace(path)

    def manage_team_rosters(self):
        try:
            rosters = self._load_team_rosters()
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("No se pudieron cargar las plantillas", str(exc), parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.title("Plantillas reutilizables de equipos")
        window.geometry("640x440")
        window.transient(self.root)
        window.grab_set()
        outer = ttk.Frame(window, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Guarda las plantillas de cada equipo para reutilizarlas en distintos partidos.").pack(anchor="w", pady=(0, 10))
        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        team_list = tk.Listbox(body, exportselection=False, width=24)
        team_list.pack(side="left", fill="y")
        player_frame = ttk.Frame(body)
        player_frame.pack(side="left", fill="both", expand=True, padx=(12, 0))
        player_list = tk.Listbox(player_frame, exportselection=False)
        player_list.pack(fill="both", expand=True)

        def selected_team():
            selection = team_list.curselection()
            return team_list.get(selection[0]) if selection else None

        def refresh_teams(select=None):
            team_list.delete(0, "end")
            for name in sorted(rosters, key=str.casefold):
                team_list.insert("end", name)
            if select in rosters:
                index = sorted(rosters, key=str.casefold).index(select)
                team_list.selection_set(index)
                team_list.event_generate("<<ListboxSelect>>")
            else:
                player_list.delete(0, "end")

        def refresh_players(_event=None):
            player_list.delete(0, "end")
            team = selected_team()
            if team:
                for player in rosters[team]:
                    player_list.insert("end", f"#{player['number']}  {player['name']}".strip())

        def add_team():
            name = simpledialog.askstring("Nuevo equipo", "Nombre del equipo:", parent=window)
            if not name or not name.strip():
                return
            name = name.strip()
            if name in rosters:
                messagebox.showinfo("Equipo existente", "Ese equipo ya tiene una plantilla.", parent=window)
                return
            rosters[name] = []
            self._save_team_rosters(rosters)
            refresh_teams(name)

        def add_player():
            team = selected_team()
            if not team:
                messagebox.showinfo("Selecciona un equipo", "Elige un equipo primero.", parent=window)
                return
            name = simpledialog.askstring("Jugador", "Nombre del jugador:", parent=window)
            if not name or not name.strip():
                return
            number = simpledialog.askstring("Dorsal", "Dorsal (opcional):", parent=window)
            if number is None:
                return
            number = number.strip()
            if number and any(p["number"] == number for p in rosters[team]):
                messagebox.showwarning("Dorsal repetido", "Ese dorsal ya está en la plantilla del equipo.", parent=window)
                return
            rosters[team].append({"name": name.strip(), "number": number})
            self._save_team_rosters(rosters)
            refresh_players()

        def edit_player():
            team = selected_team()
            selection = player_list.curselection()
            if not team or not selection:
                return
            index = selection[0]
            current = rosters[team][index]
            name = simpledialog.askstring("Editar jugador", "Nombre:", initialvalue=current["name"], parent=window)
            if name is None or not name.strip():
                return
            number = simpledialog.askstring("Editar dorsal", "Dorsal:", initialvalue=current["number"], parent=window)
            if number is None:
                return
            number = number.strip()
            if number and any(i != index and p["number"] == number for i, p in enumerate(rosters[team])):
                messagebox.showwarning("Dorsal repetido", "Ese dorsal ya está asignado en este equipo.", parent=window)
                return
            rosters[team][index] = {"name": name.strip(), "number": number}
            self._save_team_rosters(rosters)
            refresh_players()

        def remove_player():
            team = selected_team()
            selection = player_list.curselection()
            if not team or not selection:
                return
            del rosters[team][selection[0]]
            self._save_team_rosters(rosters)
            refresh_players()

        def remove_team():
            team = selected_team()
            if not team:
                return
            if not messagebox.askyesno("Eliminar equipo", f"¿Eliminar la plantilla de {team}?", parent=window):
                return
            del rosters[team]
            self._save_team_rosters(rosters)
            refresh_teams()

        team_list.bind("<<ListboxSelect>>", refresh_players)
        ttk.Button(outer, text="Nuevo equipo", command=add_team).pack(anchor="w", pady=(10, 4))
        actions = ttk.Frame(outer)
        actions.pack(fill="x")
        ttk.Button(actions, text="Añadir jugador", command=add_player).pack(side="left")
        ttk.Button(actions, text="Editar", command=edit_player).pack(side="left", padx=6)
        ttk.Button(actions, text="Eliminar jugador", command=remove_player).pack(side="left")
        ttk.Button(actions, text="Eliminar equipo", command=remove_team).pack(side="left", padx=6)
        ttk.Button(actions, text="Cerrar", command=window.destroy).pack(side="right")
        refresh_teams()

    def assign_from_team_roster(self, table, parent):
        selected = table.selection()
        if not selected:
            messagebox.showinfo("Selecciona un track", "Selecciona primero la trayectoria que quieres identificar.", parent=parent)
            return
        try:
            rosters = self._load_team_rosters()
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("No se pudieron cargar las plantillas", str(exc), parent=parent)
            return
        if not rosters or not any(rosters.values()):
            messagebox.showinfo("Sin plantillas", "Crea primero una plantilla desde «Plantillas de equipos».", parent=parent)
            return
        dialog = tk.Toplevel(parent)
        dialog.title("Asignar jugador de plantilla")
        dialog.geometry("390x190")
        dialog.transient(parent)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Equipo:").pack(anchor="w")
        team_var = tk.StringVar(value=next((name for name, players in rosters.items() if players), ""))
        team_box = ttk.Combobox(frame, textvariable=team_var, state="readonly", values=tuple(name for name, players in rosters.items() if players))
        team_box.pack(fill="x", pady=(3, 8))
        ttk.Label(frame, text="Jugador:").pack(anchor="w")
        player_var = tk.StringVar()
        player_box = ttk.Combobox(frame, textvariable=player_var, state="readonly")
        player_box.pack(fill="x", pady=(3, 10))
        lookup = {}

        def update_players(_event=None):
            lookup.clear()
            options = []
            for player in rosters.get(team_var.get(), []):
                label = f"#{player['number']} · {player['name']}" if player["number"] else player["name"]
                lookup[label] = player
                options.append(label)
            player_box["values"] = options
            player_var.set(options[0] if options else "")

        def apply():
            player = lookup.get(player_var.get())
            if not player:
                return
            track_id = selected[0]
            self.player_identities[track_id] = dict(player)
            try:
                self._save_player_identities()
            except OSError as exc:
                messagebox.showerror("No se pudo guardar", str(exc), parent=dialog)
                return
            parent.event_generate("<<RosterIdentityUpdated>>")
            self._set_status(f"Jugador {player['name']} asignado al track {track_id}.")
            dialog.destroy()

        team_box.bind("<<ComboboxSelected>>", update_players)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Asignar al track seleccionado", command=apply).pack(side="left")
        ttk.Button(buttons, text="Cancelar", command=dialog.destroy).pack(side="right")
        update_players()

    def export_players_csv(self):
        if not self._require_clip() or self.clip_path is None:
            return
        output = filedialog.asksaveasfilename(
            title="Exportar plantilla de jugadores",
            parent=self.root,
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile="plantilla-jugadores.csv",
        )
        if not output:
            return
        roles = {
            "home": self.clip.meta.home.name, "away": self.clip.meta.away.name,
            "referee": "Árbitro", "unknown": "Otros",
        }
        try:
            with Path(output).open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=("track_id", "equipo_rol", "dorsal", "nombre"))
                writer.writeheader()
                for track_id, item in summary(self.clip)["tracks"].items():
                    identity = self.player_identities.get(str(track_id), {})
                    writer.writerow({
                        "track_id": str(track_id),
                        "equipo_rol": roles.get(item["role"], item["role"]),
                        "dorsal": identity.get("number", ""),
                        "nombre": identity.get("name", ""),
                    })
            self._set_status(f"Plantilla CSV exportada: {output}")
            messagebox.showinfo(
                "Plantilla exportada",
                "Edita las columnas dorsal y nombre en una hoja de cálculo y vuelve a importarla. No cambies track_id.",
                parent=self.root,
            )
        except OSError as exc:
            messagebox.showerror("No se pudo exportar", str(exc), parent=self.root)

    def import_players_csv(self):
        if not self._require_clip() or self.clip_path is None:
            return
        source = filedialog.askopenfilename(
            title="Importar plantilla de jugadores",
            parent=self.root,
            filetypes=[("CSV", "*.csv"), ("Todos", "*.*")],
        )
        if not source:
            return
        valid_ids = {str(track_id) for track_id in summary(self.clip)["tracks"]}
        updates = {}
        try:
            with Path(source).open("r", newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                required = {"track_id", "dorsal", "nombre"}
                if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
                    raise ValueError("El CSV debe incluir las columnas track_id, dorsal y nombre.")
                for line_number, row in enumerate(reader, start=2):
                    track_id = (row.get("track_id") or "").strip()
                    if not track_id:
                        continue
                    if track_id not in valid_ids:
                        raise ValueError(f"El track_id '{track_id}' de la fila {line_number} no pertenece a este análisis.")
                    if track_id in updates:
                        raise ValueError(f"El track_id '{track_id}' está repetido en la fila {line_number}.")
                    name = (row.get("nombre") or "").strip()
                    number = (row.get("dorsal") or "").strip()
                    updates[track_id] = {"name": name, "number": number} if name or number else None
            if not updates:
                raise ValueError("El CSV no contiene asignaciones para importar.")
            merged = dict(self.player_identities)
            for track_id, identity in updates.items():
                if identity is None:
                    merged.pop(track_id, None)
                else:
                    merged[track_id] = identity
            previous = self.player_identities
            self.player_identities = merged
            try:
                self._save_player_identities()
            except Exception:
                self.player_identities = previous
                raise
            self._set_status(f"Se han importado {len(updates)} filas de identificación.")
            messagebox.showinfo(
                "Importación completada",
                f"Se han aplicado {len(updates)} filas. Las filas omitidas no han cambiado.",
                parent=self.root,
            )
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            messagebox.showerror("No se pudo importar el CSV", str(exc), parent=self.root)

    def manage_players(self):
        if not self._require_clip():
            return
        if self.clip_path is None:
            messagebox.showinfo("Guarda primero el análisis", "Para conservar los nombres y dorsales, el análisis debe estar guardado en una carpeta.", parent=self.root)
            return
        try:
            data = summary(self.clip)
            roles = {"home": self.clip.meta.home.name, "away": self.clip.meta.away.name, "referee": "Árbitro", "unknown": "Otros"}
            records = [(str(track_id), roles.get(item["role"], item["role"])) for track_id, item in data["tracks"].items()]
            window = tk.Toplevel(self.root)
            window.title("Identificación manual de jugadores")
            window.geometry("620x460")
            window.transient(self.root)
            window.grab_set()
            outer = ttk.Frame(window, padding=16)
            outer.pack(fill="both", expand=True)
            ttk.Label(outer, text="Asocia manualmente cada trayectoria con un jugador y su dorsal.", wraplength=570).pack(anchor="w", pady=(0, 10))
            columns = ("track", "team", "number", "name")
            table = ttk.Treeview(outer, columns=columns, show="headings", selectmode="browse")
            for column, heading, width in (("track", "ID track", 75), ("team", "Equipo/rol", 155), ("number", "Dorsal", 75), ("name", "Nombre del jugador", 230)):
                table.heading(column, text=heading)
                table.column(column, width=width, anchor="w")
            table.pack(fill="both", expand=True)

            def refresh():
                for row in table.get_children():
                    table.delete(row)
                for track_id, team in records:
                    identity = self.player_identities.get(track_id, {})
                    table.insert("", "end", iid=track_id, values=(track_id, team, identity.get("number", ""), identity.get("name", "")))

            def edit_selected():
                selected = table.selection()
                if not selected:
                    messagebox.showinfo("Selecciona un track", "Elige una fila primero.", parent=window)
                    return
                track_id = selected[0]
                current = self.player_identities.get(track_id, {})
                name = simpledialog.askstring("Nombre del jugador", f"Nombre para el track {track_id}:", initialvalue=current.get("name", ""), parent=window)
                if name is None:
                    return
                number = simpledialog.askstring("Dorsal", "Número de camiseta (opcional):", initialvalue=current.get("number", ""), parent=window)
                if number is None:
                    return
                name, number = name.strip(), number.strip()
                if not name and not number:
                    self.player_identities.pop(track_id, None)
                else:
                    self.player_identities[track_id] = {"name": name, "number": number}
                refresh()
                table.selection_set(track_id)
                try:
                    self._save_player_identities()
                    self._set_status("Identificación guardada en players.json.")
                except OSError as exc:
                    messagebox.showerror("No se pudo guardar", str(exc), parent=window)

            def remove_selected():
                selected = table.selection()
                if not selected:
                    return
                self.player_identities.pop(selected[0], None)
                refresh()
                try:
                    self._save_player_identities()
                    self._set_status("Identificación eliminada.")
                except OSError as exc:
                    messagebox.showerror("No se pudo guardar", str(exc), parent=window)

            buttons = ttk.Frame(outer)
            buttons.pack(fill="x", pady=(10, 0))
            ttk.Button(buttons, text="Asignar / editar", command=edit_selected).pack(side="left")
            ttk.Button(buttons, text="Quitar asignación", command=remove_selected).pack(side="left", padx=8)
            ttk.Button(buttons, text="Importar CSV", command=self.import_players_csv).pack(side="left", padx=8)
            ttk.Button(buttons, text="Exportar CSV", command=self.export_players_csv).pack(side="left")
            ttk.Button(buttons, text="Asignar desde plantilla", command=lambda: self.assign_from_team_roster(table, window)).pack(side="left", padx=8)
            ttk.Button(buttons, text="Cerrar", command=window.destroy).pack(side="right")
            refresh()
            window.bind("<<RosterIdentityUpdated>>", lambda _event: refresh())
        except Exception as exc:
            messagebox.showerror("Error de identificación", str(exc), parent=self.root)

    def open_tactical_editor(self):
        if not self._require_clip():
            return
        if self.clip_path is None:
            messagebox.showinfo("Guarda primero el análisis", "El editor necesita una carpeta de análisis para conservar las anotaciones.", parent=self.root)
            return
        from .tactical import TacticalEditor
        editor = TacticalEditor(self.root, self.clip, self.tactical_annotations)
        self.root.wait_window(editor.window)
        if editor.result is None:
            return
        self.tactical_annotations = editor.result
        path = self.clip_path / "annotations.json"
        temporary = path.with_suffix(".json.tmp")
        try:
            payload = {"version": 1, "annotations": self.tactical_annotations}
            temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
            temporary.replace(path)
            self._set_status(f"Anotaciones tácticas guardadas: {len(self.tactical_annotations)}")
        except OSError as exc:
            messagebox.showerror("No se pudieron guardar las anotaciones", str(exc), parent=self.root)
    def open_sequence_editor(self):
        if not self._require_clip():
            return
        if self.clip_path is None:
            messagebox.showinfo("Guarda primero el análisis", "Las secuencias se guardan junto al análisis.", parent=self.root)
            return
        try:
            from .sequence_editor import SequenceEditor
            editor = SequenceEditor(self.root, self.clip, self.movement_sequences)
            self.root.wait_window(editor.window)
            if editor.result is None:
                return
            self.movement_sequences = editor.result
            target = self.clip_path / "movement_sequences.json"
            temporary = target.with_suffix(".json.tmp")
            payload = {"version": 1, "sequences": self.movement_sequences}
            temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
            temporary.replace(target)
            self._set_status(f"Secuencias guardadas: {len(self.movement_sequences)}")
        except Exception as exc:
            messagebox.showerror("No se pudo abrir el editor de movimientos", str(exc), parent=self.root)

    def open_video_tactical_editor(self):
        if not self._require_clip():
            return
        if self.clip_path is None:
            messagebox.showinfo("Guarda primero el análisis", "Las anotaciones se guardan junto al análisis.", parent=self.root)
            return
        source = self.video_path or (Path(self.clip.meta.source_video) if self.clip.meta.source_video else None)
        if source is None or not source.is_file():
            selected = filedialog.askopenfilename(title="Selecciona el vídeo original", parent=self.root,
                filetypes=[("Vídeos", "*.mp4 *.mov *.mkv *.avi"), ("Todos", "*.*")])
            if not selected:
                return
            source = Path(selected)
        saved_video = self.video_annotations.get("video")
        previous_annotations = self.video_annotations.get("annotations", [])
        if saved_video and Path(saved_video).resolve() != source.resolve():
            reuse = messagebox.askyesno("Vídeo diferente", "Las anotaciones guardadas pertenecen a otro archivo de vídeo. ¿Quieres reutilizarlas igualmente?", parent=self.root)
            if not reuse:
                previous_annotations = []
        try:
            from .video_tactical import VideoTacticalEditor
            editor = VideoTacticalEditor(self.root, source, previous_annotations)
            self.root.wait_window(editor.window)
            if editor.result is None:
                return
            self.video_annotations = editor.result
            self.video_path = source
            target = self.clip_path / "video_annotations.json"
            temporary = target.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(self.video_annotations, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
            temporary.replace(target)
            self._set_status(f"Anotaciones sobre vídeo guardadas: {len(self.video_annotations['annotations'])}")
        except Exception as exc:
            messagebox.showerror("No se pudo abrir el editor de vídeo", str(exc), parent=self.root)
    def show_stats(self):
        if not self._require_clip():
            return
        try:
            data = summary(self.clip)
            window = tk.Toplevel(self.root)
            window.title("Análisis individual y colectivo")
            window.geometry("900x600")
            window.minsize(760, 480)
            outer = ttk.Frame(window, padding=16)
            outer.pack(fill="both", expand=True)
            ttk.Label(outer, text="RESUMEN DEL PARTIDO", font=("Segoe UI", 15, "bold")).pack(anchor="w")
            home_share = data["possession_share"]["home"]
            away_share = data["possession_share"]["away"]
            ttk.Label(
                outer,
                text=f"{self.clip.meta.home.name}: {home_share:.0%} de posesión    ·    "
                f"{self.clip.meta.away.name}: {away_share:.0%}    ·    "
                f"Pases estimados: {data['pass_count']['home']} - {data['pass_count']['away']}",
            ).pack(anchor="w", pady=(4, 12))
            ttk.Label(outer, text="RENDIMIENTO POR TRACK", font=("Segoe UI", 12, "bold")).pack(anchor="w")
            controls = ttk.Frame(outer)
            controls.pack(fill="x", pady=7)
            ttk.Label(controls, text="Equipo:").pack(side="left")
            role_filter = tk.StringVar(value="Todos")
            role_box = ttk.Combobox(
                controls, textvariable=role_filter, state="readonly", width=18,
                values=("Todos", self.clip.meta.home.name, self.clip.meta.away.name, "Árbitro", "Otros"),
            )
            role_box.pack(side="left", padx=(7, 0))
            columns = ("track", "team", "distance", "top_speed", "mean_speed", "sprints", "observed")
            table = ttk.Treeview(outer, columns=columns, show="headings", selectmode="browse")
            headings = {
                "track": "Jugador / ID", "team": "Equipo/rol", "distance": "Distancia (m)",
                "top_speed": "Vel. máx. (km/h)", "mean_speed": "Vel. media (km/h)",
                "sprints": "Sprints", "observed": "Muestras válidas",
            }
            widths = {"track": 190, "team": 145, "distance": 110, "top_speed": 130, "mean_speed": 130, "sprints": 75, "observed": 125}
            for column in columns:
                table.heading(column, text=headings[column])
                table.column(column, width=widths[column], anchor="center")
            table.pack(fill="both", expand=True)
            scrollbar = ttk.Scrollbar(outer, orient="vertical", command=table.yview)
            table.configure(yscrollcommand=scrollbar.set)
            scrollbar.place(relx=1.0, rely=0.30, relheight=0.54, anchor="ne")
            details = ttk.Label(outer, text="Selecciona un track para consultar sus datos.", wraplength=840)
            details.pack(anchor="w", pady=(10, 4))
            total_frames = max(1, self.clip.meta.n_frames)
            roles = {
                "home": self.clip.meta.home.name, "away": self.clip.meta.away.name,
                "referee": "Árbitro", "unknown": "Otros",
            }
            records = []
            for track_id, item in data["tracks"].items():
                role = item["role"]
                identity = self.player_identities.get(str(track_id), {})
                identity_label = ("#" + identity.get("number", "") + " " if identity.get("number") else "") + identity.get("name", "")
                record = {"id": track_id, "role": role, "team": roles.get(role, role), "stats": item, "identity": identity_label.strip()}
                records.append(record)
            def refresh(*_):
                for row in table.get_children():
                    table.delete(row)
                selected = role_filter.get()
                for record in records:
                    if selected != "Todos" and record["team"] != selected:
                        continue
                    item = record["stats"]
                    top = item["top_speed_smoothed_mps"]
                    mean = item["mean_speed_mps"]
                    table.insert("", "end", iid=record["id"], values=(
                        (record["id"] + " · " + record["identity"]) if record["identity"] else record["id"], record["team"], f"{item['distance_m']:.1f}",
                        f"{top * 3.6:.1f}" if top is not None else "—",
                        f"{mean * 3.6:.1f}" if mean is not None else "—",
                        item["sprints"], f"{item['observed_frames'] / total_frames:.0%}",
                    ))
            def show_selected(_event=None):
                selected = table.selection()
                if not selected:
                    return
                record = next((r for r in records if r["id"] == selected[0]), None)
                if record is None:
                    return
                item = record["stats"]
                top = item["top_speed_smoothed_mps"]
                mean = item["mean_speed_mps"]
                details.configure(text=(
                    f"{record['identity'] + ' · ' if record['identity'] else ''}Track {record['id']} · {record['team']}  |  "
                    f"Distancia: {item['distance_m']:.1f} m  |  "
                    f"Velocidad máxima suavizada: {top * 3.6:.1f} km/h  |  "
                    f"Velocidad media: {mean * 3.6:.1f} km/h  |  "
                    f"Sprints: {item['sprints']}  |  "
                    f"Muestras observadas: {item['observed_frames']} de {total_frames}"
                ))
            role_box.bind("<<ComboboxSelected>>", refresh)
            table.bind("<<TreeviewSelect>>", show_selected)
            refresh()
            ttk.Label(
                outer,
                text="Nota: las velocidades y distancias se calculan sobre muestras observadas y tramos válidos; no equivalen a GPS. Los IDs no identifican nominalmente a los jugadores.",
                wraplength=840,
            ).pack(anchor="w", pady=(8, 0))
        except Exception as exc:
            messagebox.showerror("Error de estadísticas", str(exc), parent=self.root)
    def export_video(self):
        if not self._require_clip():
            return
        output = filedialog.asksaveasfilename(
            title="Exportar análisis a vídeo",
            parent=self.root,
            defaultextension=".mp4",
            filetypes=[("Vídeo MP4", "*.mp4")],
        )
        if not output:
            return
        clip = self.clip
        destination = Path(output)
        include_source = bool(self.video_annotations.get("annotations")) and messagebox.askyesno("Exportación de vídeo", "¿Quieres incluir el vídeo original anotado junto al análisis táctico?", parent=self.root)
        source = self.video_path or (Path(clip.meta.source_video) if clip.meta.source_video else None)
        if include_source and (source is None or not source.is_file()):
            messagebox.showwarning("Vídeo original no disponible", "Selecciona o calibra el vídeo original antes de exportar.", parent=self.root)
            return
        options = RenderOptions(width=3840, height=1080) if include_source else RenderOptions()
        self._run_background(
            lambda: render_video(clip, destination, options, side_by_side=include_source, video=source if include_source else None, player_identities=self.player_identities, tactical_annotations=self.tactical_annotations, video_annotations=self.video_annotations.get("annotations", []) if include_source else None, movement_sequences=self.movement_sequences),
            f"Vídeo exportado: {destination}",
        )


def main():
    root = tk.Tk()
    PitchReplayApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
