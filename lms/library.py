"""Library business functions after MR-01 and MR-02.

Same functions, parameters, messages and return values as the legacy
script, so the business functionality is unchanged:
  * MR-02: no SQL here any more – all data access goes through the
    repositories of `db` (any storage implementation).
  * MR-01: a book is available when at least one copy is on the shelf;
    borrowing lends one specific copy, returning frees that copy.

The structure is deliberately still the legacy one (long borrow(), printing
mixed with rules, magic numbers). Cleaning that up is Phase 3.
"""
from datetime import datetime, timedelta

from lms.database import open_database, seed_demo_data
from lms.models import Loan


def search_books(db, text):
    books = db.books.search(text)

    for book in books:
        available, total = db.books.count_copies(book.id)
        print(book.id, book.title, "-", book.author,
              "Available:", available > 0,
              f"({available} of {total} copies)")

    return books


def borrow(db, member_id, book_id):
    with db.transaction():
        member = db.members.find(member_id)

        if not member:
            print("Member not found")
            return False

        if member.status != "ACTIVE":
            print("Member is not active")
            return False

        book = db.books.find(book_id)

        if not book:
            print("Book not found")
            return False

        copy = db.books.find_available_copy(book_id)

        if copy is None:
            print("Book is unavailable")
            return False

        if db.loans.count_active(member_id) >= 3:
            print("Borrowing limit reached")
            return False

        today = datetime.now()
        due = today + timedelta(days=14)

        db.loans.add(Loan(None, member_id, copy.id, today, due))

        copy.available = False
        db.books.save_copy(copy)

    print("Book borrowed. Due:", due.date())

    return True


def return_book(db, member_id, book_id):
    with db.transaction():
        loan = db.loans.find_active(member_id, book_id)

        if not loan:
            print("Active loan not found")
            return False

        today = datetime.now()

        late = (today - loan.due_date).days
        fine = late if late > 0 else 0

        loan.returned = True
        loan.return_date = today
        loan.fine = fine
        db.loans.save(loan)

        copy = db.books.find_copy(loan.copy_id)
        copy.available = True
        db.books.save_copy(copy)

    print("Book returned")

    if fine:
        print("Fine:", fine)

    return True


def add_copy(db, book_id):
    """MR-01: register a newly purchased copy of an existing book."""
    if not db.books.find(book_id):
        print("Book not found")
        return False
    with db.transaction():
        copy = db.books.add_copy(book_id)
    print("Copy", copy.copy_number, "added")
    return True


def main():
    db = open_database()
    seed_demo_data(db)
    while True:
        print("\nLIBRARY")
        print("1 Search")
        print("2 Borrow")
        print("3 Return")
        print("4 Exit")
        print("5 Add book copy")

        choice = input("Choice: ")

        if choice == "1":
            text = input("Search: ")
            search_books(db, text)

        elif choice == "2":
            member = input("Member ID: ")
            book = int(input("Book ID: "))
            borrow(db, member, book)

        elif choice == "3":
            member = input("Member ID: ")
            book = int(input("Book ID: "))
            return_book(db, member, book)

        elif choice == "4":
            db.close()
            break

        elif choice == "5":
            book = int(input("Book ID: "))
            add_copy(db, book)

        else:
            print("Invalid choice")


if __name__ == "__main__":
    main()
