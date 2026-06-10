
"""
Inventory Management System
Full-featured CLI with CRUD, search/filtering, and low-stock alerts.
"""

import json
import os
import sys
from datetime import datetime

# ── File Storage ──────────────────────────────────────────────────────────────
DATA_FILE = "inventory_data.json"
DEFAULT_LOW_STOCK_THRESHOLD = 10


def load_data() -> dict:
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {"products": {}, "next_id": 1, "settings": {"low_stock_threshold": DEFAULT_LOW_STOCK_THRESHOLD}}


def save_data(data: dict) -> None:
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


# ── Display Helpers ───────────────────────────────────────────────────────────
CYAN    = "\033[96m"
GREEN   = "\033[92m"
YELLOW  = "\033[93m"
RED     = "\033[91m"
BOLD    = "\033[1m"
RESET   = "\033[0m"

def header(text: str) -> None:
    print(f"\n{BOLD}{CYAN}{'─' * 55}{RESET}")
    print(f"{BOLD}{CYAN}  {text}{RESET}")
    print(f"{BOLD}{CYAN}{'─' * 55}{RESET}")

def success(text: str) -> None:
    print(f"{GREEN}✔  {text}{RESET}")

def warn(text: str) -> None:
    print(f"{YELLOW}⚠  {text}{RESET}")

def error(text: str) -> None:
    print(f"{RED}✖  {text}{RESET}")

def input_prompt(prompt: str) -> str:
    return input(f"{BOLD}  {prompt}: {RESET}").strip()


def print_product_table(products: list, threshold: int) -> None:
    if not products:
        warn("No products found.")
        return

    col_w = [6, 20, 14, 10, 10, 12]
    headers = ["ID", "Name", "Category", "Price(₹)", "Qty", "Status"]
    sep = "  " + "  ".join("─" * w for w in col_w)

    print(f"\n  {BOLD}" + "  ".join(h.ljust(col_w[i]) for i, h in enumerate(headers)) + RESET)
    print(sep)

    for p in products:
        qty = p["quantity"]
        if qty == 0:
            status = f"{RED}OUT{RESET}"
        elif qty <= threshold:
            status = f"{YELLOW}LOW{RESET}"
        else:
            status = f"{GREEN}OK{RESET}"

        row = [
            str(p["id"]).ljust(col_w[0]),
            p["name"][:18].ljust(col_w[1]),
            p.get("category", "—")[:12].ljust(col_w[2]),
            f"{p['price']:.2f}".ljust(col_w[3]),
            str(qty).ljust(col_w[4]),
        ]
        print("  " + "  ".join(row) + "  " + status)

    print(sep)
    print(f"  Total products: {BOLD}{len(products)}{RESET}\n")


# ── CRUD Operations ───────────────────────────────────────────────────────────

def add_product(data: dict) -> None:
    header("Add New Product")
    name = input_prompt("Product name")
    if not name:
        error("Name cannot be empty.")
        return

    category = input_prompt("Category (e.g. Electronics, Food)")

    try:
        price = float(input_prompt("Price (₹)"))
        if price < 0:
            raise ValueError
    except ValueError:
        error("Invalid price.")
        return

    try:
        quantity = int(input_prompt("Initial quantity"))
        if quantity < 0:
            raise ValueError
    except ValueError:
        error("Invalid quantity.")
        return

    description = input_prompt("Description (optional)")

    pid = str(data["next_id"])
    data["products"][pid] = {
        "id": data["next_id"],
        "name": name,
        "category": category,
        "price": price,
        "quantity": quantity,
        "description": description,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
    }
    data["next_id"] += 1
    save_data(data)
    success(f"Product '{name}' added with ID {pid}.")
    _check_low_stock_single(data["products"][pid], data["settings"]["low_stock_threshold"])


def view_all(data: dict) -> None:
    header("All Products")
    products = sorted(data["products"].values(), key=lambda p: p["id"])
    print_product_table(products, data["settings"]["low_stock_threshold"])


