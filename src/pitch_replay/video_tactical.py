"""Frame-by-frame tactical drawing over the original match video."""

from __future__ import annotations

import base64
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

import cv2


_ALLOWED_TOOLS = {"arrow", "line", "zone", "text"}
_ALLOWED_COLOURS = {"#FFD166", "#FFFFFF", "#FF6B6B", "#65D6A6", "#65B8FF"}


def _valid_annotations(items, total_frames):
    """Return safe, normalized annotations; ignore malformed saved entries."""
    result = []
    for raw in items or []:
        if not isinstance(raw, dict) or raw.get("type") not in _ALLOWED_TOOLS:
            continue
        try:
            start = int(raw["start_frame"])
            end = int(raw["end_frame"])
            coords = [float(raw[key]) for key in ("x1", "y1", "x2", "y2")]
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if start < 0 or end < start or start >= total_frames:
            continue
        if any(not 0.0 <= value <= 1.0 for value in coords):
            continue
        colour = raw.get("colour", "#FFD166")
        if colour not in _ALLOWED_COLOURS:
            colour = "#FFD166"
        result.append({
            "type": raw["type"],
            "start_frame": start,
            "end_frame": min(end, total_frames - 1),
            "x1": coords[0], "y1": coords[1],
            "x2": coords[2], "y2": coords[3],
            "text": str(raw.get("text", ""))[:160],
            "colour": colour,
        })
    return result


