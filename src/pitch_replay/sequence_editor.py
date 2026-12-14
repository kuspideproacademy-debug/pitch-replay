"""Keyframe editor for animated player and ball movements on the pitch."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from .sequences import position_at, validate_sequences


class SequenceEditor:
    def __init__(self, parent, clip, sequences=None):
        self.parent = parent
        self.clip = clip
        self.total = int(clip.meta.n_frames)
        self.fps = float(clip.meta.fps)
        self.sequences = validate_sequences(sequences or [], self.total)
        self.selected = 0 if self.sequences else None
        self.frame = 0
        self.length = float(clip.meta.pitch_length)
        self.width = float(clip.meta.pitch_width)
        self.colour = tk.StringVar(value="#FFD166")
        self.kind = tk.StringVar(value="player")
        self.label = tk.StringVar(value="Jugador")
        self.result = None

        self.window = tk.Toplevel(parent)
        self.window.title("Secuencias de movimiento | Pitch Replay")
        self.window.geometry("1040x760")
        self.window.minsize(850, 620)
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self._close)

        toolbar = ttk.Frame(self.window, padding=10)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Nombre").pack(side="left")
        ttk.Entry(toolbar, textvariable=self.label, width=18).pack(side="left", padx=5)
        ttk.Label(toolbar, text="Tipo").pack(side="left", padx=(8, 3))
        ttk.Combobox(toolbar, textvariable=self.kind, state="readonly", width=10,
                     values=("player", "ball")).pack(side="left")
        ttk.Label(toolbar, text="Color").pack(side="left", padx=(8, 3))
        ttk.Combobox(toolbar, textvariable=self.colour, state="readonly", width=10,
                     values=("#FFD166", "#FFFFFF", "#FF6B6B", "#65D6A6", "#65B8FF")).pack(side="left")
        ttk.Button(toolbar, text="Crear elemento", command=self._create).pack(side="left", padx=8)

        body = ttk.Frame(self.window, padding=(10, 0))
        body.pack(fill="both", expand=True)
        side = ttk.Frame(body, width=220)
        side.pack(side="left", fill="y")
        ttk.Label(side, text="Elementos animados").pack(anchor="w")
        self.listbox = tk.Listbox(side, width=28, height=20, exportselection=False)
        self.listbox.pack(fill="y", expand=True, pady=5)
        self.listbox.bind("<<ListboxSelect>>", self._select)
        ttk.Button(side, text="Eliminar elemento", command=self._delete).pack(fill="x", pady=2)
        ttk.Button(side, text="Deshacer último punto", command=self._undo).pack(fill="x", pady=2)
        ttk.Label(side, text="Haz clic en el campo para colocar la posición del elemento seleccionado en el segundo indicado.", wraplength=205).pack(anchor="w", pady=10)

        self.canvas = tk.Canvas(body, bg="#0C151C", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.canvas.bind("<Configure>", lambda _e: self._redraw())
        self.canvas.bind("<Button-1>", self._add_point)

        controls = ttk.Frame(self.window, padding=10)
        controls.pack(fill="x")
        ttk.Button(controls, text="◀ Fotograma", command=lambda: self._seek(-1)).pack(side="left")
        self.slider = tk.Scale(controls, from_=0, to=max(0, self.total-1), orient="horizontal",
                               showvalue=False, resolution=1, command=self._set_frame)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(controls, text="Fotograma ▶", command=lambda: self._seek(1)).pack(side="left")
        self.time_label = ttk.Label(controls, width=18)
        self.time_label.pack(side="right")

        footer = ttk.Frame(self.window, padding=10)
        footer.pack(fill="x")
        ttk.Label(footer, text="Cada punto es una posición clave. Pitch Replay interpola el desplazamiento entre puntos.").pack(side="left")
        ttk.Button(footer, text="Cancelar", command=self._close).pack(side="right")
        ttk.Button(footer, text="Guardar secuencias", command=self._save).pack(side="right", padx=8)
        self._refresh_list()
        self._redraw()

    def _close(self):
        if self.window.winfo_exists():
            self.window.destroy()

    def _pitch_box(self):
        cw, ch = max(100, self.canvas.winfo_width()-50), max(100, self.canvas.winfo_height()-50)
        scale = min(cw/self.length, ch/self.width)
        w, h = self.length*scale, self.width*scale
        left, top = (self.canvas.winfo_width()-w)/2, (self.canvas.winfo_height()-h)/2
        return left, top, left+w, top+h

    def _to_canvas(self, x, y):
        left, top, right, bottom = self._pitch_box()
        return left+x*(right-left), top+y*(bottom-top)

    def _to_norm(self, x, y):
        left, top, right, bottom = self._pitch_box()
        return (max(0.0, min(1.0, (x-left)/(right-left))),
                max(0.0, min(1.0, (y-top)/(bottom-top))))

    def _redraw(self):
        c = self.canvas
        c.delete("all")
        left, top, right, bottom = self._pitch_box()
        c.create_rectangle(left, top, right, bottom, fill="#18483A", outline="#D5E4DB", width=2)
        mid = (left+right)/2
        c.create_line(mid, top, mid, bottom, fill="#D5E4DB", width=2)
        radius = (bottom-top)*0.12
        c.create_oval(mid-radius, (top+bottom)/2-radius, mid+radius, (top+bottom)/2+radius, outline="#D5E4DB", width=2)
        for side in (0, 1):
            x0, x1 = (left, left+(right-left)*0.16) if side == 0 else (right-(right-left)*0.16, right)
            cy = (top+bottom)/2
            c.create_rectangle(x0, cy-(bottom-top)*0.22, x1, cy+(bottom-top)*0.22, outline="#D5E4DB", width=2)
        for index, seq in enumerate(self.sequences):
            points = seq["keyframes"]
            colour = seq["colour"]
            if len(points) > 1:
                coords = []
                for p in points:
                    coords.extend(self._to_canvas(p["x"], p["y"]))
                c.create_line(*coords, fill=colour, width=3, smooth=False)
            for p in points:
                x, y = self._to_canvas(p["x"], p["y"])
                r = 5 if index != self.selected else 7
                c.create_oval(x-r, y-r, x+r, y+r, fill=colour, outline="#101820", width=2)
            if index == self.selected:
                position = position_at(seq, self.frame)
                if position:
                    x, y = self._to_canvas(*position)
                    c.create_oval(x-11, y-11, x+11, y+11, outline="#FFFFFF", width=2)
        self.time_label.configure(text=f"{self.frame/self.fps:.2f} s · {self.frame+1}/{self.total}")

    def _refresh_list(self):
        self.listbox.delete(0, "end")
        for seq in self.sequences:
            self.listbox.insert("end", f"{seq['label']} · {len(seq['keyframes'])} puntos")
        if self.selected is not None and self.selected < len(self.sequences):
            self.listbox.selection_set(self.selected)

    def _create(self):
        label = self.label.get().strip()
        if not label:
            messagebox.showinfo("Nombre necesario", "Escribe un nombre para el jugador o balón.", parent=self.window)
            return
        self.sequences.append({"label": label[:48], "kind": self.kind.get(),
                               "colour": self.colour.get(), "keyframes": []})
        self.selected = len(self.sequences)-1
        self._refresh_list()
        self._redraw()

    def _select(self, _event=None):
        selection = self.listbox.curselection()
        if selection:
            self.selected = selection[0]
            self._redraw()

    def _add_point(self, event):
        if self.selected is None:
            messagebox.showinfo("Crea un elemento", "Crea primero un jugador o balón.", parent=self.window)
            return
        x, y = self._to_norm(event.x, event.y)
        points = self.sequences[self.selected]["keyframes"]
        points[:] = [p for p in points if p["frame"] != self.frame]
        points.append({"frame": self.frame, "x": x, "y": y})
        points.sort(key=lambda p: p["frame"])
        self._refresh_list()
        self._redraw()

    def _set_frame(self, value):
        self.frame = max(0, min(self.total-1, int(float(value))))
        self._redraw()

    def _seek(self, delta):
        self.frame = max(0, min(self.total-1, self.frame+delta))
        self.slider.set(self.frame)
        self._redraw()

    def _delete(self):
        if self.selected is None:
            return
        del self.sequences[self.selected]
        self.selected = min(self.selected, len(self.sequences)-1) if self.sequences else None
        self._refresh_list()
        self._redraw()

    def _undo(self):
        if self.selected is None:
            return
        points = self.sequences[self.selected]["keyframes"]
        if points:
            points.pop()
            self._refresh_list()
            self._redraw()

    def _save(self):
        self.result = validate_sequences(self.sequences, self.total)
        self._close()