def update_product(data: dict) -> None:
    header("Update Product")
    pid = input_prompt("Enter product ID to update")
    if pid not in data["products"]:
        error(f"Product ID {pid} not found.")
        return

    p = data["products"][pid]
    print(f"\n  Editing: {BOLD}{p['name']}{RESET} (leave blank to keep current)\n")

    name = input_prompt(f"Name [{p['name']}]") or p["name"]
    category = input_prompt(f"Category [{p.get('category','')}]") or p.get("category", "")

    price_input = input_prompt(f"Price [{p['price']}]")
    try:
        price = float(price_input) if price_input else p["price"]
        if price < 0:
            raise ValueError
    except ValueError:
        error("Invalid price — keeping original.")
        price = p["price"]

    qty_input = input_prompt(f"Quantity [{p['quantity']}]")
    try:
        quantity = int(qty_input) if qty_input else p["quantity"]
        if quantity < 0:
            raise ValueError
    except ValueError:
        error("Invalid quantity — keeping original.")
        quantity = p["quantity"]

    description = input_prompt(f"Description [{p.get('description','')}]") or p.get("description", "")

    data["products"][pid].update({
        "name": name,
        "category": category,
        "price": price,
        "quantity": quantity,
        "description": description,
        "updated_at": datetime.now().isoformat(),
    })
    save_data(data)
    success(f"Product ID {pid} updated.")
    _check_low_stock_single(data["products"][pid], data["settings"]["low_stock_threshold"])


def delete_product(data: dict) -> None:
    header("Delete Product")
    pid = input_prompt("Enter product ID to delete")
    if pid not in data["products"]:
        error(f"Product ID {pid} not found.")
        return

    name = data["products"][pid]["name"]
    confirm = input_prompt(f"Delete '{name}'? Type YES to confirm")
    if confirm == "YES":
        del data["products"][pid]
        save_data(data)
        success(f"Product '{name}' deleted.")
    else:
        warn("Deletion cancelled.")


# ── Search & Filter ───────────────────────────────────────────────────────────

def search_products(data: dict) -> None:
    header("Search & Filter Products")
    print("  Options: 1) Search by name/category  2) Filter by category  3) Filter by stock status")
    choice = input_prompt("Choice")
    products = list(data["products"].values())
    threshold = data["settings"]["low_stock_threshold"]

    if choice == "1":
        keyword = input_prompt("Search keyword").lower()
        results = [p for p in products if keyword in p["name"].lower() or keyword in p.get("category", "").lower()]
        header(f"Results for '{keyword}'")
        print_product_table(results, threshold)

    elif choice == "2":
        categories = sorted(set(p.get("category", "Uncategorized") for p in products))
        print("\n  Available categories:")
        for i, c in enumerate(categories, 1):
            print(f"    {i}. {c}")
        cat = input_prompt("Enter category name")
        results = [p for p in products if p.get("category", "").lower() == cat.lower()]
        header(f"Category: {cat}")
        print_product_table(results, threshold)

    elif choice == "3":
        print("\n  1) In stock  2) Low stock  3) Out of stock")
        status = input_prompt("Choice")
        if status == "1":
            results = [p for p in products if p["quantity"] > threshold]
        elif status == "2":
            results = [p for p in products if 0 < p["quantity"] <= threshold]
        elif status == "3":
            results = [p for p in products if p["quantity"] == 0]
        else:
            error("Invalid choice.")
            return
        labels = {"1": "In Stock", "2": "Low Stock", "3": "Out of Stock"}
        header(f"Filter: {labels[status]}")
        print_product_table(results, threshold)
    else:
        error("Invalid choice.")


# ── Low-Stock Alerts ──────────────────────────────────────────────────────────

def _check_low_stock_single(product: dict, threshold: int) -> None:
    qty = product["quantity"]
    if qty == 0:
        warn(f"ALERT: '{product['name']}' is OUT OF STOCK!")
    elif qty <= threshold:
        warn(f"ALERT: '{product['name']}' is low on stock (qty: {qty}).")


