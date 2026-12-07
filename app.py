import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, timedelta

# -------------------- SETTINGS --------------------
LOAN_DAYS = 14
FINE_PER_DAY = 2
MAX_BOOKS = 3
MAX_RENEWALS = 2
RENEWAL_DAYS = 7

# In-memory storage: records reset when the application closes.
data = {
    "books": [],
    "members": [],
    "issues": [],
    "next": {"book": 1, "member": 1, "issue": 1},
}

DEFAULT_CATEGORIES = [
    "General", "Fiction", "Science", "Technology",
    "History", "Biography", "Children"
]


# -------------------- DATA / BUSINESS LOGIC --------------------
def new_id(kind):
    value = data["next"][kind]
    data["next"][kind] += 1
    return value


def get_book(book_id):
    return next((b for b in data["books"] if b["id"] == book_id), None)


def get_member(member_id):
    return next((m for m in data["members"] if m["id"] == member_id), None)


def book_title(book_id):
    book = get_book(book_id)
    return book["title"] if book else "(deleted)"


def member_name(member_id):
    member = get_member(member_id)
    return member["name"] if member else "(deleted)"


def is_active(issue):
    return issue["return_date"] is None


def days_late(issue):
    due_date = date.fromisoformat(issue["due_date"])
    return max(0, (date.today() - due_date).days)


def issued_count(book_id):
    return sum(
        1 for issue in data["issues"]
        if issue["book_id"] == book_id and is_active(issue)
    )


def available(book):
    return book["copies"] - issued_count(book["id"])


def held_by(member_id):
    return [
        issue for issue in data["issues"]
        if issue["member_id"] == member_id and is_active(issue)
    ]


def issue_status(issue):
    if not is_active(issue):
        return "Returned"
    return "Overdue" if days_late(issue) > 0 else "Issued"


# -------------------- COMMON UI HELPERS --------------------
def sort_by(tree, column, reverse):
    items = [(tree.set(item, column), item) for item in tree.get_children("")]
    try:
        items.sort(key=lambda pair: float(pair[0]), reverse=reverse)
    except (ValueError, TypeError):
        items.sort(key=lambda pair: pair[0].lower(), reverse=reverse)

    for index, (_, item) in enumerate(items):
        tree.move(item, "", index)

    tree.heading(
        column,
        command=lambda: sort_by(tree, column, not reverse)
    )


def make_tree(parent, columns, widths, height=12):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, pady=6)

    tree = ttk.Treeview(
        frame, columns=columns, show="headings", height=height
    )
    scrollbar = ttk.Scrollbar(
        frame, orient="vertical", command=tree.yview
    )
    tree.configure(yscrollcommand=scrollbar.set)

    for column, width in zip(columns, widths):
        tree.heading(
            column,
            text=column,
            command=lambda c=column: sort_by(tree, c, False)
        )
        tree.column(column, width=width, anchor="w")

    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    tree.tag_configure("late", foreground="#c0392b")
    tree.tag_configure("done", foreground="#7f8c8d")
    return tree


def add_field(parent, label_text, variable, row, column,
              width=22, values=None, state=None):
    ttk.Label(parent, text=label_text).grid(
        row=row, column=column * 2,
        sticky="e", padx=4, pady=4
    )

    if values is not None:
        widget = ttk.Combobox(
            parent,
            textvariable=variable,
            values=values,
            width=width - 2,
            state=state or "normal"
        )
    else:
        widget = ttk.Entry(parent, textvariable=variable, width=width)

    widget.grid(
        row=row, column=column * 2 + 1,
        sticky="w", padx=(0, 12), pady=4
    )
    return widget


def commit(message=""):
    refresh_all()
    status_var.set(message or "Ready")


# -------------------- BOOKS --------------------
def all_categories():
    categories = set(DEFAULT_CATEGORIES)
    categories.update(book["category"] for book in data["books"])
    return sorted(categories)


def read_book_form():
    title = book_vars["title"].get().strip()
    author = book_vars["author"].get().strip()
    category = book_vars["category"].get().strip() or "General"
    copies_text = book_vars["copies"].get().strip()

    if not title or not author:
        messagebox.showerror("Invalid input", "Title and author are required.")
        return None

    if not copies_text.isdigit() or int(copies_text) < 1:
        messagebox.showerror("Invalid input", "Copies must be a whole number of 1 or more.")
        return None

    return title, author, category, int(copies_text)


def clear_book_form():
    for variable in book_vars.values():
        variable.set("")
    if "tree_books" in globals():
        tree_books.selection_remove(tree_books.selection())


def add_book():
    values = read_book_form()
    if values is None:
        return

    title, author, category, copies = values
    duplicate = any(
        book["title"].casefold() == title.casefold()
        and book["author"].casefold() == author.casefold()
        for book in data["books"]
    )
    if duplicate:
        messagebox.showerror(
            "Duplicate book",
            "This book already exists. Select it and update its copies instead."
        )
        return

    data["books"].append({
        "id": new_id("book"),
        "title": title,
        "author": author,
        "category": category,
        "copies": copies,
    })
    clear_book_form()
    commit(f"Book added: {title}")


