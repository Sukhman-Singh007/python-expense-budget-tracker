import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from database import initialize_database
from expenses import add_expense, get_expense, list_expenses, update_expense, delete_expense, filtered_expenses
from budget import set_budget, monthly_summary, category_summary, budget_status, normalize_month


def money(value):
    return f"${value:,.2f}"


def read_amount(prompt, default=None):
    while True:
        try:
            value = input(prompt).strip()
            if not value:
                # Editing keeps the existing amount; adding has no
                # default, so an empty answer keeps prompting.
                if default is not None:
                    return default
                raise ValueError
            value = float(value)
            if not math.isfinite(value) or value <= 0:
                raise ValueError
            # Round decimally, not on the binary float: round(2.675, 2)
            # is 2.67 because 2.675 is stored as 2.67499..., so the
            # tracker used to record a cent less than the user typed.
            # Check the ROUNDED value: 0.001 passes the "> 0" check
            # above but rounds to $0.00, which add_expense then
            # rejected only after the user had already typed the
            # category, description and date. Re-prompt instead.
            rounded = float(
                Decimal(str(value)).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            )
            if rounded <= 0:
                raise ValueError
            return rounded
        except ValueError:
            print("Please enter a positive number.")


def read_date(prompt="Date (YYYY-MM-DD, Enter for today): ", default=None):
    while True:
        value = input(prompt).strip()
        if not value:
            # Editing keeps the existing date; adding defaults to today.
            if default is not None:
                return default
            return datetime.now().strftime("%Y-%m-%d")
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return value
        except ValueError:
            print("Use YYYY-MM-DD format.")


def read_month(prompt="Month (YYYY-MM): "):
    while True:
        value = input(prompt).strip()
        if not value:
            # Enter means the current month, like read_date's Enter
            # for today.
            return datetime.now().strftime("%Y-%m")
        try:
            return normalize_month(value)
        except ValueError:
            print("Use YYYY-MM format.")


def read_optional_month(prompt="Month YYYY-MM (Enter to skip): "):
    """Like read_month, but Enter skips the filter entirely.

    The search/filter flow used to pass the raw month straight to
    filtered_expenses, so a typo raised a raw strptime ValueError
    instead of asking again like the other month prompts do.
    """
    while True:
        value = input(prompt).strip()
        if not value:
            return None
        try:
            return normalize_month(value)
        except ValueError:
            print("Use YYYY-MM format.")


def show_rows(rows):
    if not rows:
        print("\nNo expenses found.")
        return
    print("\nID  Date        Category        Amount       Description")
    print("-" * 72)
    for row in rows:
        print(f"{row['id']:<3} {row['expense_date']:<11} {row['category']:<15} "
              f"{money(row['amount']):<12} {row['description']}")


def add_flow():
    print("\n--- Add Expense ---")
    amount = read_amount("Amount: $")
    category = input("Category (Food/Gas/Shopping/Tuition/Entertainment/Other): ").strip() or "Other"
    description = input("Description: ").strip()
    expense_date = read_date()
    expense_id = add_expense(amount, category, description, expense_date)
    print(f"Expense #{expense_id} added.")


def filter_flow():
    print("\n--- Search / Filter ---")
    category = input("Category (Enter to skip): ").strip() or None
    month = read_optional_month()
    show_rows(filtered_expenses(category, month))


def update_flow():
    show_rows(list_expenses())
    try:
        expense_id = int(input("\nExpense ID to edit: "))
    except ValueError:
        print("Invalid ID.")
        return
    expense = get_expense(expense_id)
    if expense is None:
        print("Expense ID not found.")
        return
    amount = read_amount(
        f"New amount (Enter to keep {money(expense['amount'])}): $",
        default=expense["amount"],
    )
    # Enter keeps the existing value — it used to rewrite the
    # category to "Other" and wipe the description (same class of
    # bug as the date being rewritten to today, fixed 2026-11-18).
    category = (
        input(f"New category (Enter to keep {expense['category']}): ").strip()
        or expense["category"]
    )
    description = (
        input("New description (Enter to keep current): ").strip()
        or expense["description"]
    )
    expense_date = read_date(
        f"New date (YYYY-MM-DD, Enter to keep {expense['expense_date']}): ",
        default=expense["expense_date"],
    )
    if update_expense(expense_id, amount, category, description, expense_date):
        print("Expense updated.")
    else:
        print("Expense ID not found.")


def delete_flow():
    show_rows(list_expenses())
    try:
        expense_id = int(input("\nExpense ID to delete: "))
    except ValueError:
        print("Invalid ID.")
        return
    confirm = input("Type YES to confirm: ").strip().upper()
    if confirm == "YES":
        print("Expense deleted." if delete_expense(expense_id) else "Expense ID not found.")
    else:
        print("Delete cancelled.")


def summary_flow():
    month = read_month()
    summary = monthly_summary(month)
    print(f"\n--- Summary for {month} ---")
    print(f"Transactions: {summary['count']}")
    print(f"Total spent: {money(summary['total'])}")
    print("\nBy category:")
    categories = category_summary(month)
    if not categories:
        print("No spending recorded.")
    for row in categories:
        print(f"  {row['category']:<18} {money(row['total'])}")


def budget_flow():
    month = read_month()
    amount = read_amount("Monthly budget: $")
    set_budget(month, amount)
    print("Budget saved.")


def status_flow():
    month = read_month()
    status = budget_status(month)
    if status["budget"] is None:
        print("No budget set for that month.")
        return
    print(f"\nBudget:    {money(status['budget'])}")
    print(f"Spent:     {money(status['spent'])}")
    print(f"Remaining: {money(status['remaining'])}")
    print(f"Used:      {status['percent_used']:.1f}%")
    if status["remaining"] < 0:
        print("WARNING: You are over budget.")
    elif status["percent_used"] >= 80:
        print("WARNING: You have used at least 80% of your budget.")


def main():
    initialize_database()
    actions = {
        "1": add_flow, "2": lambda: show_rows(list_expenses()),
        "3": filter_flow, "4": update_flow, "5": delete_flow,
        "6": summary_flow, "7": budget_flow, "8": status_flow,
    }

    while True:
        print("""
===============================
   EXPENSE & BUDGET TRACKER
===============================
1. Add expense
2. View all expenses
3. Search / filter expenses
4. Edit expense
5. Delete expense
6. Monthly spending summary
7. Set monthly budget
8. Check budget status
9. Exit
""")
        try:
            choice = input("Choose an option: ").strip()
        except (EOFError, KeyboardInterrupt):
            # Ctrl-D / Ctrl-C at the menu exits cleanly instead of
            # crashing with an EOFError / KeyboardInterrupt traceback.
            print("\nGoodbye!")
            break
        if choice == "9":
            print("Goodbye!")
            break
        action = actions.get(choice)
        if action:
            try:
                action()
            except ValueError as exc:
                print(f"Error: {exc}")
            except (EOFError, KeyboardInterrupt):
                # Ctrl-D / Ctrl-C at any prompt inside a flow (amount,
                # date, month, ...) exits cleanly instead of crashing
                # with an EOFError / KeyboardInterrupt traceback.
                print("\nGoodbye!")
                break
        else:
            print("Choose a number from 1 to 9.")


if __name__ == "__main__":
    main()
