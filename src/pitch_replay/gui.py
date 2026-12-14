"""Spanish desktop interface for Pitch Replay's tracking and video workflows."""

from __future__ import annotations

import json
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
            run_viewer(self.clip)
            self._set_status("Reproducción finalizada.")
        except Exception as exc:
            messagebox.showerror("Error de reproducción", str(exc), parent=self.root)
            self._set_status("No se pudo reproducir el análisis.")

    def show_stats(self):
        if not self._require_clip():
            return
        try:
            data = summary(self.clip)
            window = tk.Toplevel(self.root)
            window.title("Estadísticas del partido")
            window.geometry("680x520")
            text = tk.Text(window, wrap="none", font=("Consolas", 10))
            ybar = ttk.Scrollbar(window, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=ybar.set)
            ybar.pack(side="right", fill="y")
            text.pack(side="left", fill="both", expand=True)
            text.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))
            text.configure(state="disabled")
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
        self._run_background(
            lambda: render_video(clip, destination, RenderOptions()),
            f"Vídeo exportado: {destination}",
        )


def main():
    root = tk.Tk()
    PitchReplayApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
