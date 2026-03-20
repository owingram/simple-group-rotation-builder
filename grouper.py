import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import random
import itertools
from collections import defaultdict
import csv

# grouping logic
def get_pairs(group):
    return list(itertools.combinations([p['Name'] for p in group], 2))

def is_group_legal(group):
    seen_exclusions = set()
    for person in group:
        exclusion_group = person['ExclusionGroup']
        if not exclusion_group:
            continue
        if exclusion_group in seen_exclusions:
            return False
        seen_exclusions.add(exclusion_group)
    return True

def validate_exclusion_feasibility(people, num_groups):
    exclusion_counts = defaultdict(int)
    for person in people:
        exclusion_group = person['ExclusionGroup']
        if exclusion_group:
            exclusion_counts[exclusion_group] += 1

    for exclusion_group, count in exclusion_counts.items():
        if count > num_groups:
            raise ValueError(
                f"Impossible constraints: exclusion group '{exclusion_group}' has {count} people but only {num_groups} groups."
            )

def build_legal_groups_backtracking(people, group_sizes):
    num_groups = len(group_sizes)
    groups = [[] for _ in range(num_groups)]
    capacities = list(group_sizes)
    exclusions_by_group = [set() for _ in range(num_groups)]

    exclusion_counts = defaultdict(int)
    for person in people:
        exclusion_group = person['ExclusionGroup']
        if exclusion_group:
            exclusion_counts[exclusion_group] += 1

    ordered_people = sorted(
        people,
        key=lambda person: (
            0 if person['ExclusionGroup'] else 1,
            -exclusion_counts.get(person['ExclusionGroup'], 0),
        ),
    )

    def backtrack(index):
        if index == len(ordered_people):
            return True

        person = ordered_people[index]
        exclusion_group = person['ExclusionGroup']
        group_order = sorted(range(num_groups), key=lambda group_idx: (-capacities[group_idx], group_idx))

        for group_idx in group_order:
            if capacities[group_idx] == 0:
                continue
            if exclusion_group and exclusion_group in exclusions_by_group[group_idx]:
                continue

            groups[group_idx].append(person)
            capacities[group_idx] -= 1
            if exclusion_group:
                exclusions_by_group[group_idx].add(exclusion_group)

            if backtrack(index + 1):
                return True

            groups[group_idx].pop()
            capacities[group_idx] += 1
            if exclusion_group:
                exclusions_by_group[group_idx].remove(exclusion_group)

        return False

    if backtrack(0):
        return groups
    return None

