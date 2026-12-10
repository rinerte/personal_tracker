#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV-трекер: здоровье, Anki, чтение, активности и питание.
Запуск: python tracker.py
"""

import csv
import statistics
from collections import defaultdict
from datetime import datetime, date, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox


BASE_DIR = Path(__file__).resolve().parent

FILES = {
    "activity": BASE_DIR / "activity.csv",
    "health": BASE_DIR / "health.csv",
    "anki": BASE_DIR / "anki.csv",
    "book": BASE_DIR / "book.csv",
    "food": BASE_DIR / "food.csv",
}

HEADERS = {
    "activity": ["DateTime", "Subject", "Minutes"],
    "health": ["DateTime", "SYS", "DIA", "PULSE"],
    "anki": ["DateTime", "Repeat", "Again", "New"],
    "book": ["DateTime", "Progress%", "Added", "Bookmark"],
    "food": [
        "DateTime",
        "Product",
        "Count",
        "Weight",
        "Protein",
        "Fat",
        "Carbohydrates",
        "Fiber",
        "Calories",
    ],
}

DT_FORMAT = "%Y-%m-%d %H:%M:%S"

KCAL_PER_PROTEIN = 4.0
KCAL_PER_FAT = 9.0
KCAL_PER_CARBS = 4.0

PROTEIN_SHARE_MIN = 0.15
PROTEIN_SHARE_MAX = 0.25
FAT_SHARE_MIN = 0.25
FAT_SHARE_MAX = 0.30
CARBS_SHARE_MIN = 0.45
CARBS_SHARE_MAX = 0.55

FIBER_G_PER_1000_KCAL = 14.0

# Порог подсветки низкой активности:
# 315 минут в неделю = 5,25 часа.
MIN_ACTIVITY_HOURS_PER_WEEK = 5.25


def ensure_files():
    for key, path in FILES.items():
        if not path.exists() or path.stat().st_size == 0:
            with path.open("w", newline="", encoding="utf-8-sig") as f:
                csv.writer(f).writerow(HEADERS[key])


def read_rows(key):
    path = FILES[key]
    result = []

    if not path.exists():
        return result

    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        for row in reader:
            try:
                row["_dt"] = datetime.strptime(
                    row["DateTime"].strip(),
                    DT_FORMAT,
                )
                result.append(row)
            except (ValueError, KeyError, TypeError, AttributeError):
                continue

    result.sort(key=lambda row: row["_dt"])
    return result


def append_row(key, values):
    ensure_files()

    with FILES[key].open("a", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerow(
            [datetime.now().strftime(DT_FORMAT), *values]
        )


def number(value):
    return float(str(value).strip().replace(",", "."))


def parse_progress(value):
    text = str(value).strip().replace(",", ".")

    if text.endswith("%"):
        text = text[:-1].strip()

    return float(text) / 100.0


def fmt_num(value):
    if value is None:
        return "—"

    return f"{value:.2f}".rstrip("0").rstrip(".")


def fmt_date(d):
    months = [
        "января", "февраля", "марта", "апреля",
        "мая", "июня", "июля", "августа",
        "сентября", "октября", "ноября", "декабря",
    ]
    return f"{d.day} {months[d.month - 1]} {d.year} года"


def in_last_days(dt, days):
    today = date.today()
    return today - timedelta(days=days - 1) <= dt.date() <= today


class TrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Личный трекер")
        self.root.geometry("1400x1000")
        self.root.minsize(900, 600)

        x = max(0, (self.root.winfo_screenwidth() - 1400) // 2)
        y = max(0, (self.root.winfo_screenheight() - 1000) // 2)
        self.root.geometry(f"1400x1000+{x}+{y}")

        ensure_files()
        self._configure_styles()

        outer = ttk.Panedwindow(root, orient=tk.HORIZONTAL)
        outer.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        summary_frame = ttk.Frame(outer, padding=8)
        input_frame = ttk.Frame(outer, padding=8)

        outer.add(summary_frame, weight=3)
        outer.add(input_frame, weight=2)

        ttk.Label(
            summary_frame,
            text="Сводка",
            style="Title.TLabel",
        ).pack(anchor="w", pady=(0, 6))

        self._build_summary_area(summary_frame)

        ttk.Label(
            input_frame,
            text="Добавить запись",
            style="Title.TLabel",
        ).pack(anchor="w", pady=(0, 6))

        self._build_input_area(input_frame)
        self.refresh_summary()

    def _configure_styles(self):
        style = ttk.Style(self.root)

        style.configure(
            "Title.TLabel",
            font=("TkDefaultFont", 15, "bold"),
        )
        style.configure(
            "Section.TLabelframe.Label",
            font=("TkDefaultFont", 10, "bold"),
        )
        style.configure(
            "Summary.Treeview",
            rowheight=21,
            font=("TkDefaultFont", 9),
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
            borderwidth=0,
        )
        style.configure(
            "Summary.Treeview.Heading",
            font=("TkDefaultFont", 9, "bold"),
            padding=(4, 3),
        )

    def _build_summary_area(self, parent):
        container = ttk.Frame(parent)
        container.pack(fill=tk.BOTH, expand=True)

        self.summary_canvas = tk.Canvas(
            container,
            highlightthickness=0,
            background="#F4F6F8",
        )
        scrollbar = ttk.Scrollbar(
            container,
            orient=tk.VERTICAL,
            command=self.summary_canvas.yview,
        )

        self.summary_canvas.configure(
            yscrollcommand=scrollbar.set,
        )

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.summary_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.summary_content = ttk.Frame(
            self.summary_canvas,
            padding=(6, 4),
        )
        self.summary_window = self.summary_canvas.create_window(
            (0, 0),
            window=self.summary_content,
            anchor="nw",
        )

        self.summary_content.bind(
            "<Configure>",
            lambda event: self.summary_canvas.configure(
                scrollregion=self.summary_canvas.bbox("all")
            ),
        )
        self.summary_canvas.bind(
            "<Configure>",
            lambda event: self.summary_canvas.itemconfigure(
                self.summary_window,
                width=event.width,
            ),
        )

        def on_mousewheel(event):
            self.summary_canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units",
            )

        self.summary_canvas.bind(
            "<Enter>",
            lambda event: self.summary_canvas.bind_all(
                "<MouseWheel>",
                on_mousewheel,
            ),
        )
        self.summary_canvas.bind(
            "<Leave>",
            lambda event: self.summary_canvas.unbind_all("<MouseWheel>"),
        )

    def _build_input_area(self, parent):
        canvas = tk.Canvas(parent, highlightthickness=0)
        scrollbar = ttk.Scrollbar(
            parent,
            orient=tk.VERTICAL,
            command=canvas.yview,
        )
        form_frame = ttk.Frame(canvas, padding=(4, 8))

        form_frame.bind(
            "<Configure>",
            lambda event: canvas.configure(
                scrollregion=canvas.bbox("all")
            ),
        )

        canvas.create_window((0, 0), window=form_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind(
            "<Enter>",
            lambda event: canvas.bind_all("<MouseWheel>", on_mousewheel),
        )
        canvas.bind(
            "<Leave>",
            lambda event: canvas.unbind_all("<MouseWheel>"),
        )

        self._build_health(form_frame)
        self._build_anki(form_frame)
        self._build_book(form_frame)
        self._build_activities(form_frame)
        self._build_food(form_frame)

    def _section(self, parent, title):
        box = ttk.LabelFrame(
            parent,
            text=title,
            padding=8,
            style="Section.TLabelframe",
        )
        box.pack(fill=tk.X, pady=6, anchor="n")
        return box

    def _make_entry_row(self, parent, labels):
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=2)

        entries = []

        for label in labels:
            cell = ttk.Frame(row)
            cell.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

            ttk.Label(cell, text=label).pack(anchor="w")
            entry = ttk.Entry(cell, width=10)
            entry.pack(fill=tk.X)
            entries.append(entry)

        return row, entries

    def _save_action(
        self,
        key,
        entries,
        integer_fields=None,
        progress_field=None,
    ):
        try:
            values = [entry.get().strip() for entry in entries]

            if any(value == "" for value in values):
                raise ValueError("Заполните все поля.")

            for index in integer_fields or []:
                value = int(values[index])

                if value < 0:
                    raise ValueError("Числа не должны быть отрицательными.")

                values[index] = value

            if progress_field is not None:
                progress = parse_progress(values[progress_field])

                if not 0 <= progress <= 1:
                    raise ValueError(
                        "Прогресс должен быть от 0% до 100%."
                    )

                values[progress_field] = f"{progress * 100:g}%"

            append_row(key, values)

            for entry in entries:
                entry.delete(0, tk.END)

            self.refresh_summary()

        except ValueError as exc:
            messagebox.showerror(
                "Некорректные данные",
                str(exc),
                parent=self.root,
            )

    def _build_health(self, parent):
        box = self._section(parent, "Давление и пульс")
        _, entries = self._make_entry_row(
            box,
            ["SYS", "DIA", "PULSE"],
        )

        command = lambda: self._save_action(
            "health",
            entries,
            integer_fields=[0, 1, 2],
        )

        ttk.Button(
            box,
            text="Сохранить",
            command=command,
        ).pack(anchor="e", pady=(5, 0))

        for entry in entries:
            entry.bind(
                "<Return>",
                lambda event: (command(), "break")[1],
            )

    def _build_anki(self, parent):
        box = self._section(parent, "Anki")
        _, entries = self._make_entry_row(
            box,
            ["Repeat", "Again", "New"],
        )

        command = lambda: self._save_action(
            "anki",
            entries,
            integer_fields=[0, 1, 2],
        )

        ttk.Button(
            box,
            text="Сохранить",
            command=command,
        ).pack(anchor="e", pady=(5, 0))

        for entry in entries:
            entry.bind(
                "<Return>",
                lambda event: (command(), "break")[1],
            )

    def _build_book(self, parent):
        box = self._section(parent, "Чтение")
        _, entries = self._make_entry_row(
            box,
            ["Progress%", "Added", "Bookmark"],
        )

        command = lambda: self._save_action(
            "book",
            entries,
            integer_fields=[1],
            progress_field=0,
        )

        ttk.Button(
            box,
            text="Сохранить",
            command=command,
        ).pack(anchor="e", pady=(5, 0))

        for entry in entries:
            entry.bind(
                "<Return>",
                lambda event: (command(), "break")[1],
            )

    def _add_activity_subject(self, subject):
        subject = subject.strip()

        if not subject or subject in self.activity_subject_names:
            return

        self.activity_subject_names.add(subject)

        row = ttk.Frame(self.activity_subjects_frame)
        row.pack(fill=tk.X, pady=2)

        ttk.Label(row, text=subject).pack(
            side=tk.LEFT,
            fill=tk.X,
            expand=True,
        )

        entry = ttk.Entry(row, width=10)
        entry.pack(side=tk.LEFT, padx=4)

        entry.bind(
            "<Return>",
            lambda event, s=subject, e=entry: (
                self.save_activity(s, e),
                "break",
            )[1],
        )

        self.activity_entries.append(entry)

    def _build_activities(self, parent):
        box = self._section(parent, "Активность")
        self.activity_subjects_frame = ttk.Frame(box)
        self.activity_subjects_frame.pack(fill=tk.X)

        activities = read_rows("activity")
        subjects = sorted(
            {
                row.get("Subject", "").strip()
                for row in activities
                if row.get("Subject", "").strip()
            }
        )

        self.activity_entries = []
        self.activity_subject_names = set()

        if subjects:
            for subject in subjects:
                self._add_activity_subject(subject)
        else:
            self.activity_placeholder = ttk.Label(
                self.activity_subjects_frame,
                text="Пока нет Subject в activity.csv",
            )
            self.activity_placeholder.pack(anchor="w")

        ttk.Label(
            box,
            text="Новый Subject",
        ).pack(anchor="w", pady=(8, 0))

        row = ttk.Frame(box)
        row.pack(fill=tk.X, pady=2)

        self.new_subject = ttk.Entry(row)
        self.new_subject.pack(
            side=tk.LEFT,
            fill=tk.X,
            expand=True,
            padx=(0, 4),
        )

        self.new_minutes = ttk.Entry(row, width=10)
        self.new_minutes.pack(side=tk.LEFT, padx=4)

        ttk.Button(
            box,
            text="Сохранить новый Subject",
            command=self.save_new_activity,
        ).pack(anchor="e", pady=(5, 0))

        self.new_minutes.bind(
            "<Return>",
            lambda event: (self.save_new_activity(), "break")[1],
        )

    def _build_food(self, parent):
        box = self._section(parent, "Питание")

        ttk.Label(box, text="Название").pack(anchor="w")
        self.food_product = ttk.Combobox(box, state="normal")
        self.food_product.pack(fill=tk.X, pady=2)

        food_all = read_rows("food")
        self.food_products = sorted(
            {
                row.get("Product", "").strip()
                for row in food_all
                if row.get("Product", "").strip()
            },
            key=str.lower,
        )
        self.food_product["values"] = self.food_products
        self._filter_after_id = None

        def open_dropdown():
            self._filter_after_id = None
            text = self.food_product.get().strip().lower()

            if text and self.food_product["values"]:
                self.food_product.event_generate("<Down>")

        def filter_products(event):
            if event.keysym in (
                "Up", "Down", "Left", "Right",
                "Return", "Escape", "Tab",
            ):
                return

            if self._filter_after_id is not None:
                self.root.after_cancel(self._filter_after_id)
                self._filter_after_id = None

            text = self.food_product.get().strip().lower()

            if not text:
                self.food_product["values"] = self.food_products
                return

            matches = [
                product
                for product in self.food_products
                if product.lower().startswith(text)
            ]
            self.food_product["values"] = matches

            if matches:
                self._filter_after_id = self.root.after(
                    1000,
                    open_dropdown,
                )

        def select_product(event=None):
            product = self.food_product.get().strip().lower()
            matches = [
                row
                for row in read_rows("food")
                if row.get("Product", "").strip().lower() == product
            ]

            if not matches:
                return

            last = matches[-1]

            try:
                count = number(last.get("Count", 1))
            except (ValueError, TypeError):
                count = 1

            for field, entry in self.food_entries.items():
                entry.delete(0, tk.END)
                value = last.get(field, "")

                if field in (
                    "Protein", "Fat", "Carbohydrates", "Fiber", "Calories",
                ):
                    try:
                        if count > 0:
                            value = fmt_num(number(value) / count)
                    except (ValueError, TypeError):
                        value = "0"

                entry.insert(0, str(value))

        self.food_product.bind("<KeyRelease>", filter_products)
        self.food_product.bind("<<ComboboxSelected>>", select_product)
        self.food_product.bind(
            "<Return>",
            lambda event: (self.save_food(), "break")[1],
        )

        self.food_entries = {}

        fields = [
            ("Count", "Кол-во", "1"),
            ("Weight", "Вес", "100"),
            ("Protein", "Белки", "0"),
            ("Fat", "Жиры", "0"),
            ("Carbohydrates", "Углеводы", "0"),
            ("Fiber", "Клетчатка", "0"),
            ("Calories", "Ккал", ""),
        ]

        for field, label, default in fields:
            row = ttk.Frame(box)
            row.pack(fill=tk.X, pady=2)

            ttk.Label(row, text=label, width=15).pack(side=tk.LEFT)
            entry = ttk.Entry(row)
            entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

            if default:
                entry.insert(0, default)

            self.food_entries[field] = entry
            entry.bind(
                "<Return>",
                lambda event: (self.save_food(), "break")[1],
            )

        ttk.Button(
            box,
            text="Сохранить",
            command=self.save_food,
        ).pack(anchor="e", pady=(5, 0))

    def save_food(self):
        product = self.food_product.get().strip()

        try:
            if not product:
                raise ValueError("Введите название продукта.")

            values = {}

            for field, entry in self.food_entries.items():
                raw = entry.get().strip().replace(",", ".")

                if field == "Calories" and not raw:
                    raise ValueError("Поле Ккал обязательно для заполнения.")

                if not raw:
                    raw = "0"

                value = float(raw)

                if value < 0:
                    raise ValueError("Числа не должны быть отрицательными.")

                values[field] = value

            if values["Count"] <= 0:
                raise ValueError("Количество должно быть больше нуля.")

            count = values["Count"]

            append_row(
                "food",
                [
                    product,
                    count,
                    values["Weight"],
                    values["Protein"] * count,
                    values["Fat"] * count,
                    values["Carbohydrates"] * count,
                    values["Fiber"] * count,
                    values["Calories"] * count,
                ],
            )

            if product not in self.food_products:
                self.food_products.append(product)
                self.food_products.sort(key=str.lower)
                self.food_product["values"] = self.food_products

            self.food_product.set("")

            for entry in self.food_entries.values():
                entry.delete(0, tk.END)

            self.food_entries["Count"].insert(0, "1")
            self.food_entries["Weight"].insert(0, "100")

            self.refresh_summary()

        except ValueError as exc:
            messagebox.showerror(
                "Некорректные данные",
                str(exc),
                parent=self.root,
            )

    def save_activity(self, subject, entry):
        try:
            raw_minutes = entry.get().strip()

            if not raw_minutes:
                raise ValueError("Введите количество минут.")

            minutes = int(raw_minutes)

            if minutes < 0:
                raise ValueError("Минуты не могут быть отрицательными.")

            append_row("activity", [subject, minutes])
            entry.delete(0, tk.END)
            self.refresh_summary()

        except ValueError as exc:
            messagebox.showerror(
                "Некорректные данные",
                str(exc),
                parent=self.root,
            )

    def save_new_activity(self):
        subject = self.new_subject.get().strip()

        try:
            raw_minutes = self.new_minutes.get().strip()

            if not subject:
                raise ValueError("Введите название Subject.")

            if not raw_minutes:
                raise ValueError("Введите количество минут.")

            minutes = int(raw_minutes)

            if minutes < 0:
                raise ValueError("Минуты не могут быть отрицательными.")

            append_row("activity", [subject, minutes])

            self.new_subject.delete(0, tk.END)
            self.new_minutes.delete(0, tk.END)

            if hasattr(self, "activity_placeholder"):
                self.activity_placeholder.destroy()
                del self.activity_placeholder

            self._add_activity_subject(subject)
            self.refresh_summary()

        except ValueError as exc:
            messagebox.showerror(
                "Некорректные данные",
                str(exc),
                parent=self.root,
            )

    def _clear_summary(self):
        for child in self.summary_content.winfo_children():
            child.destroy()

    def _section_title(self, parent, text):
        ttk.Label(
            parent,
            text=text,
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w", pady=(8, 3))

    def _copy_to_clipboard(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(str(text))
        self.root.update_idletasks()

    def _copy_tree_cell(self, table):
        target = getattr(table, "_copy_target", None)

        if not target:
            return

        item_id, column_id = target

        if not table.exists(item_id):
            return

        values = table.item(item_id, "values")
        columns = list(table["columns"])

        try:
            index = columns.index(column_id)
        except ValueError:
            return

        if index < len(values):
            self._copy_to_clipboard(values[index])

    def _copy_tree_row(self, table):
        target = getattr(table, "_copy_target", None)

        if target:
            item_id = target[0]
        else:
            selected = table.selection()
            item_id = selected[0] if selected else None

        if item_id and table.exists(item_id):
            values = table.item(item_id, "values")
            self._copy_to_clipboard("\t".join(str(value) for value in values))

    def _attach_copy_handlers(self, table):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(
            label="Копировать ячейку",
            command=lambda: self._copy_tree_cell(table),
        )
        menu.add_command(
            label="Копировать строку",
            command=lambda: self._copy_tree_row(table),
        )

        def remember_cell(event):
            item_id = table.identify_row(event.y)
            column_id = table.identify_column(event.x)

            if item_id and column_id and column_id != "#0":
                columns = list(table["columns"])
                try:
                    column_index = int(column_id[1:]) - 1
                    actual_column = columns[column_index]
                    table._copy_target = (item_id, actual_column)
                except (ValueError, IndexError):
                    table._copy_target = None
            else:
                table._copy_target = None

        def show_menu(event):
            remember_cell(event)
            menu.tk_popup(event.x_root, event.y_root)
            return "break"

        table.bind("<ButtonRelease-1>", remember_cell, add="+")
        table.bind("<Button-3>", show_menu)

        table.bind(
            "<Control-c>",
            lambda event: (
                self._copy_tree_cell(table),
                "break",
            )[1],
        )
        table.bind(
            "<Control-C>",
            lambda event: (
                self._copy_tree_cell(table),
                "break",
            )[1],
        )
        table.bind(
            "<Control-Insert>",
            lambda event: (
                self._copy_tree_cell(table),
                "break",
            )[1],
        )

    def _make_table(
        self,
        parent,
        columns,
        rows,
        *,
        height=None,
        group_headers=None,
        side=tk.TOP,
        show_headings=True,
    ):
        """
        Создаёт таблицу Treeview фиксированной ширины.
        columns: [(id, заголовок, ширина_в_px, выравнивание), ...]
        rows: список values или пар (values, tag).
        """
        total_width = sum(column[2] for column in columns)
        column_ids = [column[0] for column in columns]

        table_frame = ttk.Frame(parent)
        table_frame.pack(side=side, anchor="nw", fill=tk.NONE, pady=(0, 4))

        if group_headers:
            group_frame = tk.Frame(
                table_frame,
                width=total_width,
                height=21,
                background="#F4F6F8",
                highlightthickness=0,
            )
            group_frame.pack(anchor="w", fill=tk.NONE)
            group_frame.pack_propagate(False)

            for title, start_column, span in group_headers:
                x = sum(
                    columns[index][2]
                    for index in range(start_column)
                )
                width = sum(
                    columns[index][2]
                    for index in range(start_column, start_column + span)
                )

                label = tk.Label(
                    group_frame,
                    text=title,
                    font=("TkDefaultFont", 9, "bold"),
                    background="#F4F6F8",
                    foreground="#263238",
                    anchor="center",
                )
                label.place(x=x, y=0, width=width, height=21)

        table = ttk.Treeview(
            table_frame,
            columns=column_ids,
            show="headings" if show_headings else "",
            height=height or max(1, min(len(rows), 8)),
            style="Summary.Treeview",
        )

        for column_id, heading, width, anchor in columns:
            table.heading(column_id, text=heading)
            table.column(
                column_id,
                width=width,
                minwidth=width,
                anchor=anchor,
                stretch=False,
            )

        table.tag_configure("odd", background="#F1F5F9", foreground="#1F2937")
        table.tag_configure("even", background="#FFFFFF", foreground="#1F2937")
        table.tag_configure("bad", background="#FDECEC", foreground="#B42318")
        table.tag_configure(
            "low_activity",
            background="#FDECEC",
            foreground="#B42318",
        )
        table.tag_configure(
            "highlight",
            background="#E8F1FF",
            foreground="#174EA6",
            font=("TkDefaultFont", 9, "bold"),
        )

        for index, item in enumerate(rows):
            if (
                isinstance(item, tuple)
                and len(item) == 2
                and isinstance(item[0], (list, tuple))
            ):
                values, special_tag = item
            else:
                values, special_tag = item, None

            default_tag = "odd" if index % 2 else "even"
            tags = (special_tag,) if special_tag else (default_tag,)

            table.insert(
                "",
                tk.END,
                values=values,
                tags=tags,
            )

        table.pack(anchor="w", fill=tk.NONE)
        self._attach_copy_handlers(table)
        return table

    def _append_section(self, heading, text):
        self._section_title(self.summary_content, heading)

        ttk.Label(
            self.summary_content,
            text=text,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(0, 4))

    def refresh_summary(self):
        self._clear_summary()

        ttk.Label(
            self.summary_content,
            text=f"Обновлено: {datetime.now().strftime(DT_FORMAT)}",
            foreground="#5B6573",
        ).pack(anchor="w", pady=(0, 2))

        today = date.today()

        # 1. Питание за сегодня.
        self._section_title(
            self.summary_content,
            "1. Питание — сегодня",
        )

        food_all = read_rows("food")
        food_today = [
            row for row in food_all
            if row["_dt"].date() == today
        ]
        food_yesterday = [
            row for row in food_all
            if row["_dt"].date() == today - timedelta(days=1)
        ]

        def food_total(rows, field):
            total = 0.0

            for row in rows:
                try:
                    total += number(row.get(field, 0))
                except (ValueError, TypeError):
                    pass

            return total

        calories = food_total(food_today, "Calories")
        protein = food_total(food_today, "Protein")
        fat = food_total(food_today, "Fat")
        carbs = food_total(food_today, "Carbohydrates")
        fiber = food_total(food_today, "Fiber")

        protein_share = (
            protein * KCAL_PER_PROTEIN / calories
            if calories > 0 else 0
        )
        fat_share = (
            fat * KCAL_PER_FAT / calories
            if calories > 0 else 0
        )
        carbs_share = (
            carbs * KCAL_PER_CARBS / calories
            if calories > 0 else 0
        )
        fiber_norm = calories / 1000 * FIBER_G_PER_1000_KCAL

        if food_yesterday:
            yesterday_calories = food_total(food_yesterday, "Calories")
            difference = calories - yesterday_calories
            comparison = (
                f"Вчера: {fmt_num(yesterday_calories)} ккал; "
                f"разница {difference:+.2f} ккал"
            )
        else:
            comparison = "Вчера записей нет"

        protein_ok = PROTEIN_SHARE_MIN <= protein_share <= PROTEIN_SHARE_MAX
        fat_ok = FAT_SHARE_MIN <= fat_share <= FAT_SHARE_MAX
        carbs_ok = CARBS_SHARE_MIN <= carbs_share <= CARBS_SHARE_MAX

        protein_kcal = protein * KCAL_PER_PROTEIN
        fat_kcal = fat * KCAL_PER_FAT
        carbs_kcal = carbs * KCAL_PER_CARBS

        food_rows = [
            (["Калории", f"{fmt_num(calories)} ккал"], "even"),
            (
                ["Белки", f"{protein:.1f} г. {fmt_num(protein_kcal)} ккал — {protein_share * 100:.0f}%"],
                "odd" if protein_ok else "bad",
            ),
            (
                ["Жиры", f"{fat:.1f} г. {fmt_num(fat_kcal)} ккал — {fat_share * 100:.0f}%"],
                "even" if fat_ok else "bad",
            ),
            (
                ["Углеводы", f"{carbs:.1f} г. {fmt_num(carbs_kcal)} ккал — {carbs_share * 100:.0f}%"],
                "odd" if carbs_ok else "bad",
            ),
            (
                [
                    "Клетчатка",
                    f"{fmt_num(fiber)} г; ориентир {fmt_num(fiber_norm)} г",
                ],
                "bad" if fiber < fiber_norm else "even",
            ),
            (["Сравнение", comparison], "odd"),
        ]

        food_row = ttk.Frame(self.summary_content)
        food_row.pack(anchor="w", fill=tk.X)

        food_columns = [
            ("metric", "Показатель", 125, tk.W),
            ("value", "Значение", 270, tk.W),
        ]

        self._make_table(
            food_row,
            food_columns,
            food_rows,
            height=6,
            side=tk.LEFT,
            show_headings=False,
        )

        eaten_frame = ttk.LabelFrame(
            food_row,
            text="Съедено сегодня",
            padding=5,
        )
        eaten_frame.pack(
            side=tk.LEFT,
            anchor="nw",
            padx=(10, 0),
        )

        eaten_list = tk.Listbox(
            eaten_frame,
            width=27,
            height=6,
            font=("TkDefaultFont", 9),
            relief=tk.FLAT,
            highlightthickness=0,
            background="#FFFFFF",
            activestyle="dotbox",
        )
        eaten_list.pack(anchor="nw")

        if food_today:
            for row in food_today:
                product = row.get("Product", "").strip() or "—"

                try:
                    count = number(row.get("Count", 1))
                    serving_weight = number(row.get("Weight", 0))
                    eaten_weight = count * serving_weight
                    line = f"{product} — {fmt_num(eaten_weight)} г"
                except (ValueError, TypeError):
                    line = product

                eaten_list.insert(tk.END, line)
        else:
            eaten_list.insert(tk.END, "Записей нет")

        # 2. Давление и пульс за последние три дня.
        self._section_title(
            self.summary_content,
            "2. Давление и пульс — последние 3 дня / Статистика за 30 дней",
        )

        health_all = read_rows("health")
        recent_days = [
            today - timedelta(days=2),
            today - timedelta(days=1),
            today,
        ]

        def health_daily_value(day, period, field):
            values = []

            for row in health_all:
                dt = row["_dt"]

                if dt.date() != day:
                    continue

                is_morning = 5 <= dt.hour < 12

                if period == "Утро" and not is_morning:
                    continue
                if period == "Вечер" and is_morning:
                    continue

                try:
                    values.append(float(row[field]))
                except (ValueError, TypeError, KeyError):
                    pass

            return statistics.mean(values) if values else None

        def display(value):
            return fmt_num(value) if value is not None else "—"

        health_rows = []

        for day in recent_days:
            values = [day.strftime("%d.%m.%Y")]

            for period in ("Утро", "Вечер"):
                for field in ("SYS", "DIA", "PULSE"):
                    values.append(
                        display(health_daily_value(day, period, field))
                    )

            health_rows.append(values)

        month_start = today - timedelta(days=29)

        health_rows.append((["", "", "", "", "", "", ""], "separator"))
        
        for label, stat_func in (
            ("Медиана", statistics.median),
            ("Максимум", max),
            ("Минимум", min),
        ):
            values = [label]

            for period in ("Утро", "Вечер"):
                for field in ("SYS", "DIA", "PULSE"):
                    measurements = []

                    for row in health_all:
                        dt = row["_dt"]

                        if not month_start <= dt.date() <= today:
                            continue

                        is_morning = 5 <= dt.hour < 12

                        if period == "Утро" and not is_morning:
                            continue
                        if period == "Вечер" and is_morning:
                            continue

                        try:
                            measurements.append(float(row[field]))
                        except (ValueError, TypeError, KeyError):
                            pass

                    values.append(
                        display(stat_func(measurements))
                        if measurements else "—"
                    )

            health_rows.append(values)

        health_columns = [
            ("day", "День", 100, tk.CENTER),
            ("msys", "SYS", 68, tk.CENTER),
            ("mdia", "DIA", 68, tk.CENTER),
            ("mpulse", "Пульс", 72, tk.CENTER),
            ("esys", "SYS", 68, tk.CENTER),
            ("edia", "DIA", 68, tk.CENTER),
            ("epulse", "Пульс", 72, tk.CENTER),
        ]

        self._make_table(
            self.summary_content,
            health_columns,
            health_rows,
            height=7,
            group_headers=[
                ("Утро", 1, 3),
                ("Вечер", 4, 3),
            ],
        )

        # 3. Активности: всего и за последнюю неделю.
        self._section_title(
            self.summary_content,
            "3. Активность",
        )

        activity_all = read_rows("activity")
        activity_week = [
            row for row in activity_all
            if in_last_days(row["_dt"], 7)
        ]

        def activity_totals(rows):
            totals = defaultdict(int)

            for row in rows:
                try:
                    totals[row["Subject"].strip()] += int(row["Minutes"])
                except (ValueError, KeyError, TypeError):
                    pass

            return totals

        total_activity = activity_totals(activity_all)
        week_activity = activity_totals(activity_week)
        subjects = sorted(set(total_activity) | set(week_activity))

        def minute_text(minutes):
            return f"{minutes} мин ({fmt_num(minutes / 60)} ч)"

        activity_rows = []

        for subject in subjects:
            week_minutes = week_activity.get(subject, 0)
            tag = (
                "low_activity"
                if week_minutes < MIN_ACTIVITY_HOURS_PER_WEEK * 60
                else None
            )
            activity_rows.append(
                (
                    [
                        subject,
                        minute_text(total_activity.get(subject, 0)),
                        minute_text(week_minutes),
                    ],
                    tag,
                )
            )

        if not activity_rows:
            activity_rows = [["Нет записей", "—", "—"]]

        self._make_table(
            self.summary_content,
            [
                ("subject", "Активность", 170, tk.W),
                ("total", "Всего минут (часов)", 145, tk.CENTER),
                ("week", "За последнюю неделю", 155, tk.CENTER),
            ],
            activity_rows,
            height=max(1, min(len(activity_rows), 8)),
        )


        # 4. Anki.
        self._section_title(self.summary_content, "4. Anki")

        anki_all = read_rows("anki")
        anki_recent = [
            row for row in anki_all
            if in_last_days(row["_dt"], 5)
        ]

        def anki_totals(rows):
            totals = {"Repeat": 0, "Again": 0, "New": 0}

            for row in rows:
                try:
                    for field in totals:
                        totals[field] += int(row[field])
                except (ValueError, KeyError, TypeError):
                    pass

            return totals

        anki_total = anki_totals(anki_all)
        anki_five_days = anki_totals(anki_recent)

        def error_rate(totals):
            repeat = totals["Repeat"]
            if repeat == 0:
                return "н/д"
            return f"{fmt_num(totals['Again'] / repeat * 100)}%"

        anki_rows = [
            [
                "Повторено карточек (Repeat)",
                anki_total["Repeat"],
                anki_five_days["Repeat"],
            ],
            [
                "Ошибки (Again)",
                anki_total["Again"],
                anki_five_days["Again"],
            ],
            [
                "Новые карточки (New)",
                anki_total["New"],
                anki_five_days["New"],
            ],
            [
                "Ошибки / повторения",
                error_rate(anki_total),
                error_rate(anki_five_days),
            ],
        ]

        self._make_table(
            self.summary_content,
            [
                ("metric", "Показатель", 220, tk.W),
                ("total", "Всего", 85, tk.CENTER),
                ("recent", "Последние 5 дней", 130, tk.CENTER),
            ],
            anki_rows,
            height=4,
        )

        # 5. Чтение. Bookmark находится последней строкой.
        self._section_title(self.summary_content, "5. Чтение")

        book_all = read_rows("book")
        book_recent = [
            row for row in book_all
            if in_last_days(row["_dt"], 5)
        ]

        reading_rows = []

        if len(book_recent) >= 2:
            try:
                progress_start = parse_progress(
                    book_recent[0]["Progress%"]
                )
                progress_end = parse_progress(
                    book_recent[-1]["Progress%"]
                )
                added = sum(
                    int(row.get("Added", 0))
                    for row in book_recent
                )

                reading_rows.extend(
                    [
                        [
                            "Записей за последние 5 дней",
                            str(len(book_recent)),
                        ],
                        [
                            "Прогресс",
                            (
                                f"{progress_start * 100:g}% → "
                                f"{progress_end * 100:g}% "
                                f"({(progress_end - progress_start) * 100:+.2f} п.п.)"
                            ),
                        ],
                        ["Добавлено за период", str(added)],
                    ]
                )
            except (ValueError, TypeError, KeyError):
                reading_rows.append(
                    ["Данные чтения", "Не удалось разобрать"]
                )
        else:
            reading_rows.append(
                [
                    "Записей за последние 5 дней",
                    "Недостаточно данных",
                ]
            )

        prediction = "Предсказание: н/д."
        last_five = book_all[-5:]

        if len(last_five) >= 2:
            try:
                progress_start = parse_progress(
                    last_five[0]["Progress%"]
                )
                progress_end = parse_progress(
                    last_five[-1]["Progress%"]
                )
                start_date = last_five[0]["_dt"].date()
                elapsed = (today - start_date).days

                if progress_end < progress_start:
                    prediction = (
                        "Предсказание не строится: "
                        "вероятно, начата новая книга."
                    )
                elif elapsed <= 0:
                    prediction = (
                        "Предсказание появится после накопления "
                        "данных за несколько дней."
                    )
                else:
                    speed = (progress_end - progress_start) / elapsed

                    if speed <= 0:
                        prediction = (
                            "Предсказание невозможно: "
                            "прогресс не увеличивался."
                        )
                    else:
                        days_left = max(
                            0,
                            int((1 - progress_end) / speed + 0.5),
                        )
                        finish_date = today + timedelta(days=days_left)
                        prediction = (
                            f"Будет дочитано через {days_left} дней, "
                            f"{fmt_date(finish_date)}"
                        )
            except (
                ValueError,
                TypeError,
                KeyError,
                OverflowError,
            ):
                prediction = (
                    "Предсказание невозможно: "
                    "проверьте значения Progress%."
                )

        reading_rows.append(["Предсказание", prediction])

        bookmark = (
            book_all[-1].get("Bookmark", "").strip()
            if book_all else ""
        )
        reading_rows.append(
            ["Последний bookmark", bookmark or "—"]
        )

        self._make_table(
            self.summary_content,
            [
                ("metric", "Показатель", 220, tk.W),
                ("value", "Значение", 390, tk.W),
            ],
            [
                (
                    row,
                    "highlight" if index == len(reading_rows) - 1 else None,
                )
                for index, row in enumerate(reading_rows)
            ],
            height=max(1, min(len(reading_rows), 8)),
        )


def main():
    root = tk.Tk()
    TrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()