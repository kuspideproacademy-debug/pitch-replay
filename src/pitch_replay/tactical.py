"""Simple pitch-board editor for frame-ranged tactical annotations."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk


class TacticalEditor:
    """Edit arrows, lines, zones and labels in pitch coordinates."""

    def __init__(self, parent, clip, annotations):
        self.parent = parent
        self.clip = clip
        self.annotations = [dict(item) for item in annotations]
        self.result = None
        self.length = float(clip.meta.pitch_length)
        self.width = float(clip.meta.pitch_width)
        self.left, self.top, self.right, self.bottom = 36, 36, 900, 470
        self.tool = tk.StringVar(value="arrow")
        self.colour = tk.StringVar(value="#FFD166")
        self.start_s = tk.StringVar(value="0")
        self.end_s = tk.StringVar(value=f"{clip.duration:.1f}")
        self.drag_start = None

        self.window = tk.Toplevel(parent)
        self.window.title("Editor táctico | Pitch Replay")
        self.window.geometry("1020x690")
        self.window.minsize(850, 600)
        self.window.transient(parent)
        self.window.grab_set()

        toolbar = ttk.Frame(self.window, padding=10)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Herramienta:").pack(side="left")
        for label, value in (("Flecha", "arrow"), ("Línea", "line"), ("Zona", "zone"), ("Texto", "text")):
            ttk.Radiobutton(toolbar, text=label, variable=self.tool, value=value).pack(side="left", padx=5)
        ttk.Label(toolbar, text="Color:").pack(side="left", padx=(14, 4))
        ttk.Combobox(toolbar, textvariable=self.colour, state="readonly", width=10,
                     values=("#FFD166", "#FFFFFF", "#FF6B6B", "#65D6A6", "#65B8FF")).pack(side="left")
        ttk.Label(toolbar, text="Desde (s):").pack(side="left", padx=(14, 4))
        ttk.Entry(toolbar, textvariable=self.start_s, width=7).pack(side="left")
        ttk.Label(toolbar, text="Hasta (s):").pack(side="left", padx=(8, 4))
        ttk.Entry(toolbar, textvariable=self.end_s, width=7).pack(side="left")

        self.canvas = tk.Canvas(self.window, width=936, height=506, bg="#0C151C", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=4)
        self.canvas.bind("<Configure>", lambda _event: self._redraw())
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._motion)
        self.canvas.bind("<ButtonRelease-1>", self._release)

        bottom = ttk.Frame(self.window, padding=10)
        bottom.pack(fill="x")
        ttk.Label(bottom, text="Anotaciones:").pack(side="left")
        self.listbox = tk.Listbox(bottom, height=4, width=58, exportselection=False)
        self.listbox.pack(side="left", padx=8)
        ttk.Button(bottom, text="Eliminar seleccionada", command=self._delete).pack(side="left", padx=5)
        ttk.Button(bottom, text="Guardar anotaciones", command=self._save).pack(side="right")
        ttk.Button(bottom, text="Cancelar", command=self.window.destroy).pack(side="right", padx=8)
        self.window.update_idletasks()
        self._redraw()

    def _pitch_box(self):
        width = max(100, self.canvas.winfo_width() - 72)
        height = max(100, self.canvas.winfo_height() - 72)
        scale = min(width / self.length, height / self.width)
        w, h = self.length * scale, self.width * scale
        left = (self.canvas.winfo_width() - w) / 2
        top = (self.canvas.winfo_height() - h) / 2
        return left, top, left + w, top + h

    def _to_canvas(self, x, y):
        left, top, right, bottom = self._pitch_box()
        return left + (x + self.length / 2) / self.length * (right - left), top + (y + self.width / 2) / self.width * (bottom - top)

    def _to_pitch(self, x, y):
        left, top, right, bottom = self._pitch_box()
        px = max(left, min(right, x))
        py = max(top, min(bottom, y))
        return ((px - left) / (right - left) * self.length - self.length / 2,
                (py - top) / (bottom - top) * self.width - self.width / 2)

    def _redraw(self):
        c = self.canvas
        c.delete("all")
        left, top, right, bottom = self._pitch_box()
        c.create_rectangle(left, top, right, bottom, fill="#18483A", outline="#D5E4DB", width=2)
        mid = (left + right) / 2
        c.create_line(mid, top, mid, bottom, fill="#D5E4DB", width=2)
        c.create_oval(mid - (bottom-top)*0.12, (top+bottom)/2 - (bottom-top)*0.12,
                      mid + (bottom-top)*0.12, (top+bottom)/2 + (bottom-top)*0.12,
                      outline="#D5E4DB", width=2)
        for side in (0, 1):
            x0, x1 = (left, left+(right-left)*0.16) if side == 0 else (right-(right-left)*0.16, right)
            cy = (top+bottom)/2
            c.create_rectangle(x0, cy-(bottom-top)*0.22, x1, cy+(bottom-top)*0.22, outline="#D5E4DB", width=2)
        for item in self.annotations:
            self._draw_annotation(item)
        self.listbox.delete(0, "end")
        for item in self.annotations:
            self.listbox.insert("end", f"{item['type']} · {item['start_frame']/self.clip.meta.fps:.1f}-{item['end_frame']/self.clip.meta.fps:.1f}s · {item.get('text','')}")
        
    def _draw_annotation(self, item, preview=False):
        c = self.canvas
        x1, y1 = self._to_canvas(item["x1"], item["y1"])
        x2, y2 = self._to_canvas(item["x2"], item["y2"])
        colour = item.get("colour", "#FFD166")
        kind = item["type"]
        if kind == "arrow":
            c.create_line(x1, y1, x2, y2, fill=colour, width=4, arrow=tk.LAST, arrowshape=(14, 18, 7))
        elif kind == "line":
            c.create_line(x1, y1, x2, y2, fill=colour, width=3)
        elif kind == "zone":
            c.create_rectangle(x1, y1, x2, y2, fill=colour, stipple="gray25", outline=colour, width=3)
        elif kind == "text":
            c.create_text(x1, y1, text=item.get("text", ""), fill=colour, font=("Segoe UI", 15, "bold"), anchor="nw")

    def _press(self, event):
        self.drag_start = self._to_pitch(event.x, event.y)
        if self.tool.get() == "text":
            text = simpledialog.askstring("Texto táctico", "Texto de la anotación:", parent=self.window)
            if not text:
                self.drag_start = None
                return
            self._add(self.drag_start, self.drag_start, text=text)
            self.drag_start = None

    def _motion(self, event):
        if self.drag_start is None or self.tool.get() == "text":
            return
        self._redraw()
        end = self._to_pitch(event.x, event.y)
        item = self._new_item(self.drag_start, end)
        self._draw_annotation(item, preview=True)

    def _release(self, event):
        if self.drag_start is None or self.tool.get() == "text":
            return
        end = self._to_pitch(event.x, event.y)
        start = self.drag_start
        self.drag_start = None
        self._add(start, end)

    def _new_item(self, start, end, text=""):
        try:
            start_s, end_s = float(self.start_s.get()), float(self.end_s.get())
            if start_s < 0 or end_s < start_s or end_s > self.clip.duration:
                raise ValueError
        except ValueError:
            raise ValueError("El intervalo temporal no es válido.")
        return {
            "type": self.tool.get(), "start_frame": round(start_s * self.clip.meta.fps),
            "end_frame": round(end_s * self.clip.meta.fps), "x1": start[0], "y1": start[1],
            "x2": end[0], "y2": end[1], "text": text, "colour": self.colour.get(),
        }

    def _add(self, start, end, text=""):
        try:
            self.annotations.append(self._new_item(start, end, text))
        except ValueError as exc:
            messagebox.showwarning("Intervalo no válido", str(exc), parent=self.window)
            return
        self._redraw()

    def _delete(self):
        selection = self.listbox.curselection()
        if selection:
            del self.annotations[selection[0]]
            self._redraw()

    def _save(self):
        self.result = self.annotations
        self.window.destroy()
