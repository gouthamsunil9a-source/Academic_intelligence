import json
import logging
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings


logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s: %(message)s",
)
logger = logging.getLogger("student-chatbot")
logger.setLevel(logging.INFO)

BASE_DIR = Path(__file__).resolve().parent
CSV_FILES = {
    "Class A": BASE_DIR / "student_marks" / "class_a.csv",
    "Class B": BASE_DIR / "student_marks" / "class_b.csv",
}
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "llama3.2")
try:
    TOP_K = max(1, int(os.getenv("CHATBOT_TOP_K", "5")))
except ValueError:
    logger.warning("CHATBOT_TOP_K must be a positive integer; using 5")
    TOP_K = 5
PASS_MARK = os.getenv("PASS_MARK")

UNAVAILABLE_ANSWER = (
    "The requested information is not available in the student records."
)


def class_in_question(question: str) -> str | None:
    match = re.search(r"\bclass\s*([ab])\b", question, re.IGNORECASE)
    return f"Class {match.group(1).upper()}" if match else None


def technical_error(operation: str, error: Exception) -> None:
    logger.error("%s failed: %s: %s", operation, type(error).__name__, error)


def check_ollama() -> tuple[bool, list[str]]:
    url = f"{OLLAMA_BASE_URL}/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [
            item.get("name", "")
            for item in payload.get("models", [])
            if item.get("name")
        ]
        return True, models
    except urllib.error.URLError as error:
        technical_error("Checking Ollama connection", error)
    except (TimeoutError, json.JSONDecodeError, OSError) as error:
        technical_error("Checking Ollama connection", error)
    return False, []


def model_is_installed(models: list[str], requested_model: str) -> bool:
    requested = requested_model.lower()
    for installed in models:
        installed = installed.lower()
        if installed == requested or installed == f"{requested}:latest":
            return True
    return False


def normalized_column_name(column: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(column).lower())


def find_column(df: pd.DataFrame, aliases: tuple[str, ...]) -> str | None:
    alias_names = {normalized_column_name(alias) for alias in aliases}
    for column in df.columns:
        if normalized_column_name(column) in alias_names:
            return str(column)
    return None


def load_csv_files() -> tuple[dict[str, pd.DataFrame], list[str], dict[str, int]]:
    frames: dict[str, pd.DataFrame] = {}
    records: list[str] = []
    counts: dict[str, int] = {}

    for class_name, file_path in CSV_FILES.items():
        try:
            if not file_path.exists():
                print(f"Error: Missing CSV file: {file_path}")
                continue

            df = pd.read_csv(file_path)
            if df.empty:
                print(f"Error: CSV file is empty: {file_path}")
                continue

            name_column = find_column(
                df, ("name", "studentname", "fullname", "studentfullname", "nameofstudent")
            )
            marks_column = find_column(
                df, ("marks", "mark", "score", "totalscore")
            )
            roll_column = find_column(
                df, ("rollno", "rollnumber", "id", "studentid")
            )

            if name_column is None:
                print(f"Error: No student name column found in {file_path}")
                continue

            df = df.copy()
            df["_class"] = class_name

            valid_count = 0
            for _, row in df.iterrows():
                name = row.get(name_column)
                if pd.isna(name) or not str(name).strip():
                    logger.warning(
                        "Skipped an unnamed student in %s at row %d",
                        file_path,
                        int(row.name) + 2,
                    )
                    continue

                name = str(name).strip()
                parts = [f"Class: {class_name}", f"Name: {name}"]

                if roll_column is not None:
                    roll = row.get(roll_column)
                    if not pd.isna(roll) and str(roll).strip():
                        parts.insert(1, f"Roll No: {roll}")

                if marks_column is not None:
                    mark = pd.to_numeric(pd.Series([row.get(marks_column)]), errors="coerce").iloc[0]
                    if pd.isna(mark):
                        parts.append("Marks: unavailable")
                    else:
                        parts.append(f"Marks: {mark:g}")

                for column in df.columns:
                    if column.startswith("_"):
                        continue
                    if column in (name_column, roll_column, marks_column):
                        continue
                    value = row.get(column)
                    if pd.notna(value) and str(value).strip():
                        parts.append(f"{column}: {value}")

                records.append(" | ".join(parts))
                valid_count += 1

            frames[class_name] = df
            counts[class_name] = valid_count
        except Exception as error:
            technical_error(f"Loading CSV file {file_path}", error)
            print(f"Error: Could not read CSV file: {file_path}")

    return frames, records, counts


