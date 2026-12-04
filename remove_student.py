"""Local administrator command. Stop the server before running."""
from contextlib import closing
import storage
if __name__=="__main__":
    roll=input("Student ID to erase: ").strip()
    with closing(storage.connect()) as db:
        row=db.execute("SELECT id,name FROM students WHERE roll=?",(roll,)).fetchone()
        if not row:
            raise SystemExit("Student not found.")
        if input(f"Erase {row['name']}, their samples and attendance history? Type DELETE: ")=="DELETE":
            with db:
                db.execute("DELETE FROM students WHERE id=?",(row["id"],))
            (storage.DATA/"trainer.yml").unlink(missing_ok=True)
            print("Student data removed.")
