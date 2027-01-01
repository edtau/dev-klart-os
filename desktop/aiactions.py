"""What KLART does with an AI answer, and how other windows ask the AI. No GTK.

The model only writes; these fixed actions are KLART's, run when the person clicks: copy the
answer, save it as a file (beside the document it is about), put it in Anteckningar, or open
its code in VSCodium. The same principle as Datorns hälsa: the AI suggests, KLART does.

How the rest of KLART asks (one argument, as `klart ai` takes):
  ?hur byter jag skrivare      a question from Super + Mellanslag, sent at once
  sammanfatta:/väg/Rapport.odt  Utforskaren's Sammanfatta med AI: attached, asked, sent
  /väg/Rapport.odt              Utforskaren's Fråga AI om filen: attached, the question is yours
  bok:/väg/Boken.odt            Utforskaren's Rätta: the whole document, overnight (bookapp.py)
  bok                           the book that is being read, or one to choose
"""
from datetime import datetime
from pathlib import Path
import re

import ai
import notes

SUMMARY = "sammanfatta:"
BOOK, BOOKS = "bok:", (".odt", ".docx")  # Asked to correct a whole document, and those that can be (manuscript.py).
EXTENSIONS = {"python": ".py", "py": ".py", "bash": ".sh", "sh": ".sh", "shell": ".sh", "javascript": ".js",
              "js": ".js", "typescript": ".ts", "ts": ".ts", "html": ".html", "css": ".css", "json": ".json",
              "rust": ".rs", "go": ".go", "c": ".c", "cpp": ".cpp", "c++": ".cpp", "java": ".java",
              "kotlin": ".kt", "dart": ".dart", "gdscript": ".gd", "lua": ".lua", "ruby": ".rb", "sql": ".sql",
              "yaml": ".yml", "toml": ".toml", "markdown": ".md", "md": ".md"}


def request(argument):
    """('fråga', text), ('förklara', text), ('sammanfatta', path), ('fil', path), or None."""
    if argument.startswith("förklara:"):  # The terminal's Förklara med AI.
        text = argument[len("förklara:"):].strip()
        return ("förklara", text) if text else None
    if argument == BOOK[:-1] or argument.startswith(BOOK):
        return ("bok", argument[len(BOOK):])
    if argument.startswith("?"):
        text = argument[1:].strip()
        return ("fråga", text) if text else None
    if argument.startswith(SUMMARY) and len(argument) > len(SUMMARY):
        return ("sammanfatta", argument[len(SUMMARY):])
    if Path(argument).suffix.lower() in ai.DOCUMENTS:
        return ("fil", argument)
    return None


def search_question(typed):
    """What the search does with typed text that matched nothing: ?-questions go to the AI."""
    found = request(typed.strip()) if typed.strip().startswith("?") else None
    return found[1] if found else None


def title(question, words=6):
    """A short, safe name from the question: the first words, no slashes or dots."""
    text = re.sub(r"\s+", " ", re.sub(r"[^\w\s,–-]", " ", question)).strip()
    short = " ".join(text.split()[:words]).strip(" ,–-")
    return notes.clean(short or "AI-svar")


def text_of(question, answer):
    """The answer as Markdown, with the question as its heading."""
    return f"# {question.strip()}\n\n{answer.strip()}\n"


def file_for(answer_to, source=None, folder=None, when=None):
    """Where Spara som fil suggests: beside the document the answer is about, named after it;
    otherwise in Dokument, named after the question. Never an existing file."""
    if source:
        source = Path(source)
        return notes.free(source.parent, f"{source.stem} – AI", ".md")
    folder = Path(folder or Path.home() / "Dokument")
    return notes.free(folder, title(answer_to), ".md")


def summary_file(source):
    source = Path(source)
    return notes.free(source.parent, f"{source.stem} – sammanfattning", ".md")


def note(question, answer, base=None):
    """A page in Anteckningar → AI → Svar, named after the question. Returns its path."""
    section = notes.root(base) / "AI" / "Svar"
    section.mkdir(parents=True, exist_ok=True)
    page = notes.free(section, title(question), ".md")
    notes.save(page, text_of(question, answer))
    return page


def code(answer):
    """The answer's code blocks and the extension their first fence names (.txt if none)."""
    found, suffix = [], None
    for n, piece in enumerate(answer.split("```")):
        if n % 2 == 1:
            first, _, rest = piece.partition("\n")
            name = first.strip().lower()
            if ai.LANGUAGE.fullmatch(first.strip() or "x") and name:
                suffix = suffix or EXTENSIONS.get(name, "." + name if name.isalnum() and len(name) <= 5 else ".txt")
                piece = rest
            if piece.strip("\n"):
                found.append(piece.strip("\n"))
    return "\n\n".join(found), suffix or ".txt"


def code_file(answer, folder=None, when=None):
    """Save the code in ~/Projekt/AI as ai-ÅÅÅÅ-MM-DD-hhmm.<ext>. Returns its path, or None."""
    text, suffix = code(answer)
    if not text:
        return None
    folder = Path(folder or Path.home() / "Projekt" / "AI")
    folder.mkdir(parents=True, exist_ok=True)
    path = notes.free(folder, (when or datetime.now()).strftime("ai-%Y-%m-%d-%H%M"), suffix)
    path.write_text(text + "\n", encoding="utf-8")
    return path