def update_book():
    selection = tree_books.selection()
    if not selection:
        messagebox.showinfo("Select a book", "Select a book from the table first.")
        return

    values = read_book_form()
    if values is None:
        return

    book = get_book(int(selection[0]))
    if book is None:
        return

    title, author, category, copies = values
    current_issued = issued_count(book["id"])

    if copies < current_issued:
        messagebox.showerror(
            "Invalid copies",
            f"{current_issued} copy/copies are currently issued. "
            "Total copies cannot be lower than that."
        )
        return

    duplicate = any(
        other["id"] != book["id"]
        and other["title"].casefold() == title.casefold()
        and other["author"].casefold() == author.casefold()
        for other in data["books"]
    )
    if duplicate:
        messagebox.showerror("Duplicate book", "Another record has this title and author.")
        return

    book.update(
        title=title, author=author,
        category=category, copies=copies
    )
    commit(f"Book updated: {title}")


def delete_book():
    selection = tree_books.selection()
    if not selection:
        messagebox.showinfo("Select a book", "Select a book from the table first.")
        return

    book = get_book(int(selection[0]))
    if book is None:
        return

    if issued_count(book["id"]):
        messagebox.showerror(
            "Cannot delete",
            "This book currently has issued copies. Return them first."
        )
        return

    if messagebox.askyesno("Confirm deletion", f"Delete '{book['title']}'?"):
        data["books"].remove(book)
        clear_book_form()
        commit("Book deleted")


def on_book_select(_event=None):
    selection = tree_books.selection()
    if not selection:
        return

    book = get_book(int(selection[0]))
    if book:
        book_vars["title"].set(book["title"])
        book_vars["author"].set(book["author"])
        book_vars["category"].set(book["category"])
        book_vars["copies"].set(str(book["copies"]))


def refresh_books(*_args):
    tree_books.delete(*tree_books.get_children())
    search_text = book_search_var.get().strip().casefold()
    selected_category = book_category_filter.get()

    for book in data["books"]:
        if search_text and (
            search_text not in book["title"].casefold()
            and search_text not in book["author"].casefold()
        ):
            continue

        if selected_category != "All" and book["category"] != selected_category:
            continue

        tree_books.insert(
            "", "end", iid=str(book["id"]),
            values=(
                book["id"], book["title"], book["author"],
                book["category"], book["copies"], available(book)
            )
        )

    category_filter_box["values"] = ["All"] + all_categories()
    category_form_box["values"] = all_categories()


# -------------------- MEMBERS --------------------
def read_member_form():
    name = member_vars["name"].get().strip()
    phone = member_vars["phone"].get().strip()
    email = member_vars["email"].get().strip()

    if not name:
        messagebox.showerror("Invalid input", "Member name is required.")
        return None

    if not (phone.isdigit() and 7 <= len(phone) <= 15):
        messagebox.showerror("Invalid input", "Phone must contain 7 to 15 digits.")
        return None

    if email and ("@" not in email or "." not in email.split("@")[-1]):
        messagebox.showerror("Invalid input", "Enter a valid email or leave it empty.")
        return None

    return name, phone, email


def clear_member_form():
    for variable in member_vars.values():
        variable.set("")
    if "tree_members" in globals():
        tree_members.selection_remove(tree_members.selection())


def add_member():
    values = read_member_form()
    if values is None:
        return

    name, phone, email = values
    data["members"].append({
        "id": new_id("member"),
        "name": name,
        "phone": phone,
        "email": email,
        "joined": str(date.today()),
    })
    clear_member_form()
    commit(f"Member added: {name}")


def update_member():
    selection = tree_members.selection()
    if not selection:
        messagebox.showinfo("Select a member", "Select a member from the table first.")
        return

    values = read_member_form()
    if values is None:
        return

    member = get_member(int(selection[0]))
    if member is None:
        return

    member["name"], member["phone"], member["email"] = values
    commit(f"Member updated: {member['name']}")


def delete_member():
    selection = tree_members.selection()
    if not selection:
        messagebox.showinfo("Select a member", "Select a member from the table first.")
        return

    member = get_member(int(selection[0]))
    if member is None:
        return

    if held_by(member["id"]):
        messagebox.showerror(
            "Cannot delete",
            "This member still has books to return."
        )
        return

    if messagebox.askyesno("Confirm deletion", f"Delete member '{member['name']}'?"):
        data["members"].remove(member)
        clear_member_form()
        commit("Member deleted")


def on_member_select(_event=None):
    selection = tree_members.selection()
    if not selection:
        return

    member = get_member(int(selection[0]))
    if member:
        member_vars["name"].set(member["name"])
        member_vars["phone"].set(member["phone"])
        member_vars["email"].set(member["email"])


def refresh_members(*_args):
    tree_members.delete(*tree_members.get_children())
    search_text = member_search_var.get().strip().casefold()

    for member in data["members"]:
        if search_text and (
            search_text not in member["name"].casefold()
            and search_text not in member["phone"]
        ):
            continue

        tree_members.insert(
            "", "end", iid=str(member["id"]),
            values=(
                member["id"], member["name"], member["phone"],
                member["email"], member["joined"], len(held_by(member["id"]))
            )
        )


# -------------------- ISSUE / RETURN / RENEW --------------------
member_map = {}
book_map = {}