def score_group(group, pair_counts):
    score = 0
    
    for a, b in get_pairs(group):
        score += pair_counts[(a, b)]
    
    companies = defaultdict(int)
    for p in group:
        companies[p['Company']] += 1
    for count in companies.values():
        score += (count * (count - 1) // 2) * 10
    
    return score

def score_groups(groups, pair_counts, prioritize_first=False):
    group_scores = [score_group(group, pair_counts) for group in groups]

    if prioritize_first:
        ranked = sorted(zip(groups, group_scores), key=lambda item: item[1])
        ordered_groups = [list(group) for group, _ in ranked]
        ordered_scores = tuple(score for _, score in ranked)
        return ordered_scores, ordered_groups

    return sum(group_scores), [list(group) for group in groups]

def build_groups(people, num_groups, pair_counts, prioritize_first=False):
    best = None
    best_score = None
    
    n = len(people)
    base_size = n // num_groups
    extra = n % num_groups
    group_sizes = [base_size + (1 if i < extra else 0) for i in range(num_groups)]
    
    for _ in range(2000):
        random.shuffle(people)
        
        groups = []
        idx = 0
        for size in group_sizes:
            groups.append(people[idx:idx+size])
            idx += size

        if not all(is_group_legal(group) for group in groups):
            continue

        score, ordered_groups = score_groups(groups, pair_counts, prioritize_first)

        if best_score is None or score < best_score:
            best_score = score
            best = ordered_groups

    if best is not None:
        return best

    fallback_groups = build_legal_groups_backtracking(people, group_sizes)
    if fallback_groups is None:
        raise ValueError("No legal group arrangement exists for these exclusion constraints and group count.")

    _, ordered_fallback = score_groups(fallback_groups, pair_counts, prioritize_first)
    return ordered_fallback

def generate(people, num_groups, rounds):
    validate_exclusion_feasibility(people, num_groups)
    pair_counts = defaultdict(int)
    all_rounds = []
    prioritize_first = len(people) % num_groups != 0
    
    for _ in range(rounds):
        groups = build_groups(people.copy(), num_groups, pair_counts, prioritize_first=prioritize_first)
        
        for g in groups:
            for a, b in get_pairs(g):
                pair_counts[(a, b)] += 1
                pair_counts[(b, a)] += 1
        
        all_rounds.append(groups)
    
    return all_rounds

def format_output(all_rounds):
    out = ""
    for r, groups in enumerate(all_rounds, start=1):
        out += f"=== ROUND {r} ===\n"
        for i, g in enumerate(groups, start=1):
            names = ", ".join([p["Name"] for p in g])
            out += f"Group {i}: {names}\n"
        out += "\n"
    return out

# ui functions
rows = []

def add_row(name_val="", company_val="", exclusion_val=""):
    row_frame = ttk.Frame(table_frame)
    row_frame.pack(fill="x", pady=2)
    
    name = ttk.Entry(row_frame, width=25)
    company = ttk.Entry(row_frame, width=20)
    exclusion = ttk.Entry(row_frame, width=15)
    
    name.insert(0, name_val)
    company.insert(0, company_val)
    exclusion.insert(0, exclusion_val)
    
    name.pack(side="left", padx=5)
    company.pack(side="left", padx=5)
    exclusion.pack(side="left", padx=5)
    
    rows.append((name, company, exclusion))

def clear_rows():
    global rows
    for row in rows:
        for widget in row:
            widget.master.destroy()
    rows = []

def import_csv():
    file_path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
    if not file_path:
        return
    
    try:
        clear_rows()
        with open(file_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                add_row(
                    row.get("Name", ""),
                    row.get("Company", row.get("Department", "")),
                    row.get("ExclusionGroup", "")
                )
    except Exception as e:
        messagebox.showerror("Error", str(e))

def parse_tab_delimited_people(raw_text):
    parsed_rows = []
    lines = [line for line in raw_text.splitlines() if line.strip()]

    for index, line in enumerate(lines):
        columns = [col.strip() for col in line.split("\t")]
        if len(columns) < 2:
            raise ValueError(f"Line {index + 1} is invalid. Expected: Name<TAB>Department")

        name, department = columns[0], columns[1]
        exclusion = columns[2] if len(columns) > 2 else ""

        if index == 0:
            exclusion_header = exclusion.lower().replace("_", " ")
            if (
                name.lower() == "name"
                and department.lower() in {"department", "company"}
                and (
                    not exclusion
                    or exclusion_header in {"exclusiongroup", "exclusion group"}
                )
            ):
                continue

        if not name or not department:
            raise ValueError(f"Line {index + 1} is missing a name or department.")

        if len(columns) > 3:
            raise ValueError(
                f"Line {index + 1} has too many columns. Use Name<TAB>Department or Name<TAB>Department<TAB>ExclusionGroup."
            )

        if exclusion.lower() in {"exclusiongroup", "exclusion group"} and index == 0:
            continue

        parsed_rows.append((name, department, exclusion))

    if not parsed_rows:
        raise ValueError("No valid rows found in pasted text.")

    return parsed_rows

def import_pasted_text():
    paste_window = tk.Toplevel(root)
    paste_window.title("Paste from Excel")
    paste_window.geometry("700x400")
    paste_window.transient(root)
    paste_window.grab_set()

    ttk.Label(
        paste_window,
        text="Paste rows as Name<TAB>Department (one person per line). Optional 3rd column: ExclusionGroup.",
        wraplength=660,
    ).pack(anchor="w", padx=10, pady=(10, 5))

    paste_box = scrolledtext.ScrolledText(paste_window, height=16)
    paste_box.pack(fill="both", expand=True, padx=10, pady=5)

    button_row = ttk.Frame(paste_window)
    button_row.pack(fill="x", padx=10, pady=(0, 10))

    def on_import():
        try:
            parsed_rows = parse_tab_delimited_people(paste_box.get("1.0", tk.END))
            clear_rows()
            for name, department, exclusion in parsed_rows:
                add_row(name, department, exclusion)
            paste_window.destroy()
        except Exception as e:
            messagebox.showerror("Paste Error", str(e), parent=paste_window)

    ttk.Button(button_row, text="Import", command=on_import).pack(side="left")
    ttk.Button(button_row, text="Cancel", command=paste_window.destroy).pack(side="left", padx=5)

def remove_row():
    if rows:
        row = rows.pop()
        for widget in row:
            widget.master.destroy()

def collect_people():
    people = []
    for name, company, exclusion in rows:
        n = name.get().strip()
        c = company.get().strip()
        e = exclusion.get().strip()
        
        if n and c:
            people.append({
                "Name": n,
                "Company": c,
                "ExclusionGroup": e if e else None
            })
    return people

def run_generation():
    try:
        people = collect_people()
        num_groups = int(groups_entry.get())
        rounds = int(rounds_entry.get())
        
        if len(people) < num_groups:
            messagebox.showerror("Error", "More groups than people.")
            return
        
        result = generate(people, num_groups, rounds)
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, format_output(result))
    
    except Exception as e:
        messagebox.showerror("Error", str(e))

# main ui
root = tk.Tk()
root.title("Group Rotation Generator")
root.geometry("1000x750")

ttk.Label(root, text="Enter People").pack()

label_frame = ttk.Frame(root)
label_frame.pack(fill="x")

ttk.Label(label_frame, text="Name", width=30).pack(side="left", padx=5)
ttk.Label(label_frame, text="Company", width=25).pack(side="left", padx=5)
ttk.Label(label_frame, text="Exclusion Group", width=20).pack(side="left", padx=5)

table_frame = ttk.Frame(root)
table_frame.pack(fill="both", padx=10, pady=5)

# controls
controls = ttk.Frame(root)
controls.pack()

ttk.Button(controls, text="Add Person", command=add_row).pack(side="left", padx=5)
ttk.Button(controls, text="Remove Last", command=remove_row).pack(side="left", padx=5)
ttk.Button(controls, text="Import CSV", command=import_csv).pack(side="left", padx=5)
ttk.Button(controls, text="Paste Excel", command=import_pasted_text).pack(side="left", padx=5)

# default rows
for _ in range(10):
    add_row()

# settings
settings = ttk.Frame(root)
settings.pack(pady=10)

ttk.Label(settings, text="Groups:").grid(row=0, column=0)
groups_entry = ttk.Entry(settings, width=5)
groups_entry.insert(0, "")
groups_entry.grid(row=0, column=1)

ttk.Label(settings, text="Rounds:").grid(row=0, column=2)
rounds_entry = ttk.Entry(settings, width=5)
rounds_entry.insert(0, "")
rounds_entry.grid(row=0, column=3)

ttk.Button(settings, text="Generate", command=run_generation).grid(row=0, column=4, padx=10)

ttk.Label(root, text="Output").pack()

output_box = scrolledtext.ScrolledText(root, height=20)
output_box.pack(fill="both", padx=10, pady=5)

root.mainloop()