class VideoTacticalEditor:
    def __init__(self, parent, video_path: Path, annotations=None):
        self.parent = parent
        self.video_path = Path(video_path)
        self.result = None
        self.cap = cv2.VideoCapture(str(self.video_path))
        if not self.cap.isOpened():
            self.cap.release()
            raise ValueError(f"No se puede abrir el vídeo: {self.video_path}")
        self.fps = float(self.cap.get(cv2.CAP_PROP_FPS))
        self.total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if self.fps <= 0 or self.total <= 0 or self.width <= 0 or self.height <= 0:
            self.cap.release()
            raise ValueError("El vídeo no tiene metadatos de imagen o FPS válidos.")
        self.annotations = _valid_annotations(annotations, self.total)
        self.frame = 0
        self.tool = tk.StringVar(value="arrow")
        self.colour = tk.StringVar(value="#FFD166")
        self.start_s = tk.StringVar(value="0")
        self.end_s = tk.StringVar(value=f"{(self.total - 1) / self.fps:.2f}")
        self.drag_start = None
        self.preview = None

        self.window = tk.Toplevel(parent)
        self.window.title("Anotación táctica sobre vídeo")
        self.window.geometry("1120x790")
        self.window.minsize(850, 620)
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self._close)
        self.window.grab_set()

        bar = ttk.Frame(self.window, padding=8)
        bar.pack(fill="x")
        ttk.Label(bar, text="Herramienta").pack(side="left")
        for label, key in (("Flecha", "arrow"), ("Línea", "line"), ("Zona", "zone"), ("Texto", "text")):
            ttk.Radiobutton(bar, text=label, variable=self.tool, value=key).pack(side="left", padx=3)
        ttk.Label(bar, text="Color").pack(side="left", padx=(10, 3))
        ttk.Combobox(bar, textvariable=self.colour, state="readonly", width=10,
                     values=tuple(sorted(_ALLOWED_COLOURS))).pack(side="left")
        ttk.Label(bar, text="Desde s").pack(side="left", padx=(10, 3))
        ttk.Entry(bar, textvariable=self.start_s, width=7).pack(side="left")
        ttk.Label(bar, text="Hasta s").pack(side="left", padx=(6, 3))
        ttk.Entry(bar, textvariable=self.end_s, width=7).pack(side="left")

        self.canvas = tk.Canvas(self.window, bg="#101820", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True, padx=8, pady=4)
        self.canvas.bind("<Configure>", lambda _e: self._show_frame())
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._motion)
        self.canvas.bind("<ButtonRelease-1>", self._release)

        controls = ttk.Frame(self.window, padding=(8, 4))
        controls.pack(fill="x")
        ttk.Button(controls, text="◀ Fotograma", command=lambda: self._seek(-1)).pack(side="left")
        ttk.Button(controls, text="Fotograma ▶", command=lambda: self._seek(1)).pack(side="left", padx=5)
        self.position = tk.Scale(controls, from_=0, to=self.total - 1, orient="horizontal",
                                 showvalue=False, command=self._slider, resolution=1)
        self.position.pack(side="left", fill="x", expand=True, padx=8)
        self.time_label = ttk.Label(controls, width=20)
        self.time_label.pack(side="right")

        footer = ttk.Frame(self.window, padding=8)
        footer.pack(fill="x")
        self.items = tk.Listbox(footer, height=5, width=66, exportselection=False)
        self.items.pack(side="left", padx=(0, 8))
        ttk.Button(footer, text="Eliminar seleccionada", command=self._delete).pack(side="left")
        ttk.Button(footer, text="Vaciar", command=self._clear).pack(side="left", padx=5)
        ttk.Button(footer, text="Cancelar", command=self._close).pack(side="right")
        ttk.Button(footer, text="Guardar", command=self._save).pack(side="right", padx=8)
        self._refresh_list()
        self._show_frame()

    def _close(self):
        if self.cap:
            self.cap.release()
            self.cap = None
        if self.window.winfo_exists():
            self.window.destroy()

    def _slider(self, value):
        target = max(0, min(self.total - 1, int(float(value))))
        if target != self.frame:
            self.frame = target
            self._show_frame()

    def _seek(self, delta):
        self.frame = max(0, min(self.total - 1, self.frame + delta))
        self.position.set(self.frame)
        self._show_frame()

    def _bounds(self):
        cw, ch = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        scale = min(cw / self.width, ch / self.height)
        w, h = self.width * scale, self.height * scale
        x, y = (cw - w) / 2, (ch - h) / 2
        return x, y, x + w, y + h

    def _canvas_to_norm(self, x, y):
        left, top, right, bottom = self._bounds()
        return (max(0.0, min(1.0, (x-left)/(right-left))),
                max(0.0, min(1.0, (y-top)/(bottom-top))))

    def _norm_to_canvas(self, x, y):
        left, top, right, bottom = self._bounds()
        return left + x*(right-left), top + y*(bottom-top)

    def _show_frame(self):
        if not self.cap:
            return
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.frame)
        ok, image = self.cap.read()
        if not ok:
            return
        left, top, right, bottom = self._bounds()
        w, h = max(1, round(right-left)), max(1, round(bottom-top))
        image = cv2.resize(image, (w, h), interpolation=cv2.INTER_AREA)
        ok, encoded = cv2.imencode(".png", image)
        if not ok:
            return
        self.preview = tk.PhotoImage(
            data=base64.b64encode(encoded.tobytes()).decode("ascii"), format="png"
        )
        self.canvas.delete("all")
        self.canvas.create_image(left, top, image=self.preview, anchor="nw")
        for item in self.annotations:
            if item["start_frame"] <= self.frame <= item["end_frame"]:
                self._draw(item)
        self.time_label.configure(text=f"{self.frame/self.fps:.2f} s  ·  {self.frame+1}/{self.total}")

    def _draw(self, item):
        x1, y1 = self._norm_to_canvas(item["x1"], item["y1"])
        x2, y2 = self._norm_to_canvas(item["x2"], item["y2"])
        colour, kind = item.get("colour", "#FFD166"), item["type"]
        if kind == "arrow":
            self.canvas.create_line(x1, y1, x2, y2, fill=colour, width=4, arrow=tk.LAST,
                                    arrowshape=(14, 18, 7), tags="annotation")
        elif kind == "line":
            self.canvas.create_line(x1, y1, x2, y2, fill=colour, width=3, tags="annotation")
        elif kind == "zone":
            self.canvas.create_rectangle(x1, y1, x2, y2, fill=colour, stipple="gray25",
                                         outline=colour, width=3, tags="annotation")
        elif kind == "text":
            self.canvas.create_text(x1, y1, text=item.get("text", ""), fill=colour,
                                    font=("Segoe UI", 16, "bold"), anchor="nw", tags="annotation")

    def _press(self, event):
        self.drag_start = self._canvas_to_norm(event.x, event.y)
        if self.tool.get() == "text":
            label = simpledialog.askstring("Texto táctico", "Texto:", parent=self.window)
            if label and label.strip():
                self._add(self.drag_start, self.drag_start, label.strip())
            self.drag_start = None

    def _motion(self, event):
        if self.drag_start is None or self.tool.get() == "text":
            return
        self._show_frame()
        self._draw(self._new_item(self.drag_start, self._canvas_to_norm(event.x, event.y)))

    def _release(self, event):
        if self.drag_start is None or self.tool.get() == "text":
            return
        start = self.drag_start
        self.drag_start = None
        self._add(start, self._canvas_to_norm(event.x, event.y))

    def _new_item(self, start, end, label=""):
        try:
            a, b = float(self.start_s.get()), float(self.end_s.get())
            duration = (self.total - 1) / self.fps
            if a < 0 or b < a or b > duration:
                raise ValueError
        except ValueError:
            raise ValueError("El intervalo temporal debe estar dentro de la duración del vídeo.")
        start_frame = max(0, min(self.total - 1, round(a * self.fps)))
        end_frame = max(start_frame, min(self.total - 1, round(b * self.fps)))
        return {"type": self.tool.get(), "start_frame": start_frame,
                "end_frame": end_frame, "x1": start[0], "y1": start[1],
                "x2": end[0], "y2": end[1], "text": label[:160],
                "colour": self.colour.get()}

    def _add(self, start, end, label=""):
        try:
            self.annotations.append(self._new_item(start, end, label))
        except ValueError as exc:
            messagebox.showwarning("Intervalo no válido", str(exc), parent=self.window)
            return
        self._refresh_list()
        self._show_frame()

    def _refresh_list(self):
        self.items.delete(0, "end")
        for item in self.annotations:
            self.items.insert("end", f"{item['type']} · {item['start_frame']/self.fps:.1f}-{item['end_frame']/self.fps:.1f}s · {item.get('text','')}")

    def _delete(self):
        selected = self.items.curselection()
        if selected:
            del self.annotations[selected[0]]
            self._refresh_list()
            self._show_frame()

    def _clear(self):
        if self.annotations and messagebox.askyesno(
            "Vaciar anotaciones", "¿Eliminar todas las anotaciones de este vídeo?",
            parent=self.window,
        ):
            self.annotations.clear()
            self._refresh_list()
            self._show_frame()

    def _save(self):
        self.result = {"version": 1, "video": str(self.video_path), "fps": self.fps,
                       "width": self.width, "height": self.height,
                       "annotations": self.annotations}
        self._close()
