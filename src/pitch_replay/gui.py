"""Spanish desktop interface for Pitch Replay's existing tracking workflow."""

from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .export import render_video
from .renderer import RenderOptions
from .stats import summary
from .synthetic import synthetic_clip
from .tracking import load_clip, save_clip
from .viewer import run_viewer


class PitchReplayApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Pitch Replay | Análisis de fútbol")
        self.root.geometry("760x520")
        self.root.minsize(650, 440)
        self.clip = None
        self.clip_path: Path | None = None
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
            text="Herramienta de análisis y visualización de tracking futbolístico",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(2, 20))

        current = ttk.LabelFrame(outer, text="Partido seleccionado", padding=14)
        current.pack(fill="x", pady=(0, 18))
        self.match_label = ttk.Label(
            current, text="Ningún partido cargado", wraplength=650
        )
        self.match_label.pack(anchor="w")
        self.detail_label = ttk.Label(current, text="Abre un análisis o crea una demo.")
        self.detail_label.pack(anchor="w", pady=(5, 0))

        actions = ttk.LabelFrame(outer, text="Herramientas", padding=14)
        actions.pack(fill="both", expand=True)
        grid = ttk.Frame(actions)
        grid.pack(fill="both", expand=True)
        for column in range(2):
            grid.columnconfigure(column, weight=1)
        buttons = [
            ("Crear demostración", self.create_demo),
            ("Abrir análisis", self.open_clip),
            ("Reproducir partido", self.play_clip),
            ("Ver estadísticas", self.show_stats),
            ("Exportar vídeo MP4", self.export_video),
        ]
        for index, (label, command) in enumerate(buttons):
            button = ttk.Button(
                grid, text=label, command=command, style="Action.TButton"
            )
            button.grid(
                row=index // 2,
                column=index % 2,
                sticky="ew",
                padx=6,
                pady=6,
            )
            if label != "Crear demostración":
                setattr(self, f"button_{index}", button)

        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(16, 5))
        self.status = ttk.Label(
            outer, text="Listo", style="Status.TLabel", wraplength=700
        )
        self.status.pack(anchor="w")

    def _set_status(self, message: str):
        self.status.configure(text=message)

    def _require_clip(self) -> bool:
        if self.clip is None:
            messagebox.showinfo(
                "Selecciona un partido",
                "Primero crea una demostración o abre una carpeta de análisis.",
                parent=self.root,
            )
            return False
        return True

    def _run_background(self, task, success_message: str):
        if self.busy:
            return
        self.busy = True
        self.progress.start(12)
        self._set_status("Procesando…")

        def worker():
            try:
                result = task()
                self.events.put(("success", success_message, result))
            except Exception as exc:  # surfaced in the desktop status/dialog
                self.events.put(("error", str(exc), None))

        threading.Thread(target=worker, daemon=True).start()

    def _drain_events(self):
        try:
            while True:
                kind, message, result = self.events.get_nowait()
                self.busy = False
                self.progress.stop()
                self._set_status(message)
                if kind == "error":
                    messagebox.showerror("No se pudo completar", message, parent=self.root)
                elif callable(result):
                    result()
        except queue.Empty:
            pass
        self.root.after(120, self._drain_events)

    def create_demo(self):
        folder = filedialog.askdirectory(
            title="Elige dónde guardar la demostración", parent=self.root
        )
        if not folder:
            return
        destination = Path(folder) / "pitch-replay-demo"

        def task():
            clip = synthetic_clip()
            save_clip(clip, destination)
            return clip

        def done():
            self.clip = result_clip
            self.clip_path = destination
            self._update_match()

        result_clip = synthetic_clip()
        self._run_background(
            lambda: (save_clip(result_clip, destination), result_clip)[1],
            f"Demostración creada en {destination}",
        )
        # The worker result is installed by the completion callback below.
        self._pending_demo = (result_clip, destination)

    def open_clip(self):
        folder = filedialog.askdirectory(
            title="Selecciona la carpeta que contiene match.json", parent=self.root
        )
        if not folder:
            return

        def task():
            return load_clip(Path(folder))

        def completed():
            self.clip = loaded
            self.clip_path = Path(folder)
            self._update_match()

        loaded = None

        def worker_task():
            nonlocal loaded
            loaded = load_clip(Path(folder))
            return loaded

        self._run_background(worker_task, f"Análisis cargado: {folder}")
        self._pending_open = (folder, completed)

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

    def play_clip(self):
        if not self._require_clip():
            return
        clip = self.clip
        self._run_background(
            lambda: run_viewer(clip),
            "Reproducción finalizada.",
        )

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
    app = PitchReplayApp(root)

    def poll_completion():
        # Resolve pending clip selections only after the worker has finished.
        if not app.busy:
            pending = getattr(app, "_pending_demo", None)
            if pending:
                app.clip, app.clip_path = pending
                del app._pending_demo
                app._update_match()
            pending = getattr(app, "_pending_open", None)
            if pending:
                folder, _callback = pending
                try:
                    app.clip = load_clip(Path(folder))
                    app.clip_path = Path(folder)
                    app._update_match()
                except Exception:
                    pass
                del app._pending_open
        root.after(180, poll_completion)

    root.after(180, poll_completion)
    root.mainloop()


if __name__ == "__main__":
    main()