def refresh_issue_tab():
    member_map.clear()
    book_map.clear()

    for member in data["members"]:
        member_map[f'{member["id"]} - {member["name"]}'] = member["id"]

    for book in data["books"]:
        count_available = available(book)
        if count_available > 0:
            book_map[
                f'{book["id"]} - {book["title"]} ({count_available} available)'
            ] = book["id"]

    member_box["values"] = list(member_map.keys())
    book_box["values"] = list(book_map.keys())
    issue_member_var.set("")
    issue_book_var.set("")

    tree_issues.delete(*tree_issues.get_children())
    for issue in data["issues"]:
        if not is_active(issue):
            continue

        late_days = days_late(issue)
        tree_issues.insert(
            "", "end", iid=str(issue["id"]),
            values=(
                issue["id"], book_title(issue["book_id"]),
                member_name(issue["member_id"]), issue["issue_date"],
                issue["due_date"],
                f"Overdue {late_days}d" if late_days else "On time",
                late_days * FINE_PER_DAY, issue["renewals"]
            ),
            tags=("late",) if late_days else ()
        )


def do_issue():
    member_choice = issue_member_var.get()
    book_choice = issue_book_var.get()

    if not member_choice or not book_choice:
        messagebox.showerror("Missing selection", "Choose both a member and a book.")
        return

    member_id = member_map.get(member_choice)
    book_id = book_map.get(book_choice)

    if member_id is None or book_id is None:
        messagebox.showerror("Invalid selection", "Choose the member and book from the lists.")
        return

    loan_text = loan_days_var.get().strip()
    if not loan_text.isdigit() or not (1 <= int(loan_text) <= 60):
        messagebox.showerror("Invalid loan period", "Loan days must be between 1 and 60.")
        return

    member_loans = held_by(member_id)

    if len(member_loans) >= MAX_BOOKS:
        messagebox.showerror(
            "Limit reached",
            f"{member_name(member_id)} already holds {MAX_BOOKS} books."
        )
        return

    if any(days_late(issue) > 0 for issue in member_loans):
        messagebox.showerror(
            "Issue blocked",
            "This member has overdue books. Return them first."
        )
        return

    if any(issue["book_id"] == book_id for issue in member_loans):
        messagebox.showerror(
            "Duplicate issue",
            "This member already has a copy of this book."
        )
        return

    due_date = date.today() + timedelta(days=int(loan_text))
    data["issues"].append({
        "id": new_id("issue"),
        "book_id": book_id,
        "member_id": member_id,
        "issue_date": str(date.today()),
        "due_date": str(due_date),
        "return_date": None,
        "fine": 0,
        "renewals": 0,
    })
    commit(f"Issued '{book_title(book_id)}' to {member_name(member_id)}; due {due_date}")


def selected_issue():
    selection = tree_issues.selection()
    if not selection:
        messagebox.showinfo("Select an issue", "Select an issued book from the table first.")
        return None

    issue_id = int(selection[0])
    return next(
        (issue for issue in data["issues"] if issue["id"] == issue_id and is_active(issue)),
        None
    )


def do_return():
    issue = selected_issue()
    if issue is None:
        return

    late_days = days_late(issue)
    fine = late_days * FINE_PER_DAY
    issue["return_date"] = str(date.today())
    issue["fine"] = fine

    message = f"'{book_title(issue['book_id'])}' returned."
    if fine:
        message += f"\n\nLate by {late_days} day(s).\nFine to collect: Rs. {fine}"

    messagebox.showinfo("Book returned", message)
    commit(f"Book returned; fine Rs. {fine}" if fine else "Book returned")


def do_renew():
    issue = selected_issue()
    if issue is None:
        return

    if days_late(issue) > 0:
        messagebox.showerror(
            "Cannot renew",
            "Overdue books cannot be renewed. Return the book and settle the fine."
        )
        return

    if issue["renewals"] >= MAX_RENEWALS:
        messagebox.showerror(
            "Renewal limit",
            f"Maximum of {MAX_RENEWALS} renewals reached."
        )
        return

    new_due_date = (
        date.fromisoformat(issue["due_date"])
        + timedelta(days=RENEWAL_DAYS)
    )
    issue["due_date"] = str(new_due_date)
    issue["renewals"] += 1
    commit(f"Book renewed; new due date {new_due_date}")


# -------------------- HISTORY --------------------
def refresh_history(*_args):
    tree_history.delete(*tree_history.get_children())
    search_text = history_search_var.get().strip().casefold()
    selected_status = history_status_var.get()
    total_fines = 0

    for issue in reversed(data["issues"]):
        status_text = issue_status(issue)

        if selected_status != "All" and status_text != selected_status:
            continue

        title = book_title(issue["book_id"])
        name = member_name(issue["member_id"])

        if search_text and (
            search_text not in title.casefold()
            and search_text not in name.casefold()
        ):
            continue

        fine = (
            issue["fine"]
            if not is_active(issue)
            else days_late(issue) * FINE_PER_DAY
        )
        total_fines += fine

        if status_text == "Overdue":
            tag = ("late",)
        elif status_text == "Returned":
            tag = ("done",)
        else:
            tag = ()

        tree_history.insert(
            "", "end",
            values=(
                issue["id"], title, name, issue["issue_date"],
                issue["due_date"], issue["return_date"] or "-",
                fine, status_text
            ),
            tags=tag
        )

    history_total_var.set(f"Fines in this view: Rs. {total_fines}")


