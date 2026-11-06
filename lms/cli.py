"""Console user interface (Refactoring R3).

All printing and input reading lives here and nowhere else. The texts shown
to the user are exactly those of the legacy system. New: numeric input is
validated instead of crashing the program (legacy defect, smell S10).
"""
from lms.services import LibraryService

MENU = ["1 Search", "2 Borrow", "3 Return", "4 Exit", "5 Add book copy"]


class ConsoleUI:
    def __init__(self, service: LibraryService, read=input, write=print):
        self.service = service
        self.read = read
        self.write = write

    # ---------------------------------------------- one handler per action
    def show_search(self, text):
        results = self.service.search(text)
        for item in results:
            book = item.book
            self.write(book.id, book.title, "-", book.author,
                       "Available:", item.is_available,
                       f"({item.available_copies} of {item.total_copies} copies)")
        return results

    def show_borrow(self, member_id, book_id):
        result = self.service.borrow(member_id, book_id)
        self.write(result.message)
        return result.ok

    def show_return(self, member_id, book_id):
        result = self.service.return_book(member_id, book_id)
        self.write(result.message)
        if result.fine:
            self.write("Fine:", result.fine)
        return result.ok

    def show_add_copy(self, book_id):
        result = self.service.add_copy(book_id)
        self.write(result.message)
        return result.ok

    # ---------------------------------------------- menu loop
    def run(self):
        actions = {
            "1": lambda: self.show_search(self.read("Search: ")),
            "2": lambda: self._with_member_and_book(self.show_borrow),
            "3": lambda: self._with_member_and_book(self.show_return),
            "5": lambda: self._with_book(self.show_add_copy),
        }
        while True:
            self.write("\nLIBRARY")
            for line in MENU:
                self.write(line)
            choice = self.read("Choice: ")
            if choice == "4":
                return
            action = actions.get(choice)
            if action:
                action()
            else:
                self.write("Invalid choice")

    def _with_member_and_book(self, handler):
        member_id = self.read("Member ID: ")
        book_id = self._read_book_id()
        if book_id is not None:
            handler(member_id, book_id)

    def _with_book(self, handler):
        book_id = self._read_book_id()
        if book_id is not None:
            handler(book_id)

    def _read_book_id(self):
        text = self.read("Book ID: ")
        try:
            return int(text)
        except ValueError:
            self.write("Book ID must be a number")
            return None
