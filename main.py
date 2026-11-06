"""Start the Library Management System.

Wires the layers together: storage (chosen in config.ini) -> business
service -> console user interface.
"""
from lms.cli import ConsoleUI
from lms.database import open_database, seed_demo_data
from lms.services import LibraryService


def main():
    db = open_database()
    seed_demo_data(db)
    try:
        ConsoleUI(LibraryService(db)).run()
    finally:
        db.close()


if __name__ == "__main__":
    main()