# -------------------- DASHBOARD / SAMPLE DATA --------------------
def refresh_dashboard():
    active_issues = [issue for issue in data["issues"] if is_active(issue)]
    overdue_issues = [
        issue for issue in active_issues if days_late(issue) > 0
    ]

    collected = sum(
        issue["fine"] for issue in data["issues"] if not is_active(issue)
    )
    pending = sum(
        days_late(issue) * FINE_PER_DAY for issue in overdue_issues
    )

    dashboard_vars["titles"].set(len(data["books"]))
    dashboard_vars["copies"].set(
        sum(book["copies"] for book in data["books"])
    )
    dashboard_vars["available"].set(
        sum(available(book) for book in data["books"])
    )
    dashboard_vars["members"].set(len(data["members"]))
    dashboard_vars["issued"].set(len(active_issues))
    dashboard_vars["overdue"].set(len(overdue_issues))
    dashboard_vars["collected"].set(f"Rs. {collected}")
    dashboard_vars["pending"].set(f"Rs. {pending}")

    tree_overdue.delete(*tree_overdue.get_children())
    for issue in sorted(
        overdue_issues, key=days_late, reverse=True
    ):
        tree_overdue.insert(
            "", "end",
            values=(
                issue["id"], book_title(issue["book_id"]),
                member_name(issue["member_id"]), issue["due_date"],
                days_late(issue), days_late(issue) * FINE_PER_DAY
            ),
            tags=("late",)
        )


def load_sample_data():
    if data["books"] or data["members"] or data["issues"]:
        messagebox.showinfo(
            "Sample data",
            "Sample data can only be loaded into an empty library."
        )
        return

    sample_books = [
        ("Python Crash Course", "Eric Matthes", "Technology", 3),
        ("Clean Code", "Robert C. Martin", "Technology", 2),
        ("Wings of Fire", "A.P.J. Abdul Kalam", "Biography", 2),
        ("The Alchemist", "Paulo Coelho", "Fiction", 4),
        ("A Brief History of Time", "Stephen Hawking", "Science", 2),
    ]

    for title, author, category, copies in sample_books:
        data["books"].append({
            "id": new_id("book"),
            "title": title,
            "author": author,
            "category": category,
            "copies": copies,
        })

    sample_members = [
        ("Aarav Sharma", "9876543210", "aarav@example.com"),
        ("Diya Patel", "9123456780", "diya@example.com"),
    ]

    for name, phone, email in sample_members:
        data["members"].append({
            "id": new_id("member"),
            "name": name,
            "phone": phone,
            "email": email,
            "joined": str(date.today()),
        })

    commit("Sample data loaded")


def refresh_all():
    refresh_books()
    refresh_members()
    refresh_issue_tab()
    refresh_history()
    refresh_dashboard()


# ==================== MODERN DESKTOP UI ====================
# The application logic above is retained. This section replaces the plain
# notebook layout with a sidebar-based library admin dashboard.

COLORS = {
    "background": "#F3F5FA",
    "surface": "#FFFFFF",
    "sidebar": "#151B2D",
    "sidebar_hover": "#252E46",
    "sidebar_active": "#6658E8",
    "primary": "#6658E8",
    "primary_dark": "#5144CC",
    "text": "#20263A",
    "muted": "#788198",
    "border": "#E4E8F0",
    "danger": "#D94B64",
    "success": "#159B75",
    "warning": "#D99024",
    "soft_purple": "#F0EEFF",
    "soft_red": "#FFF0F2",
    "soft_green": "#EAF8F3",
}

root = tk.Tk()
root.title("Libra — Library Management System")
root.geometry("1280x800")
root.minsize(1050, 680)
root.configure(bg=COLORS["background"])

style = ttk.Style()
style.theme_use("clam")

# Global ttk styling
style.configure(
    "TFrame",
    background=COLORS["background"]
)
style.configure(
    "TLabel",
    background=COLORS["background"],
    foreground=COLORS["text"],
    font=("Segoe UI", 10)
)
style.configure(
    "TLabelframe",
    background=COLORS["surface"],
    bordercolor=COLORS["border"],
    relief="solid"
)
style.configure(
    "TLabelframe.Label",
    background=COLORS["surface"],
    foreground=COLORS["text"],
    font=("Segoe UI", 10, "bold")
)
style.configure(
    "TEntry",
    padding=8,
    fieldbackground=COLORS["surface"],
    foreground=COLORS["text"],
    bordercolor=COLORS["border"]
)
style.configure(
    "TCombobox",
    padding=7,
    fieldbackground=COLORS["surface"],
    background=COLORS["surface"],
    foreground=COLORS["text"],
    arrowcolor=COLORS["muted"]
)
style.map(
    "TCombobox",
    fieldbackground=[("readonly", COLORS["surface"])],
    foreground=[("readonly", COLORS["text"])]
)
style.configure(
    "TButton",
    font=("Segoe UI", 9, "bold"),
    padding=(12, 8),
    background="#E9EAF2",
    foreground=COLORS["text"],
    borderwidth=0
)
style.map(
    "TButton",
    background=[("active", "#DADDEC"), ("pressed", "#D1D5E5")],
    foreground=[("disabled", "#A0A6B5")]
)
style.configure(
    "Primary.TButton",
    background=COLORS["primary"],
    foreground="#FFFFFF",
    padding=(14, 9)
)
style.map(
    "Primary.TButton",
    background=[("active", COLORS["primary_dark"]), ("pressed", COLORS["primary_dark"])],
    foreground=[("active", "#FFFFFF")]
)
style.configure(
    "Danger.TButton",
    background="#FCE8EC",
    foreground=COLORS["danger"],
    padding=(12, 9)
)
style.map(
    "Danger.TButton",
    background=[("active", "#F8D5DC")]
)
style.configure(
    "Treeview",
    background=COLORS["surface"],
    fieldbackground=COLORS["surface"],
    foreground=COLORS["text"],
    rowheight=32,
    bordercolor=COLORS["border"],
    font=("Segoe UI", 9)
)
style.configure(
    "Treeview.Heading",
    background="#EEF0F6",
    foreground="#596178",
    font=("Segoe UI", 9, "bold"),
    padding=(9, 10),
    relief="flat"
)
style.map(
    "Treeview",
    background=[("selected", "#E8E5FF")],
    foreground=[("selected", COLORS["text"])]
)
style.map(
    "Treeview.Heading",
    background=[("active", "#E4E6F0")]
)
style.configure(
    "Vertical.TScrollbar",
    background="#D9DDE8",
    troughcolor="#F5F6FA",
    bordercolor="#F5F6FA",
    arrowcolor=COLORS["muted"]
)