def initialize_embeddings(records: list[str]):
    if not records:
        print("Error: No valid student records are available.")
        return None

    try:
        print("Embedding initialization: starting...")
        embeddings = OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_BASE_URL)

        print("Vector store initialization: starting...")
        metadatas = []
        for record in records:
            class_match = re.match(r"^Class:\s*([^|]+)", record)
            metadatas.append(
                {"class_name": class_match.group(1).strip() if class_match else ""}
            )
        store = InMemoryVectorStore.from_texts(
            records,
            embedding=embeddings,
            metadatas=metadatas,
        )
        print("Embedding generation: successful.")
        print("Vector store initialization: successful.")
        return embeddings, store
    except Exception as error:
        technical_error("Initializing embeddings or vector store", error)
        print("Error: Embeddings or the vector store could not be initialized.")
        print("Check Ollama and verify that nomic-embed-text is installed.")
        return None


def parse_pass_mark() -> float | None:
    if not PASS_MARK:
        return None
    try:
        return float(PASS_MARK)
    except ValueError:
        logger.warning("PASS_MARK must be a number; failing-student results are disabled")
        print("Warning: PASS_MARK is invalid. Failed-student results are disabled.")
        return None


def find_named_students(
    frames: dict[str, pd.DataFrame],
    question: str,
) -> list[tuple[str, pd.Series]]:
    matches: list[tuple[str, pd.Series]] = []
    question_lower = " ".join(question.casefold().split())

    for class_name, df in frames.items():
        name_column = find_column(
            df, ("name", "studentname", "fullname", "studentfullname", "nameofstudent")
        )
        if name_column is None:
            continue
        for _, row in df.iterrows():
            name = row.get(name_column)
            if pd.isna(name):
                continue
            name = " ".join(str(name).casefold().split())
            if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", question_lower):
                matches.append((class_name, row))

    return matches


def format_student(class_name: str, row: pd.Series) -> str:
    frame = row.to_frame().T
    name_column = find_column(
        frame, ("name", "studentname", "fullname", "studentfullname", "nameofstudent")
    )
    marks_column = find_column(frame, ("marks", "mark", "score", "totalscore"))
    roll_column = find_column(frame, ("rollno", "rollnumber", "id", "studentid"))

    name = str(row.get(name_column)).strip() if name_column else "unavailable"
    parts = [f"{name}", f"Class: {class_name}"]
    for column, value in row.items():
        if str(column).startswith("_") or column == name_column:
            continue
        if column == marks_column:
            numeric_mark = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
            parts.append(
                f"Marks: {numeric_mark:g}"
                if not pd.isna(numeric_mark)
                else "Marks: unavailable"
            )
        elif pd.isna(value):
            continue
        elif column == roll_column:
            parts.append(f"Roll No: {value}")
        else:
            parts.append(f"{column}: {value}")
    return " | ".join(parts)


def all_students(frames: dict[str, pd.DataFrame]) -> list[tuple[str, pd.Series]]:
    students: list[tuple[str, pd.Series]] = []
    for class_name, df in frames.items():
        name_column = find_column(
            df, ("name", "studentname", "fullname", "studentfullname", "nameofstudent")
        )
        if name_column is None:
            continue
        for _, row in df.iterrows():
            name = row.get(name_column)
            if pd.notna(name) and str(name).strip():
                students.append((class_name, row))
    return students


def mark_of(row: pd.Series) -> float | None:
    frame = row.to_frame().T
    marks_column = find_column(frame, ("marks", "mark", "score", "totalscore"))
    if marks_column is None:
        return None
    mark = pd.to_numeric(pd.Series([row.get(marks_column)]), errors="coerce").iloc[0]
    return None if pd.isna(mark) else float(mark)


