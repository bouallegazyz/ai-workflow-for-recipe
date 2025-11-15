"""Simple Tkinter GUI for the recette project.

Allows the user to enter ingredients, choose number of recipes and whether to
use the offline generator, then generate and display recipes. Selected
recipes can be saved to local storage via the existing helper.

Run: `python gui.py` (PowerShell example in README can be updated).
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Dict, Any

from recette import query_llm_for_recipes, generate_local_fallback, add_recipes_to_storage


class RecetteGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Recette - Recipe Generator")

        self.recipes: List[Dict[str, Any]] = []

        frm = ttk.Frame(root, padding=12)
        frm.grid(row=0, column=0, sticky="nsew")

        # Input area
        ttk.Label(frm, text="Ingredients:").grid(row=0, column=0, sticky="w")
        self.ing_text = tk.Text(frm, width=50, height=4)
        self.ing_text.grid(row=1, column=0, columnspan=3, sticky="we", pady=(0, 8))

        ttk.Label(frm, text="Number:").grid(row=2, column=0, sticky="w")
        self.num_var = tk.IntVar(value=3)
        self.num_spin = ttk.Spinbox(frm, from_=1, to=10, textvariable=self.num_var, width=5)
        self.num_spin.grid(row=2, column=1, sticky="w")

        self.offline_var = tk.BooleanVar(value=False)
        self.offline_cb = ttk.Checkbutton(frm, text="Offline (local) generator", variable=self.offline_var)
        self.offline_cb.grid(row=2, column=2, sticky="w")

        self.gen_btn = ttk.Button(frm, text="Generate", command=self.on_generate)
        self.gen_btn.grid(row=3, column=0, pady=(8, 12), sticky="w")

        # Results area: left listbox for titles, right text for details
        self.left_frame = ttk.Frame(frm)
        self.left_frame.grid(row=4, column=0, rowspan=4, sticky="nswe")
        ttk.Label(self.left_frame, text="Recipes:").pack(anchor="w")
        self.listbox = tk.Listbox(self.left_frame, width=40, height=12)
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select)

        self.right_frame = ttk.Frame(frm)
        self.right_frame.grid(row=4, column=1, columnspan=2, rowspan=4, sticky="nswe", padx=(12, 0))
        ttk.Label(self.right_frame, text="Details:").pack(anchor="w")
        self.detail_text = tk.Text(self.right_frame, width=60, height=12)
        self.detail_text.pack(fill="both", expand=True)

        self.save_btn = ttk.Button(self.right_frame, text="Save Selected", command=self.on_save_selected)
        self.save_btn.pack(side="right", pady=(8, 0))

        # Status bar
        self.status = tk.StringVar(value="Ready")
        ttk.Label(root, textvariable=self.status, relief="sunken", anchor="w").grid(row=1, column=0, sticky="we")

        root.columnconfigure(0, weight=1)

    def set_status(self, text: str) -> None:
        self.status.set(text)

    def on_generate(self) -> None:
        ingredients = self.ing_text.get("1.0", "end").strip()
        if not ingredients:
            messagebox.showinfo("Input required", "Please enter at least one ingredient.")
            return

        n = int(self.num_var.get() or 1)
        offline = bool(self.offline_var.get())

        # Disable UI
        self.gen_btn.config(state="disabled")
        self.set_status("Generating...")

        def worker() -> None:
            try:
                if offline:
                    results = generate_local_fallback(ingredients, n=n)
                else:
                    try:
                        results = query_llm_for_recipes(ingredients, n=n)
                    except Exception as e:
                        # On error, ask user if they'd like offline fallback
                        err = str(e)
                        self.root.after(0, lambda: messagebox.showwarning("Model error", f"{err}"))
                        results = generate_local_fallback(ingredients, n=n)

                self.recipes = results
                # Update UI on main thread
                self.root.after(0, self.populate_list)
            finally:
                self.root.after(0, lambda: self.gen_btn.config(state="normal"))
                self.root.after(0, lambda: self.set_status("Ready"))

        threading.Thread(target=worker, daemon=True).start()

    def populate_list(self) -> None:
        self.listbox.delete(0, tk.END)
        for r in self.recipes:
            title = r.get("title") or r.get("name") or "Untitled"
            self.listbox.insert(tk.END, title)

    def on_select(self, evt: tk.Event) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        r = self.recipes[idx]
        self.detail_text.delete("1.0", tk.END)
        out_lines = [f"Title: {r.get('title', '')}\n"]
        out_lines.append("Ingredients:\n")
        for ing in r.get("ingredients", []):
            out_lines.append(f"  - {ing}\n")
        out_lines.append("\nSteps:\n")
        for i, s in enumerate(r.get("steps", []), 1):
            out_lines.append(f"  {i}. {s}\n")
        if r.get("notes"):
            out_lines.append("\nNotes:\n")
            out_lines.append(r.get("notes") + "\n")
        self.detail_text.insert(tk.END, "".join(out_lines))

    def on_save_selected(self) -> None:
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("No selection", "Please select a recipe to save.")
            return
        idx = sel[0]
        recipe = [self.recipes[idx]]
        try:
            add_recipes_to_storage(recipe)
            messagebox.showinfo("Saved", "Recipe saved to local storage.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save recipe: {e}")


def main() -> None:
    root = tk.Tk()
    app = RecetteGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