status_var = tk.StringVar(value="Ready  •  Data is currently stored in memory")

# Main shell
shell = tk.Frame(root, bg=COLORS["background"])
shell.pack(fill="both", expand=True)

sidebar = tk.Frame(shell, bg=COLORS["sidebar"], width=225)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

main_area = tk.Frame(shell, bg=COLORS["background"])
main_area.pack(side="right", fill="both", expand=True)

# Sidebar brand
brand = tk.Frame(sidebar, bg=COLORS["sidebar"])
brand.pack(fill="x", padx=22, pady=(27, 30))

brand_icon = tk.Label(
    brand, text="L", bg=COLORS["sidebar_active"], fg="white",
    font=("Segoe UI", 17, "bold"), width=2, height=1
)
brand_icon.pack(side="left", padx=(0, 11))

brand_text = tk.Frame(brand, bg=COLORS["sidebar"])
brand_text.pack(side="left")
tk.Label(
    brand_text, text="LIBRA", bg=COLORS["sidebar"], fg="#FFFFFF",
    font=("Segoe UI", 16, "bold")
).pack(anchor="w")
tk.Label(
    brand_text, text="LIBRARY MANAGER", bg=COLORS["sidebar"],
    fg="#929BB2", font=("Segoe UI", 7, "bold")
).pack(anchor="w", pady=(1, 0))

tk.Label(
    sidebar, text="WORKSPACE", bg=COLORS["sidebar"], fg="#77819A",
    font=("Segoe UI", 8, "bold")
).pack(anchor="w", padx=24, pady=(0, 10))

page_host = tk.Frame(main_area, bg=COLORS["background"])
page_host.pack(fill="both", expand=True, padx=26, pady=(18, 8))

pages = {}
nav_buttons = {}
page_titles = {
    "dashboard": ("Overview", "A quick look at your library activity"),
    "books": ("Book collection", "Manage titles, authors, categories and copies"),
    "members": ("Members", "Manage library members and their accounts"),
    "issues": ("Circulation desk", "Issue, return and renew books"),
    "history": ("Transaction history", "Review every issue, return and fine"),
}

def make_page(name):
    frame = tk.Frame(page_host, bg=COLORS["background"])
    frame.place(relx=0, rely=0, relwidth=1, relheight=1)
    pages[name] = frame
    return frame

def show_page(name):
    pages[name].tkraise()
    for key, button in nav_buttons.items():
        active = key == name
        button.configure(
            bg=COLORS["sidebar_active"] if active else COLORS["sidebar"],
            fg="#FFFFFF" if active else "#B8C0D3",
            activebackground=COLORS["sidebar_hover"]
        )
    title, subtitle = page_titles[name]
    page_title_var.set(title)
    page_subtitle_var.set(subtitle)

def nav_button(name, label, symbol):
    button = tk.Button(
        sidebar,
        text=f"  {symbol}     {label}",
        command=lambda: show_page(name),
        anchor="w",
        bd=0,
        relief="flat",
        cursor="hand2",
        bg=COLORS["sidebar"],
        fg="#B8C0D3",
        activebackground=COLORS["sidebar_hover"],
        activeforeground="#FFFFFF",
        font=("Segoe UI", 10, "bold"),
        padx=17,
        pady=13
    )
    button.pack(fill="x", padx=12, pady=3)
    nav_buttons[name] = button

nav_button("dashboard", "Dashboard", "⌂")
nav_button("books", "Books", "▤")
nav_button("members", "Members", "♙")
nav_button("issues", "Issue / Return", "⇄")
nav_button("history", "History", "◷")

# Sidebar footer
sidebar_footer = tk.Frame(sidebar, bg="#202840")
sidebar_footer.pack(side="bottom", fill="x", padx=14, pady=16)
tk.Label(
    sidebar_footer, text="LIBRARY CONTROL PANEL",
    bg="#202840", fg="#AAB3C8",
    font=("Segoe UI", 8, "bold")
).pack(anchor="w", padx=12, pady=(12, 4))
tk.Label(
    sidebar_footer, text="Local desktop application",
    bg="#202840", fg="#7F8AA3",
    font=("Segoe UI", 8)
).pack(anchor="w", padx=12, pady=(0, 12))

# Header
header = tk.Frame(main_area, bg=COLORS["surface"], height=82,
                  highlightbackground=COLORS["border"], highlightthickness=1)