def answer_deterministically(
    question: str,
    frames: dict[str, pd.DataFrame],
    counts: dict[str, int],
) -> str | None:
    lower = question.lower()
    students = all_students(frames)

    count_request = "student" in lower and any(
        phrase in lower
        for phrase in ("how many", "number of", "total number", "count")
    )
    if count_request:
        mentioned = [name for name in counts if name.lower() in lower]
        if len(mentioned) == 1:
            name = mentioned[0]
            return f"There are {counts[name]} students in {name}."
        if "each" in lower or "each class" in lower:
            return " | ".join(
                f"{class_name}: {count} students"
                for class_name, count in counts.items()
            )
        return f"There are {sum(counts.values())} students in total."

    named_matches = find_named_students(frames, lower)
    if named_matches:
        requested_class = class_in_question(lower)
        if (
            re.search(r"\bclass\s*a\b", lower)
            and re.search(r"\bclass\s*b\b", lower)
        ):
            requested_class = None
        if requested_class:
            named_matches = [
                (class_name, row)
                for class_name, row in named_matches
                if class_name == requested_class
            ]
        matched_names = []
        for _, row in named_matches:
            name_column = find_column(
                row.to_frame().T,
                ("name", "studentname", "fullname", "studentfullname", "nameofstudent"),
            )
            if name_column is not None:
                matched_names.append(" ".join(str(row[name_column]).casefold().split()))
        if len({name.casefold() for name in matched_names}) < len(matched_names):
            classes = ", ".join(class_name for class_name, _ in named_matches)
            return (
                "I found students with that name in multiple classes "
                f"({classes}). Please specify Class A or Class B."
            )
        lines = [format_student(class_name, row) for class_name, row in named_matches]
        if lines:
            return "\n".join(lines)

    specific_student_question = any(
        phrase in lower
        for phrase in (
            "marks of ",
            "mark of ",
            "class does ",
            "class is ",
            "find student",
            "student named ",
            "student called ",
        )
    )
    who_is_match = re.search(r"\bwho is\s+([a-z][a-z'-]*)", lower)
    if who_is_match and who_is_match.group(1) not in {
        "in", "the", "highest", "lowest", "top", "best"
    }:
        specific_student_question = True
    if specific_student_question:
        return UNAVAILABLE_ANSWER

    if "live" in lower or "lives" in lower or ("where" in lower and "location" in lower):
        matches = []
        for class_name, df in frames.items():
            place_column = find_column(
                df, ("place", "location", "address", "city")
            )
            name_column = find_column(
                df,
                ("name", "studentname", "fullname", "studentfullname", "nameofstudent"),
            )
            if place_column is None or name_column is None:
                continue
            for _, row in df.iterrows():
                place = row.get(place_column)
                name = row.get(name_column)
                if (
                    pd.notna(place)
                    and pd.notna(name)
                    and re.search(rf"\b{re.escape(str(place).lower())}\b", lower)
                ):
                    matches.append(
                        f"{name} | Class: {class_name} | Place: {place}"
                    )
        if matches:
            return "\n".join(matches)

    roster_request = (
        "all student" in lower
        or "student names" in lower
        or "who are the students" in lower
        or bool(
            re.search(
                r"\b(?:list|show)\s+(?:all\s+)?students?(?:\s+in\b|[?.!]*$)",
                lower,
            )
        )
        or bool(re.search(r"\bstudents?\s+in\s+class\b", lower))
    )
    if roster_request:
        selected_students = students
        requested_class = class_in_question(lower)
        if requested_class == "Class A":
            selected_students = [
                (class_name, row)
                for class_name, row in students
                if class_name == "Class A"
            ]
        elif requested_class == "Class B":
            selected_students = [
                (class_name, row)
                for class_name, row in students
                if class_name == "Class B"
            ]
        return "Students:\n" + "\n".join(
            format_student(class_name, row)
            for class_name, row in selected_students
        )

    marked_students = [
        (class_name, row, mark)
        for class_name, row in students
        if (mark := mark_of(row)) is not None
    ]
    requested_class = None
    has_class_a = bool(re.search(r"\bclass\s*a\b", lower))
    has_class_b = bool(re.search(r"\bclass\s*b\b", lower))
    if has_class_a != has_class_b:
        requested_class = class_in_question(lower)
    if requested_class is not None:
        marked_students = [
            item for item in marked_students if item[0] == requested_class
        ]

    if not marked_students:
        if any(
            word in lower
            for word in (
                "highest", "lowest", "average", "above", "over",
                "greater than", "more than", "mark", "score",
            )
        ):
            return "The requested mark information is not available in the student records."
        return None

    if "highest" in lower or "top mark" in lower:
        maximum = max(item[2] for item in marked_students)
        names = [
            format_student(class_name, row)
            for class_name, row, mark in marked_students
            if mark == maximum
        ]
        return "Highest mark:\n" + "\n".join(names)

    if "lowest" in lower:
        minimum = min(item[2] for item in marked_students)
        names = [
            format_student(class_name, row)
            for class_name, row, mark in marked_students
            if mark == minimum
        ]
        return "Lowest mark:\n" + "\n".join(names)

    if "average" in lower or "mean" in lower:
        total = sum(item[2] for item in marked_students)
        average = total / len(marked_students)
        return f"The average mark is {average:.2f}."

    if any(phrase in lower for phrase in ("above", "over", "greater than", "more than")):
        threshold_match = re.search(
            r"(?:above|over|greater than|more than)\s+(\d+(?:\.\d+)?)",
            lower,
        )
        if threshold_match:
            threshold = float(threshold_match.group(1))
            matches = [
                format_student(class_name, row)
                for class_name, row, mark in marked_students
                if mark > threshold
            ]
            if not matches:
                return f"No students scored above {threshold:g}."
            return f"Students scoring above {threshold:g}:\n" + "\n".join(matches)

    if "fail" in lower:
        pass_mark = parse_pass_mark()
        if pass_mark is None:
            return "A pass mark is not configured, so failed students cannot be determined from the CSV data."
        matches = [
            format_student(class_name, row)
            for class_name, row, mark in marked_students
            if mark < pass_mark
        ]
        if not matches:
            return f"No students scored below the configured pass mark of {pass_mark:g}."
        return f"Students below the pass mark ({pass_mark:g}):\n" + "\n".join(matches)

    if "top five" in lower or "top 5" in lower or "five highest" in lower:
        ordered = sorted(marked_students, key=lambda item: item[2], reverse=True)
        return "Top 5 students:\n" + "\n".join(
            format_student(class_name, row)
            for class_name, row, _ in ordered[:5]
        )

    if "top-performing" in lower or "top performing" in lower:
        ordered = sorted(marked_students, key=lambda item: item[2], reverse=True)
        return "Top-performing students:\n" + "\n".join(
            format_student(class_name, row)
            for class_name, row, _ in ordered
        )

    if "improvement" in lower or "need" in lower:
        ordered = sorted(marked_students, key=lambda item: item[2])
        return "Students who may need academic improvement:\n" + "\n".join(
            format_student(class_name, row)
            for class_name, row, _ in ordered
        )

    if "compare" in lower and ("class" in lower or "performance" in lower):
        lines = []
        for class_name in counts:
            class_marked = [
                mark for _, row, mark in marked_students
                if row["_class"] == class_name
            ]
            if class_marked:
                average = sum(class_marked) / len(class_marked)
                lines.append(
                    f"{class_name}: {len(class_marked)} students, "
                    f"average mark {average:.2f}, highest {max(class_marked):g}, "
                    f"lowest {min(class_marked):g}"
                )
            else:
                lines.append(f"{class_name}: mark data unavailable")
        return "Class performance comparison:\n" + "\n".join(lines)

    if "overview" in lower or "summary" in lower:
        if not marked_students:
            return "Student records are available, but mark information is unavailable."
        marks = [item[2] for item in marked_students]
        return (
            f"Performance overview: {len(students)} students, "
            f"{len(marked_students)} with marks. "
            f"Average mark {sum(marks) / len(marks):.2f}; "
            f"highest {max(marks):g}; lowest {min(marks):g}."
        )

    return None


