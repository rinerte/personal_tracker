#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV tracker: health, Anki, reading progress and activities.
Run: python tracker.py
Requires only Python standard library (Tkinter is usually included).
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

# Калорийность одного грамма вещества
KCAL_PER_PROTEIN = 4.0
KCAL_PER_FAT = 9.0
KCAL_PER_CARBS = 4.0
KCAL_PER_FIBER = 2.0

# Допустимые доли калорийности от БЖУ
PROTEIN_SHARE_MIN = 0.15
PROTEIN_SHARE_MAX = 0.25

FAT_SHARE_MIN = 0.25
FAT_SHARE_MAX = 0.30

CARBS_SHARE_MIN = 0.45
CARBS_SHARE_MAX = 0.55

# Норма клетчатки на 1000 ккал
FIBER_G_PER_1000_KCAL = 14.0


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
                row["_dt"] = datetime.strptime(row["DateTime"].strip(), DT_FORMAT)
                result.append(row)
            except (ValueError, KeyError, TypeError, AttributeError):
                # Ignore malformed rows rather than preventing the app from opening.
                continue
    result.sort(key=lambda r: r["_dt"])
    return result


def append_row(key, values):
    ensure_files()
    with FILES[key].open("a", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerow([datetime.now().strftime(DT_FORMAT), *values])


def number(value):
    return float(str(value).strip().replace(",", "."))


def parse_progress(value):
    s = str(value).strip().replace(",", ".")
    if s.endswith("%"):
        s = s[:-1].strip()
    return float(s) / 100.0


def fmt_num(value):
    if value is None:
        return "—"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def fmt_date(d):
    months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    return f"{d.day} {months[d.month - 1]} {d.year} года"


def in_last_days(dt, days):
    today = date.today()
    return today - timedelta(days=days - 1) <= dt.date() <= today


def describe_stats(values):
    if not values:
        return "н/д"
    modes = statistics.multimode(values)
    mode_text = ", ".join(fmt_num(x) for x in modes) if len(modes) < len(values) else "нет"
    return (
        f"среднее {fmt_num(statistics.mean(values))} | "
        f"медиана {fmt_num(statistics.median(values))} | "
        f"мода {mode_text} | максимум {fmt_num(max(values))} | "
        f"минимум {fmt_num(min(values))}"
    )


class TrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Личный трекер")
        width, height = 1400, 1000
        x = (self.root.winfo_screenwidth() - width) // 2
        y = (self.root.winfo_screenheight() - height) // 2
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(900, 600)
        
        ensure_files()
        
        outer = ttk.Panedwindow(root, orient=tk.HORIZONTAL)
        outer.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        summary_frame = ttk.Frame(outer, padding=8)
        input_frame = ttk.Frame(outer, padding=8)
        outer.add(summary_frame, weight=3)
        outer.add(input_frame, weight=2)

        ttk.Label(summary_frame, text="Сводка", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        self.summary_text = tk.Text(summary_frame, wrap=tk.WORD, font=("TkDefaultFont", 10),
                                    padx=8, pady=8, state=tk.NORMAL)

       

        self.summary_text.tag_configure("low_activity", foreground="#D32F2F")
        self.summary_text.tag_configure("nutrition_bad",foreground="#D32F2F",)
        self.summary_text.tag_configure(
            "bookmark_highlight",
            font=("TkDefaultFont", 14, "bold"),
            foreground="#1565C0",
        )
        summary_scroll = ttk.Scrollbar(summary_frame, orient=tk.VERTICAL, command=self.summary_text.yview)
        self.summary_text.configure(yscrollcommand=summary_scroll.set)
        summary_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.summary_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(input_frame, text="Добавить запись", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        canvas = tk.Canvas(input_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(input_frame, orient=tk.VERTICAL, command=canvas.yview)
        form_frame = ttk.Frame(canvas, padding=(4, 8))
        form_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=form_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        self._build_health(form_frame)
        self._build_anki(form_frame)
        self._build_book(form_frame)
        self._build_activities(form_frame)
        self._build_food(form_frame)
        self.refresh_summary()

    def section(self, parent, title):
        box = ttk.LabelFrame(parent, text=title, padding=8)
        box.pack(fill=tk.X, pady=6, anchor="n")
        return box

    def make_entry_row(self, parent, labels):
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=2)
        entries = []
        for label in labels:
            cell = ttk.Frame(row)
            cell.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
            ttk.Label(cell, text=label).pack(anchor="w")
            ent = ttk.Entry(cell, width=10)
            ent.pack(fill=tk.X)
            entries.append(ent)
        return row, entries

    def save_action(self, key, entries, integer_fields=None, progress_field=None):
        try:
            vals = [e.get().strip() for e in entries]
            if any(v == "" for v in vals):
                raise ValueError("Заполните все поля.")
            for i in (integer_fields or []):
                n = int(vals[i])
                if n < 0:
                    raise ValueError("Числа не должны быть отрицательными.")
                vals[i] = n
            if progress_field is not None:
                p = parse_progress(vals[progress_field])
                if not 0 <= p <= 1:
                    raise ValueError("Прогресс должен быть от 0% до 100%.")
                vals[progress_field] = f"{p * 100:g}%"
            append_row(key, vals)
            self.root.destroy()
        except ValueError as exc:
            messagebox.showerror("Некорректные данные", str(exc), parent=self.root)

    def _build_health(self, parent):
        box = self.section(parent, "Давление и пульс")
        _, entries = self.make_entry_row(box, ["SYS", "DIA", "PULSE"])
        ttk.Button(box, text="Сохранить", command=lambda: self.save_action(
            "health", entries, integer_fields=[0, 1, 2])).pack(anchor="e", pady=(5, 0))

    def _build_anki(self, parent):
        box = self.section(parent, "Anki")
        _, entries = self.make_entry_row(box, ["Repeat", "Again", "New"])
        ttk.Button(box, text="Сохранить", command=lambda: self.save_action(
            "anki", entries, integer_fields=[0, 1, 2])).pack(anchor="e", pady=(5, 0))

    def _build_book(self, parent):
        box = self.section(parent, "Чтение")
        _, entries = self.make_entry_row(box, ["Progress%", "Added", "Bookmark"])
        ttk.Button(box, text="Сохранить", command=lambda: self.save_action(
            "book", entries, integer_fields=[1], progress_field=0)).pack(anchor="e", pady=(5, 0))

    def _build_activities(self, parent):
        box = self.section(parent, "Активность")
        activities = read_rows("activity")
        subjects = sorted({r.get("Subject", "").strip() for r in activities if r.get("Subject", "").strip()})
        self.activity_entries = []
        if subjects:
            for subject in subjects:
                row = ttk.Frame(box)
                row.pack(fill=tk.X, pady=2)
                ttk.Label(row, text=subject).pack(side=tk.LEFT, fill=tk.X, expand=True)
                entry = ttk.Entry(row, width=10)
                entry.pack(side=tk.LEFT, padx=4)
                entry.bind("<Return>", lambda event, s=subject, e=entry: self.save_activity(s, e))
                self.activity_entries.append(entry)
        else:
            ttk.Label(box, text="Пока нет Subject в activity.csv").pack(anchor="w")
        ttk.Label(box, text="Новый Subject").pack(anchor="w", pady=(8, 0))
        row = ttk.Frame(box)
        row.pack(fill=tk.X, pady=2)
        self.new_subject = ttk.Entry(row)
        self.new_subject.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.new_minutes = ttk.Entry(row, width=10)
        self.new_minutes.pack(side=tk.LEFT, padx=4)
        ttk.Button(box, text="Сохранить новый Subject", command=self.save_new_activity).pack(anchor="e", pady=(5, 0))
        self.new_minutes.bind("<Return>", lambda e: self.save_new_activity())

    def _build_food(self, parent):
        box = self.section(parent, "Питание")

        # Название продукта
        ttk.Label(box, text="Название").pack(anchor="w")

        self.food_product = ttk.Combobox(box, state="normal")
        self.food_product.pack(fill=tk.X, pady=2)

        # Получаем уникальные названия продуктов
        food_all = read_rows("food")
        self.food_products = sorted({
            r.get("Product", "").strip()
            for r in food_all
            if r.get("Product", "").strip()
        }, key=str.lower)

        self.food_product["values"] = self.food_products

        self._filter_after_id = None

        def open_dropdown():
            self._filter_after_id = None
            text = self.food_product.get().strip().lower()
            if text and self.food_product["values"]:
                self.food_product.event_generate("<Down>")

        def filter_products(event):
            # Не обрабатываем клавиши навигации
            if event.keysym in (
                "Up", "Down", "Left", "Right",
                "Return", "Escape", "Tab"
            ):
                return

            # Отменяем предыдущий таймер, если ввод продолжается
            if self._filter_after_id is not None:
                self.root.after_cancel(self._filter_after_id)
                self._filter_after_id = None

            text = self.food_product.get().strip().lower()

            if not text:
                self.food_product["values"] = self.food_products
                return
            
            matches = [
                p for p in self.food_products
                if p.lower().startswith(text)
            ]

            self.food_product["values"] = matches

            if matches:
                self._filter_after_id = self.root.after(1000, open_dropdown)

        def select_product(event=None):
            product = self.food_product.get().strip().lower()

            # Ищем последнюю запись выбранного продукта
            matches = [
                r for r in read_rows("food")
                if r.get("Product", "").strip().lower() == product
            ]

            if not matches:
                return

            last = matches[-1]

            # Количество, указанное в последней записи
            try:
                count = number(last.get("Count", 1))
            except (ValueError, TypeError):
                count = 1

            # Подставляем значения в поля
            for field, entry in self.food_entries.items():
                entry.delete(0, tk.END)

                value = last.get(field, "")

                # В CSV питательные вещества и калории хранятся
                # с учетом количества порций.
                # При автозаполнении возвращаем значения одной порции.
                if field in (
                    "Protein",
                    "Fat",
                    "Carbohydrates",
                    "Fiber",
                    "Calories",
                ):
                    try:
                        if count > 0:
                            value = fmt_num(number(value) / count)
                    except (ValueError, TypeError):
                        value = "0"

                entry.insert(0, str(value))

        self.food_product.bind("<KeyRelease>", filter_products)
        self.food_product.bind("<<ComboboxSelected>>", select_product)

        # Остальные поля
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

                # Калории обязательны
                if field == "Calories" and not raw:
                    raise ValueError("Поле Ккал обязательно для заполнения.")

                # Остальные пустые поля считаем нулевыми
                if not raw:
                    raw = "0"

                value = float(raw)

                if value < 0:
                    raise ValueError("Числа не должны быть отрицательными.")

                values[field] = value

            # Количество должно быть больше нуля
            if values["Count"] <= 0:
                raise ValueError("Количество должно быть больше нуля.")

            # Умножаем пищевую ценность на количество порций
            count = values["Count"]

            protein = values["Protein"] * count
            fat = values["Fat"] * count
            carbs = values["Carbohydrates"] * count
            fiber = values["Fiber"] * count
            calories = values["Calories"] * count

            # Сохраняем фактически съеденные значения
            append_row(
                "food",
                [
                    product,
                    count,
                    values["Weight"],
                    protein,
                    fat,
                    carbs,
                    fiber,
                    calories,
                ],
            )

            self.root.destroy()

        except ValueError as exc:
            messagebox.showerror(
                "Некорректные данные",
                str(exc),
                parent=self.root,
            )

    def save_activity(self, subject, entry):
        try:
            minutes = int(entry.get().strip())
            if minutes < 0:
                raise ValueError("Минуты не могут быть отрицательными.")
            append_row("activity", [subject, minutes])
            self.root.destroy()
        except ValueError as exc:
            messagebox.showerror("Некорректные данные", str(exc), parent=self.root)

    def save_new_activity(self):
        subject = self.new_subject.get().strip()
        try:
            minutes = int(self.new_minutes.get().strip())
            if not subject:
                raise ValueError("Введите название Subject.")
            if minutes < 0:
                raise ValueError("Минуты не могут быть отрицательными.")
            append_row("activity", [subject, minutes])
            self.root.destroy()
        except ValueError as exc:
            messagebox.showerror("Некорректные данные", str(exc), parent=self.root)
       

    def _append_text(self, text, tag=None):
        if tag:
            self.summary_text.insert(tk.END, text, tag)
        else:
            self.summary_text.insert(tk.END, text)

    def _append_section(self, heading, body_items=None):
        self._append_text(f"\n{heading}\n{'─' * min(len(heading), 45)}\n")
        if isinstance(body_items, str):
            self._append_text(body_items + "\n")
        elif isinstance(body_items, list):
            for text, tag in body_items:
                self._append_text(text + "\n", tag)

    def refresh_summary(self):
        self.summary_text.configure(state=tk.NORMAL)
        self.summary_text.delete("1.0", tk.END)

        self._append_text(f"Обновлено: {datetime.now().strftime(DT_FORMAT)}\n")
                # 0. Питание — сегодня и сравнение со вчера

        food_all = read_rows("food")

        today = date.today()
        yesterday = today - timedelta(days=1)

        food_today = [
            r for r in food_all
            if r["_dt"].date() == today
        ]

        food_yesterday = [
            r for r in food_all
            if r["_dt"].date() == yesterday
        ]

        def food_total(rows, field):
            total = 0.0

            for r in rows:
                try:
                    total += number(r.get(field, 0))
                except (ValueError, TypeError):
                    continue

            return total

        # Суммарные показатели за сегодня
        calories = food_total(food_today, "Calories")
        protein = food_total(food_today, "Protein")
        fat = food_total(food_today, "Fat")
        carbs = food_total(food_today, "Carbohydrates")
        fiber = food_total(food_today, "Fiber")

        # Калорийность каждого макронутриента
        protein_kcal = protein * KCAL_PER_PROTEIN
        fat_kcal = fat * KCAL_PER_FAT
        carbs_kcal = carbs * KCAL_PER_CARBS
        fiber_kcal = fiber * KCAL_PER_FIBER

        # Доли от общей калорийности
        if calories > 0:
            protein_share = protein_kcal / calories
            fat_share = fat_kcal / calories
            carbs_share = carbs_kcal / calories
        else:
            protein_share = 0
            fat_share = 0
            carbs_share = 0

        # Проверка норм БЖУ
        protein_bad = not (
            PROTEIN_SHARE_MIN <= protein_share <= PROTEIN_SHARE_MAX
        )

        fat_bad = not (
            FAT_SHARE_MIN <= fat_share <= FAT_SHARE_MAX
        )

        carbs_bad = not (
            CARBS_SHARE_MIN <= carbs_share <= CARBS_SHARE_MAX
        )

        # Норма клетчатки рассчитывается от калорийности
        fiber_norm = (
            calories / 1000 * FIBER_G_PER_1000_KCAL
        )

        fiber_bad = fiber < fiber_norm

        # Формируем строки сводки
        food_lines = [
            (f"За сегодня всего: {fmt_num(calories)} ккал", None),

            (
                f"Белки: {fmt_num(protein)} г. "
                f"{fmt_num(protein_kcal)} ккал - "
                f"{protein_share * 100:.0f}%",
                "nutrition_bad" if protein_bad else None,
            ),

            (
                f"Жиры: {fmt_num(fat)} г. "
                f"{fmt_num(fat_kcal)} ккал - "
                f"{fat_share * 100:.0f}%",
                "nutrition_bad" if fat_bad else None,
            ),

            (
                f"Углеводы: {fmt_num(carbs)} г. "
                f"{fmt_num(carbs_kcal)} ккал - "
                f"{carbs_share * 100:.0f}%",
                "nutrition_bad" if carbs_bad else None,
            ),

            (
                f"Клетчатка: {fmt_num(fiber)} г. "
                f"(норма: {fmt_num(fiber_norm)} г.)",
                "nutrition_bad" if fiber_bad else None,
            ),
        ]

        # Сравнение с предыдущим днём
        if food_yesterday:
            yesterday_calories = food_total(
                food_yesterday,
                "Calories",
            )

            difference = calories - yesterday_calories

            if difference > 0:
                comparison = (
                    f"Вчера: {fmt_num(yesterday_calories)} ккал. "
                    f"Сегодня больше на {fmt_num(difference)} ккал."
                )
            elif difference < 0:
                comparison = (
                    f"Вчера: {fmt_num(yesterday_calories)} ккал. "
                    f"Сегодня меньше на {fmt_num(abs(difference))} ккал."
                )
            else:
                comparison = (
                    f"Вчера: {fmt_num(yesterday_calories)} ккал. "
                    "Калорийность одинаковая."
                )

        else:
            comparison = "Вчера записей нет."

        food_lines.append((comparison, None))

        self._append_section(
            "0. Питание — сегодня",
            food_lines,
        )
        # 1. Давление и пульс — последние 10 дней
        health_all = read_rows("health")
        health = [r for r in health_all if in_last_days(r["_dt"], 10)]
        self._append_section(
            "1. Давление и пульс — последние 10 дней"
        )
        for period, predicate in [
            ("Утро", lambda d: 5 <= d.hour < 12),
            ("Вечер", lambda d: d.hour >= 12 or d.hour < 5),
        ]:
            subset = [r for r in health if predicate(r["_dt"])]
            self._append_text(f"{period} (записей: {len(subset)}):\n")
            for field, label in [("SYS", "SYS"), ("DIA", "DIA"), ("PULSE", "Пульс")]:
                vals = []
                for r in subset:
                    try:
                        vals.append(float(r[field]))
                    except (ValueError, TypeError, KeyError):
                        pass
                self._append_text(f"  {label}: {describe_stats(vals)}\n")

        # 2. Raw Health data
        recent_health = [r for r in health_all if in_last_days(r["_dt"], 2)]
        raw_health_body = "\n".join(
            f"{r['_dt'].strftime('%Y-%m-%d %H:%M')} - {r.get('SYS', '?')}/{r.get('DIA', '?')}  {r.get('PULSE', '?')}"
            for r in reversed(recent_health)
        ) or "Нет записей."
        self._append_section("2. Raw Health data", raw_health_body)


        # 3. Активность — последние 7 дней
        activity_all = read_rows("activity")
        activity_week = [r for r in activity_all if in_last_days(r["_dt"], 7)]
        totals_week = defaultdict(int)
        for r in activity_week:
            try:
                totals_week[r["Subject"].strip()] += int(r["Minutes"])
            except (ValueError, KeyError, TypeError):
                continue

        if totals_week:
            week_items = []
            for s, m in sorted(totals_week.items()):
                hours_str = fmt_num(m / 60)
                tag = "low_activity" if m < 315 else None
                week_items.append((f"{s} — {m} мин. ({hours_str} ч.)", tag))
            self._append_section("3. Активность — последние 7 дней", week_items)
        else:
            self._append_section("3. Активность — последние 7 дней", "Нет записей.")

        # 4. Активность — Всего
        totals_all = defaultdict(int)
        for r in activity_all:
            try:
                totals_all[r["Subject"].strip()] += int(r["Minutes"])
            except (ValueError, KeyError, TypeError):
                continue

        if totals_all:
            all_act_lines = [
                f"{s} — {m} мин. ({fmt_num(m / 60)} ч.)"
                for s, m in sorted(totals_all.items())
            ]
            self._append_section("4. Активность — Всего", "\n".join(all_act_lines))
        else:
            self._append_section("4. Активность — Всего", "Нет записей.")

        # 5. Anki — последние 5 дней
        anki_all = read_rows("anki")
        anki_recent = [r for r in anki_all if in_last_days(r["_dt"], 5)]
        repeat_recent = again_recent = new_recent = 0
        for r in anki_recent:
            try:
                repeat_recent += int(r["Repeat"])
                again_recent += int(r["Again"])
                new_recent += int(r["New"])
            except (ValueError, KeyError, TypeError):
                continue
        error_pct_recent = (again_recent / repeat_recent * 100) if repeat_recent else None
        anki_recent_body = (
            f"Повторено карточек (Repeat): {repeat_recent}\n"
            f"Ошибки (Again / Repeat): {fmt_num(error_pct_recent)}%"
            if error_pct_recent is not None else
            f"Повторено карточек (Repeat): {repeat_recent}\nПроцент ошибок: н/д (Repeat = 0)"
        )
        self._append_section("5. Anki — последние 5 дней", anki_recent_body)

        # 6. Anki — Всего
        repeat_all = again_all = new_all = 0
        for r in anki_all:
            try:
                repeat_all += int(r["Repeat"])
                again_all += int(r["Again"])
                new_all += int(r["New"])
            except (ValueError, KeyError, TypeError):
                continue
        error_pct_all = (again_all / repeat_all * 100) if repeat_all else None
        err_all_str = f"{fmt_num(error_pct_all)}%" if error_pct_all is not None else "н/д (Repeat = 0)"
        anki_all_body = (
            f"Повторено карточек (Repeat): {repeat_all}\n"
            f"Ошибок (Again): {again_all}\n"
            f"Новых карточек (New): {new_all}\n"
            f"Процент ошибок (Again / Repeat): {err_all_str}"
        )
        self._append_section("6. Anki — Всего", anki_all_body)

        # 7. Новые слова Anki — последние 5 дней
        self._append_section("7. Новые слова Anki — последние 5 дней", f"Добавлено: {new_recent}")

        # 8. Последний Bookmark
        book_all = read_rows("book")
        last_bookmark = book_all[-1].get("Bookmark", "—") if book_all else "—"
        self._append_section("8. Последний Bookmark", [(last_bookmark, "bookmark_highlight")])

        # 9. Чтение — последние 5 дней
        book_recent = [r for r in book_all if in_last_days(r["_dt"], 5)]
        if len(book_recent) >= 2:
            try:
                p_start = parse_progress(book_recent[0]["Progress%"])
                p_end = parse_progress(book_recent[-1]["Progress%"])
                added = sum(int(r.get("Added", 0)) for r in book_recent)
                reading_lines = [
                    f"Записей: {len(book_recent)}",
                    f"Прогресс: {p_start * 100:g}% → {p_end * 100:g}% "
                    f"(изменение {(p_end - p_start) * 100:+.2f} п.п.)",
                    f"Добавлено за период: {added}",
                ]
            except (ValueError, TypeError, KeyError):
                reading_lines = ["Не удалось разобрать данные чтения."]
        else:
            reading_lines = ["Недостаточно записей (нужно минимум две)."]

        prediction = "Предсказание: н/д."
        last_five = book_all[-5:]
        if len(last_five) >= 2:
            try:
                p_start = parse_progress(last_five[0]["Progress%"])
                p_end = parse_progress(last_five[-1]["Progress%"])
                d_start = last_five[0]["_dt"].date()
                d_end = date.today()
                elapsed = (d_end - d_start).days
                if p_end < p_start:
                    prediction = "Предсказание не строится: вероятно, начата новая книга."
                elif elapsed <= 0:
                    prediction = "Предсказание появится после накопления данных за несколько дней."
                else:
                    speed = (p_end - p_start) / elapsed
                    if speed <= 0:
                        prediction = "Предсказание невозможно: прогресс не увеличивался."
                    else:
                        days_left = max(0, int((1 - p_end) / speed + 0.5))
                        finish_date = date.today() + timedelta(days=days_left)
                        prediction = f"Книга будет дочитана через {days_left} дней, {fmt_date(finish_date)}"
            except (ValueError, TypeError, KeyError, OverflowError):
                prediction = "Предсказание невозможно: проверьте значения Progress%."

        self._append_section("9. Чтение — последние 5 дней", "\n".join(reading_lines) + "\n" + prediction)

        self.summary_text.configure(state=tk.NORMAL)



def main():
    root = tk.Tk()
    TrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