header.pack(fill="x")
header.pack_propagate(False)

header_left = tk.Frame(header, bg=COLORS["surface"])
header_left.pack(side="left", padx=28, pady=15)

page_title_var = tk.StringVar(value="Overview")
page_subtitle_var = tk.StringVar(value="A quick look at your library activity")
tk.Label(
    header_left, textvariable=page_title_var,
    bg=COLORS["surface"], fg=COLORS["text"],
    font=("Segoe UI", 17, "bold")
).pack(anchor="w")
tk.Label(
    header_left, textvariable=page_subtitle_var,
    bg=COLORS["surface"], fg=COLORS["muted"],
    font=("Segoe UI", 9)
).pack(anchor="w", pady=(2, 0))

header_right = tk.Frame(header, bg=COLORS["surface"])
header_right.pack(side="right", padx=28)
tk.Label(
    header_right, text=date.today().strftime("%A, %d %B %Y"),
    bg=COLORS["surface"], fg=COLORS["muted"],
    font=("Segoe UI", 9, "bold")
).pack()

# Footer status strip
status_bar = tk.Frame(
    main_area, bg=COLORS["surface"],
    highlightbackground=COLORS["border"], highlightthickness=1
)
status_bar.pack(fill="x", side="bottom")
tk.Label(
    status_bar, textvariable=status_var,
    bg=COLORS["surface"], fg=COLORS["muted"],
    font=("Segoe UI", 8), anchor="w", padx=18, pady=9
).pack(fill="x")

def page_heading(parent, title, subtitle=None):
    block = tk.Frame(parent, bg=COLORS["background"])
    block.pack(fill="x", pady=(3, 12))
    tk.Label(
        block, text=title, bg=COLORS["background"],
        fg=COLORS["text"], font=("Segoe UI", 14, "bold")
    ).pack(anchor="w")
    if subtitle:
        tk.Label(
            block, text=subtitle, bg=COLORS["background"],
            fg=COLORS["muted"], font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))
    return block

def white_panel(parent, title=None):
    panel = tk.Frame(
        parent, bg=COLORS["surface"],
        highlightbackground=COLORS["border"], highlightthickness=1
    )
    panel.pack(fill="x", pady=(0, 12))
    if title:
        tk.Label(
            panel, text=title, bg=COLORS["surface"],
            fg=COLORS["text"], font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=15, pady=(13, 5))
    return panel

def create_stat_card(parent, label, variable, accent, note):
    card = tk.Frame(
        parent, bg=COLORS["surface"],
        highlightbackground=COLORS["border"], highlightthickness=1
    )
    tk.Frame(card, bg=accent, height=4).pack(fill="x")
    body = tk.Frame(card, bg=COLORS["surface"])
    body.pack(fill="both", expand=True, padx=15, pady=12)
    tk.Label(
        body, text=label.upper(), bg=COLORS["surface"],
        fg=COLORS["muted"], font=("Segoe UI", 8, "bold")
    ).pack(anchor="w")
    tk.Label(
        body, textvariable=variable, bg=COLORS["surface"],
        fg=COLORS["text"], font=("Segoe UI", 21, "bold")
    ).pack(anchor="w", pady=(4, 0))
    tk.Label(
        body, text=note, bg=COLORS["surface"],
        fg=COLORS["muted"], font=("Segoe UI", 8)
    ).pack(anchor="w", pady=(2, 0))
    return card

def add_action_buttons(parent, buttons):
    bar = tk.Frame(parent, bg=COLORS["surface"])
    bar.pack(side="right", padx=12, pady=9)
    for label, command, style_name in buttons:
        ttk.Button(
            bar, text=label, command=command, style=style_name
        ).pack(side="left", padx=3)
    return bar


# ==================== DASHBOARD PAGE ====================
tab_dashboard = make_page("dashboard")
page_heading(
    tab_dashboard, "Library at a glance",
    "Monitor your collection, members and circulation activity."
)

dashboard_vars = {
    key: tk.StringVar(value="0")
    for key in (
        "titles", "copies", "available", "members",
        "issued", "overdue", "collected", "pending"
    )
}

stats_grid = tk.Frame(tab_dashboard, bg=COLORS["background"])
stats_grid.pack(fill="x", pady=(0, 13))

dashboard_cards = [
    ("Book titles", "titles", "#6658E8", "Unique titles in catalogue"),
    ("Total copies", "copies", "#2786C7", "Physical copies registered"),
    ("Available", "available", "#159B75", "Ready to be issued"),
    ("Members", "members", "#D99024", "Registered members"),
    ("Currently issued", "issued", "#2786C7", "Active loans"),
    ("Overdue", "overdue", "#D94B64", "Past their due date"),
    ("Fines collected", "collected", "#159B75", "Paid / recorded fines"),
    ("Fines pending", "pending", "#D99024", "Current overdue amount"),
]

for index, (label, key, accent, note) in enumerate(dashboard_cards):
    card = create_stat_card(stats_grid, label, dashboard_vars[key], accent, note)
    card.grid(
        row=index // 4, column=index % 4,
        sticky="nsew", padx=5, pady=5
    )
    stats_grid.columnconfigure(index % 4, weight=1, uniform="stats")