def relevant_context(
    store: InMemoryVectorStore,
    question: str,
) -> str:
    try:
        class_name = class_in_question(question)
        search_options = (
            {
                "filter": lambda document: (
                    document.metadata.get("class_name") == class_name
                )
            }
            if class_name
            else {}
        )
        documents = store.similarity_search(
            question,
            k=TOP_K,
            **search_options,
        )
        if not documents:
            return ""
        return "\n".join(document.page_content for document in documents)
    except Exception as error:
        technical_error("Similarity search", error)
        print("Error: The student records could not be searched.")
        return ""


def create_llm() -> ChatOllama:
    return ChatOllama(
        model=CHAT_MODEL,
        temperature=0,
        base_url=OLLAMA_BASE_URL,
    )


def create_qa_chain():
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a student-record assistant. Answer only from the "
                "retrieved student records. Never invent student names, marks, "
                "roll numbers, classes, or statistics. Do not infer pass/fail "
                "status or other unsupported conclusions. If the records do not "
                "contain the requested information, respond exactly: "
                f"{UNAVAILABLE_ANSWER} Keep answers concise and readable.",
            ),
            (
                "human",
                "Retrieved student records:\n{context}\n\nQuestion: {question}",
            ),
        ]
    )
    return prompt | create_llm() | StrOutputParser()