def show_low_stock_alerts(data: dict) -> None:
    header("Low-Stock Alerts")
    threshold = data["settings"]["low_stock_threshold"]
    products = list(data["products"].values())

    out_of_stock = [p for p in products if p["quantity"] == 0]
    low_stock    = [p for p in products if 0 < p["quantity"] <= threshold]

    if out_of_stock:
        print(f"\n  {RED}{BOLD}OUT OF STOCK ({len(out_of_stock)} items):{RESET}")
        print_product_table(out_of_stock, threshold)

    if low_stock:
        print(f"\n  {YELLOW}{BOLD}LOW STOCK — below {threshold} units ({len(low_stock)} items):{RESET}")
        print_product_table(low_stock, threshold)

    if not out_of_stock and not low_stock:
        success("All products are sufficiently stocked.")

    print(f"  Current low-stock threshold: {BOLD}{threshold} units{RESET}")
    change = input_prompt("Change threshold? (enter new number or press Enter to skip)")
    if change:
        try:
            new_t = int(change)
            if new_t < 1:
                raise ValueError
            data["settings"]["low_stock_threshold"] = new_t
            save_data(data)
            success(f"Threshold updated to {new_t}.")
        except ValueError:
            error("Invalid number — threshold unchanged.")


# ── Summary Report ────────────────────────────────────────────────────────────

def summary_report(data: dict) -> None:
    header("Inventory Summary Report")
    products = list(data["products"].values())
    threshold = data["settings"]["low_stock_threshold"]

    if not products:
        warn("No products in inventory.")
        return

    total_items   = len(products)
    total_qty     = sum(p["quantity"] for p in products)
    total_value   = sum(p["quantity"] * p["price"] for p in products)
    out_of_stock  = sum(1 for p in products if p["quantity"] == 0)
    low_stock_ct  = sum(1 for p in products if 0 < p["quantity"] <= threshold)
    categories    = set(p.get("category", "") for p in products)

    print(f"""
  {'Total products:':<30} {BOLD}{total_items}{RESET}
  {'Total units in stock:':<30} {BOLD}{total_qty}{RESET}
  {'Total inventory value:':<30} {BOLD}₹{total_value:,.2f}{RESET}
  {'Categories:':<30} {BOLD}{len(categories)}{RESET}
  {'Out of stock:':<30} {RED}{BOLD}{out_of_stock}{RESET}
  {'Low stock (≤ {threshold} units):':<30} {YELLOW}{BOLD}{low_stock_ct}{RESET}
""")

    # Top 5 by value
    top5 = sorted(products, key=lambda p: p["quantity"] * p["price"], reverse=True)[:5]
    print(f"  {BOLD}Top 5 Products by Value:{RESET}")
    print_product_table(top5, threshold)


# ── Main Menu ─────────────────────────────────────────────────────────────────

MENU = """
  {bold}INVENTORY MANAGER{reset}
  ─────────────────────────────────────
  1  Add product
  2  View all products
  3  Update product
  4  Delete product
  5  Search & filter
  6  Low-stock alerts
  7  Summary report
  0  Exit
  ─────────────────────────────────────
""".format(bold=BOLD, reset=RESET)


def main():
    data = load_data()
    # Show alerts on startup
    threshold = data["settings"]["low_stock_threshold"]
    alerts = [p for p in data["products"].values() if p["quantity"] <= threshold]
    if alerts:
        print(f"\n{YELLOW}⚠  {len(alerts)} product(s) need attention (low/out of stock).{RESET}")

    while True:
        print(MENU)
        choice = input_prompt("Select option").strip()
        if choice == "1":
            add_product(data)
        elif choice == "2":
            view_all(data)
        elif choice == "3":
            update_product(data)
        elif choice == "4":
            delete_product(data)
        elif choice == "5":
            search_products(data)
        elif choice == "6":
            show_low_stock_alerts(data)
        elif choice == "7":
            summary_report(data)
        elif choice == "0":
            print(f"\n{GREEN}Goodbye!{RESET}\n")
            sys.exit(0)
        else:
            error("Invalid option. Please choose 0–7.")


if __name__ == "__main__":
    main()