overdue_panel = white_panel(tab_dashboard)
overdue_header = tk.Frame(overdue_panel, bg=COLORS["surface"])
overdue_header.pack(fill="x", padx=15, pady=(12, 2))
tk.Label(
    overdue_header, text="Overdue books",
    bg=COLORS["surface"], fg=COLORS["text"],
    font=("Segoe UI", 11, "bold")
).pack(side="left")
ttk.Button(
    overdue_header, text="＋  Load demo data",
    command=load_sample_data, style="Primary.TButton"
).pack(side="right")

tree_overdue = make_tree(
    overdue_panel,
    ("ID", "Book", "Member", "Due Date", "Days Late", "Fine (Rs.)"),
    (55, 280, 190, 120, 100, 100),
    height=7
)


# ==================== BOOKS PAGE ====================
tab_books = make_page("books")
page_heading(
    tab_books, "Book collection",
    "Add new titles, edit catalogue details and monitor available copies."
)

book_vars = {
    key: tk.StringVar()
    for key in ("title", "author", "category", "copies")
}

book_form = white_panel(tab_books, "Book information")
form_fields = tk.Frame(book_form, bg=COLORS["surface"])
form_fields.pack(fill="x", padx=12, pady=(0, 10))

for col in range(4):
    form_fields.columnconfigure(col, weight=1)

def modern_field(parent, label, variable, row, column, width=22, values=None):
    cell = tk.Frame(parent, bg=COLORS["surface"])
    cell.grid(row=row, column=column, sticky="ew", padx=5, pady=5)
    tk.Label(
        cell, text=label, bg=COLORS["surface"],
        fg=COLORS["muted"], font=("Segoe UI", 8, "bold")
    ).pack(anchor="w", pady=(0, 4))
    if values is None:
        widget = ttk.Entry(cell, textvariable=variable, width=width)
    else:
        widget = ttk.Combobox(
            cell, textvariable=variable, values=values, width=width,
            state="normal"
        )
    widget.pack(fill="x")
    return widget

modern_field(form_fields, "BOOK TITLE", book_vars["title"], 0, 0)
modern_field(form_fields, "AUTHOR", book_vars["author"], 0, 1)
category_form_box = modern_field(
    form_fields, "CATEGORY", book_vars["category"], 0, 2,
    values=DEFAULT_CATEGORIES
)
modern_field(form_fields, "TOTAL COPIES", book_vars["copies"], 0, 3, width=10)

book_button_row = tk.Frame(book_form, bg=COLORS["surface"])
book_button_row.pack(fill="x", padx=15, pady=(0, 13))
for label, command, style_name in (
    ("＋  Add book", add_book, "Primary.TButton"),
    ("Update selected", update_book, "TButton"),
    ("Delete selected", delete_book, "Danger.TButton"),
    ("Clear form", clear_book_form, "TButton"),
):
    ttk.Button(
        book_button_row, text=label,
        command=command, style=style_name
    ).pack(side="left", padx=(0, 7))

book_search_panel = white_panel(tab_books)
search_row = tk.Frame(book_search_panel, bg=COLORS["surface"])
search_row.pack(fill="x", padx=15, pady=12)

book_search_var = tk.StringVar()
book_category_filter = tk.StringVar(value="All")

tk.Label(
    search_row, text="SEARCH", bg=COLORS["surface"],
    fg=COLORS["muted"], font=("Segoe UI", 8, "bold")
).pack(side="left", padx=(0, 8))
ttk.Entry(
    search_row, textvariable=book_search_var, width=30
).pack(side="left")
tk.Label(
    search_row, text="CATEGORY", bg=COLORS["surface"],
    fg=COLORS["muted"], font=("Segoe UI", 8, "bold")
).pack(side="left", padx=(20, 8))
category_filter_box = ttk.Combobox(
    search_row, textvariable=book_category_filter,
    values=["All"], state="readonly", width=18
)
category_filter_box.pack(side="left")

book_table_panel = white_panel(tab_books, "Catalogue")
tree_books = make_tree(
    book_table_panel,
    ("ID", "Title", "Author", "Category", "Copies", "Available"),
    (55, 300, 200, 130, 80, 90),
    height=10
)
tree_books.bind("<<TreeviewSelect>>", on_book_select)
book_search_var.trace_add("write", refresh_books)
category_filter_box.bind("<<ComboboxSelected>>", refresh_books)


# ==================== MEMBERS PAGE ====================
tab_members = make_page("members")
page_heading(
    tab_members, "Member directory",
    "Register members and keep their contact information up to date."
)

member_vars = {
    key: tk.StringVar()
    for key in ("name", "phone", "email")
}

member_form = white_panel(tab_members, "Member information")
member_fields = tk.Frame(member_form, bg=COLORS["surface"])
member_fields.pack(fill="x", padx=12, pady=(0, 8))
for col in range(3):
    member_fields.columnconfigure(col, weight=1)

modern_field(member_fields, "FULL NAME", member_vars["name"], 0, 0)
modern_field(member_fields, "PHONE NUMBER", member_vars["phone"], 0, 1)
modern_field(member_fields, "EMAIL ADDRESS", member_vars["email"], 0, 2)

member_button_row = tk.Frame(member_form, bg=COLORS["surface"])
member_button_row.pack(fill="x", padx=15, pady=(0, 13))
for label, command, style_name in (
    ("＋  Add member", add_member, "Primary.TButton"),
    ("Update selected", update_member, "TButton"),
    ("Delete selected", delete_member, "Danger.TButton"),
    ("Clear form", clear_member_form, "TButton"),
):
    ttk.Button(
        member_button_row, text=label,
        command=command, style=style_name
    ).pack(side="left", padx=(0, 7))