def main() -> int:
    ollama_running, installed_models = check_ollama()
    if ollama_running:
        print("Ollama connection: successful.")
    else:
        print("Ollama connection: unavailable. "
              "Start Ollama with 'ollama serve'; deterministic answers will still work.")

    try:
        frames, records, counts = load_csv_files()
    except Exception as error:
        technical_error("Loading student CSV files", error)
        print("Error: Student CSV files could not be loaded.")
        return 1

    print(f"Total students loaded: {sum(counts.values())}")
    for class_name in CSV_FILES:
        print(f"{class_name} student count: {counts.get(class_name, 0)}")

    if not frames:
        print("Error: No valid student data is available.")
        return 1

    store = None
    chain = None
    if not ollama_running:
        print("Ollama models were not initialized; deterministic questions remain available.")
    else:
        embedding_model_available = model_is_installed(installed_models, EMBED_MODEL)
        chat_model_available = model_is_installed(installed_models, CHAT_MODEL)

        if embedding_model_available:
            initialization = initialize_embeddings(records)
            if initialization is not None:
                _, store = initialization
        else:
            print(f"Embedding model '{EMBED_MODEL}' is not installed; semantic search is unavailable.")

        if chat_model_available:
            try:
                chain = create_qa_chain()
                print("LLM initialization: successful.")
            except Exception as error:
                technical_error("Initializing the Ollama LLM chain", error)
                print("Error: The chat model could not be initialized.")
        else:
            print(f"Chat model '{CHAT_MODEL}' is not installed; semantic answers are unavailable.")

    print("\nStudent Bot - type 'exit' or 'quit' to stop")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not question:
            print("Bot: Please enter a question.")
            continue
        if question.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        try:
            answer = answer_deterministically(question, frames, counts)
            if answer is not None:
                print(f"Bot: {answer}")
                continue

            if chain is None or store is None:
                print("Bot: This information cannot be answered because Ollama "
                      "or the vector store is unavailable.")
                continue

            context = relevant_context(store, question)
            if not context:
                print("Bot: The requested information is not available in the student records.")
                continue

            try:
                answer = chain.invoke({"context": context, "question": question})
                print(f"Bot: {answer}")
            except Exception as error:
                technical_error("Generating LLM response", error)
                print("Bot: Sorry, Ollama could not generate an answer. Please try again.")
        except Exception as error:
            technical_error("Processing question", error)
            print("Bot: Sorry, I could not answer that question. "
                  "Please try again or check Ollama.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