member_search_panel = white_panel(tab_members)
member_search_row = tk.Frame(member_search_panel, bg=COLORS["surface"])
member_search_row.pack(fill="x", padx=15, pady=12)
member_search_var = tk.StringVar()

tk.Label(
    member_search_row, text="SEARCH MEMBERS",
    bg=COLORS["surface"], fg=COLORS["muted"],
    font=("Segoe UI", 8, "bold")
).pack(side="left", padx=(0, 10))
ttk.Entry(
    member_search_row, textvariable=member_search_var, width=34
).pack(side="left")

member_table_panel = white_panel(tab_members, "Registered members")
tree_members = make_tree(
    member_table_panel,
    ("ID", "Name", "Phone", "Email", "Joined", "Books Held"),
    (55, 190, 130, 220, 120, 100),
    height=10
)
tree_members.bind("<<TreeviewSelect>>", on_member_select)
member_search_var.trace_add("write", refresh_members)


# ==================== ISSUE / RETURN PAGE ====================
tab_issues = make_page("issues")
page_heading(
    tab_issues, "Circulation desk",
    "Issue books, process returns and renew active loans."
)

issue_member_var = tk.StringVar()
issue_book_var = tk.StringVar()
loan_days_var = tk.StringVar(value=str(LOAN_DAYS))

issue_form = white_panel(tab_issues, "New book issue")
issue_fields = tk.Frame(issue_form, bg=COLORS["surface"])
issue_fields.pack(fill="x", padx=12, pady=(0, 8))
for col in range(3):
    issue_fields.columnconfigure(col, weight=1)

modern_field(issue_fields, "SELECT MEMBER", issue_member_var, 0, 0, values=[])
member_box = issue_fields.winfo_children()[-1].winfo_children()[-1]
member_box.configure(state="readonly")

modern_field(issue_fields, "SELECT AVAILABLE BOOK", issue_book_var, 0, 1, values=[])
book_box = issue_fields.winfo_children()[-1].winfo_children()[-1]
book_box.configure(state="readonly")

modern_field(issue_fields, "LOAN PERIOD (DAYS)", loan_days_var, 0, 2)

issue_button_row = tk.Frame(issue_form, bg=COLORS["surface"])
issue_button_row.pack(fill="x", padx=15, pady=(0, 13))
ttk.Button(
    issue_button_row, text="⇄  Issue book",
    command=do_issue, style="Primary.TButton"
).pack(side="left")

active_issues_panel = white_panel(tab_issues, "Currently issued books")
tree_issues = make_tree(
    active_issues_panel,
    ("ID", "Book", "Member", "Issue Date", "Due Date",
     "Status", "Fine (Rs.)", "Renewals"),
    (50, 190, 160, 110, 110, 110, 90, 75),
    height=9
)

issue_action_row = tk.Frame(active_issues_panel, bg=COLORS["surface"])
issue_action_row.pack(fill="x", padx=13, pady=(0, 12))
ttk.Button(
    issue_action_row, text="Return selected",
    command=do_return, style="Primary.TButton"
).pack(side="left", padx=(0, 7))
ttk.Button(
    issue_action_row, text="Renew selected (+7 days)",
    command=do_renew
).pack(side="left")


# ==================== HISTORY PAGE ====================
tab_history = make_page("history")
page_heading(
    tab_history, "Transaction history",
    "Search past and active loans, returns and fine records."
)

history_filter_panel = white_panel(tab_history)
history_filter_row = tk.Frame(history_filter_panel, bg=COLORS["surface"])
history_filter_row.pack(fill="x", padx=15, pady=12)

history_search_var = tk.StringVar()
history_status_var = tk.StringVar(value="All")
history_total_var = tk.StringVar(value="Fines in this view: Rs. 0")

tk.Label(
    history_filter_row, text="SEARCH",
    bg=COLORS["surface"], fg=COLORS["muted"],
    font=("Segoe UI", 8, "bold")
).pack(side="left", padx=(0, 8))
ttk.Entry(
    history_filter_row, textvariable=history_search_var, width=28
).pack(side="left")

tk.Label(
    history_filter_row, text="STATUS",
    bg=COLORS["surface"], fg=COLORS["muted"],
    font=("Segoe UI", 8, "bold")
).pack(side="left", padx=(18, 8))
history_status_box = ttk.Combobox(
    history_filter_row,
    textvariable=history_status_var,
    values=["All", "Issued", "Overdue", "Returned"],
    state="readonly",
    width=14
)
history_status_box.pack(side="left")

tk.Label(
    history_filter_row, textvariable=history_total_var,
    bg=COLORS["surface"], fg=COLORS["primary"],
    font=("Segoe UI", 9, "bold")
).pack(side="right")

history_table_panel = white_panel(tab_history, "All transactions")
tree_history = make_tree(
    history_table_panel,
    ("ID", "Book", "Member", "Issue Date", "Due Date",
     "Return Date", "Fine (Rs.)", "Status"),
    (50, 190, 160, 110, 110, 110, 90, 100),
    height=12
)

history_search_var.trace_add("write", refresh_history)
history_status_box.bind("<<ComboboxSelected>>", refresh_history)

# Start on dashboard after every widget exists.
refresh_all()
show_page("dashboard")
root.mainloop()
