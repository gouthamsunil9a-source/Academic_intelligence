"""Flask-facing adapter for the existing StudentIQ chatbot logic."""

from __future__ import annotations

import csv
import io
import logging
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent
import chatbot_logic

logger = logging.getLogger("studentiq.web")


class ChatUnavailableError(RuntimeError):
    """Raised when a question requires services that are not ready."""


class ChatGenerationError(RuntimeError):
    """Raised when the model fails while generating an answer."""


def json_value(value: Any) -> Any:
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


class StudentChatbotService:
    """Loads the dataset and initializes the optional Ollama stack once."""

    def __init__(self) -> None:
        self.frames, self.records, self.counts = chatbot_logic.load_csv_files()
        self.csv_loaded = all(
            class_name in self.frames
            and chatbot_logic.CSV_FILES[class_name].is_file()
            for class_name in chatbot_logic.CSV_FILES
        )
        self.ollama_connected, installed_models = chatbot_logic.check_ollama()
        self._startup_models = installed_models
        self.embedding_model_available = (
            self.ollama_connected
            and chatbot_logic.model_is_installed(
                installed_models, chatbot_logic.EMBED_MODEL
            )
        )
        self.chat_model_available = (
            self.ollama_connected
            and chatbot_logic.model_is_installed(
                installed_models, chatbot_logic.CHAT_MODEL
            )
        )

        self.embeddings = None
        self.vector_store = None
        self.chain = None

        if self.embedding_model_available and self.records:
            initialized = chatbot_logic.initialize_embeddings(self.records)
            if initialized is not None:
                self.embeddings, self.vector_store = initialized

        if self.chat_model_available:
            try:
                self.chain = chatbot_logic.create_qa_chain()
            except Exception:
                logger.exception("Could not initialize the Ollama chat chain")

    @property
    def vector_store_available(self) -> bool:
        return self.vector_store is not None

    @property
    def chat_ready(self) -> bool:
        return self.vector_store is not None and self.chain is not None

    def health(self, refresh_ollama: bool = True) -> dict[str, Any]:
        connected = self.ollama_connected
        installed_models: list[str] = []
        if refresh_ollama:
            connected, installed_models = chatbot_logic.check_ollama()
        if not installed_models and connected:
            # Service startup already verified model availability; retaining
            # those results avoids falsely showing a healthy model as missing.
            installed_models = self._startup_models

        embed_installed = connected and chatbot_logic.model_is_installed(
            installed_models, chatbot_logic.EMBED_MODEL
        )
        chat_installed = connected and chatbot_logic.model_is_installed(
            installed_models, chatbot_logic.CHAT_MODEL
        )

        return {
            "ollama_connected": connected,
            "embedding_model": {
                "name": chatbot_logic.EMBED_MODEL,
                "installed": embed_installed,
                "available": embed_installed and self.vector_store_available,
            },
            "chat_model": {
                "name": chatbot_logic.CHAT_MODEL,
                "installed": chat_installed,
                "available": chat_installed and self.chain is not None,
            },
            "csv_loaded": self.csv_loaded,
            "vector_store_ready": self.vector_store_available,
            "chat_ready": self.chat_ready,
        }

    def _student_rows(self) -> list[tuple[str, pd.Series]]:
        return chatbot_logic.all_students(self.frames)

    @staticmethod
    def _student_columns(frame: pd.DataFrame) -> tuple[str | None, str | None, str | None]:
        name_column = chatbot_logic.find_column(
            frame,
            ("name", "studentname", "fullname", "studentfullname", "nameofstudent"),
        )
        marks_column = chatbot_logic.find_column(
            frame, ("marks", "mark", "score", "totalscore")
        )
        roll_column = chatbot_logic.find_column(
            frame, ("rollno", "rollnumber", "id", "studentid")
        )
        return name_column, marks_column, roll_column

    def students(self, class_name: str | None = None) -> dict[str, Any]:
        rows: list[dict[str, Any]] = []
        columns: list[str] = []
        for current_class, frame in self.frames.items():
            if class_name and current_class != class_name:
                continue
            name_column, marks_column, roll_column = self._student_columns(frame)
            if name_column is None:
                continue
            for column in frame.columns:
                if not str(column).startswith("_") and column not in columns:
                    columns.append(str(column))
            for index, row in frame.iterrows():
                name = row.get(name_column)
                if pd.isna(name) or not str(name).strip():
                    continue
                mark = chatbot_logic.mark_of(row)
                fields = {
                    str(column): json_value(row[column])
                    for column in frame.columns
                    if not str(column).startswith("_")
                }
                rows.append(
                    {
                        "id": f"{current_class}-{index}",
                        "name": str(name).strip(),
                        "class_name": current_class,
                        "roll_no": json_value(row.get(roll_column))
                        if roll_column
                        else None,
                        "marks": mark,
                        "fields": fields,
                    }
                )
        return {"students": rows, "columns": columns, "total": len(rows)}

    @staticmethod
    def _marks_distribution(marks: list[float | None]) -> dict[str, Any]:
        labels = ["< 60", "60–69", "70–79", "80–89", "90+"]
        counts = [0] * len(labels)
        missing = 0
        for mark in marks:
            if mark is None:
                missing += 1
            elif mark < 60:
                counts[0] += 1
            elif mark < 70:
                counts[1] += 1
            elif mark < 80:
                counts[2] += 1
            elif mark < 90:
                counts[3] += 1
            else:
                counts[4] += 1
        if missing:
            labels.append("Unavailable")
            counts.append(missing)
        return {"labels": labels, "values": counts}

    def analytics(self) -> dict[str, Any]:
        students = self._student_rows()
        class_payload: dict[str, dict[str, Any]] = {}
        all_marks: list[float] = []
        all_students: list[dict[str, Any]] = []

        for class_name in chatbot_logic.CSV_FILES:
            class_students = [
                (name, row)
                for name, row in students
                if name == class_name
            ]
            marked = [
                (name, row, mark)
                for name, row in class_students
                if (mark := chatbot_logic.mark_of(row)) is not None
            ]
            marks = [mark for _, _, mark in marked]
            all_marks.extend(marks)
            formatted = [
                {
                    "student_name": str(
                        row[
                            chatbot_logic.find_column(
                                row.to_frame().T,
                                ("name", "studentname", "fullname", "studentfullname", "nameofstudent"),
                            )
                        ]
                    ).strip(),
                    "class_name": name,
                    "marks": mark,
                }
                for name, row, mark in marked
            ]
            all_students.extend(formatted)
            ordered = sorted(formatted, key=lambda item: item["marks"], reverse=True)
            ascending = sorted(formatted, key=lambda item: item["marks"])
            class_payload[class_name] = {
                "count": self.counts.get(class_name, len(class_students)),
                "marked_count": len(marked),
                "average_mark": sum(marks) / len(marks) if marks else None,
                "highest_mark": max(marks) if marks else None,
                "lowest_mark": min(marks) if marks else None,
                "top_five": ordered[:5],
                "lowest_five": ascending[:5],
                "marks_distribution": self._marks_distribution(
                    [
                        chatbot_logic.mark_of(row)
                        for _, row in class_students
                    ]
                ),
            }

        overall_distribution = self._marks_distribution(
            [chatbot_logic.mark_of(row) for _, row in students]
        )
        total_marks = len(all_marks)
        top_students = sorted(
            all_students, key=lambda item: item["marks"], reverse=True
        )[:5]
        lowest_students = sorted(
            all_students, key=lambda item: item["marks"]
        )[:5]

        return {
            "total_students": len(students),
            "marked_students": total_marks,
            "average_mark": sum(all_marks) / total_marks if total_marks else None,
            "highest_mark": max(all_marks) if all_marks else None,
            "lowest_mark": min(all_marks) if all_marks else None,
            "class_distribution": {
                "labels": list(self.counts),
                "values": [self.counts[name] for name in self.counts],
            },
            "marks_distribution": overall_distribution,
            "classes": class_payload,
            "top_five": top_students,
            "lowest_five": lowest_students,
        }

    def dashboard(self) -> dict[str, Any]:
        analytics = self.analytics()
        return {
            "total_students": analytics["total_students"],
            "class_a_students": self.counts.get("Class A", 0),
            "class_b_students": self.counts.get("Class B", 0),
            "average_marks": analytics["average_mark"],
            "highest_marks": analytics["highest_mark"],
            "lowest_marks": analytics["lowest_mark"],
            "classes": analytics["classes"],
            "top_five": analytics["top_five"],
            "marks_distribution": analytics["marks_distribution"],
            "class_distribution": analytics["class_distribution"],
        }

    def answer(self, question: str) -> str:
        deterministic_answer = chatbot_logic.answer_deterministically(
            question,
            self.frames,
            self.counts,
        )
        if deterministic_answer is not None:
            return deterministic_answer
        if not self.chat_ready:
            raise ChatUnavailableError(
                "Ollama or the vector store is unavailable. "
                "Check service status and start Ollama with the required models."
            )

        context = chatbot_logic.relevant_context(self.vector_store, question)
        if not context:
            return chatbot_logic.UNAVAILABLE_ANSWER
        try:
            return self.chain.invoke({"context": context, "question": question})
        except Exception as error:
            logger.exception("Ollama failed while answering a question")
            raise ChatGenerationError(
                "Ollama could not generate a response. Please try again."
            ) from error

    def report_csv(self) -> str:
        data = self.students()
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=["Class", *data["columns"]],
            extrasaction="ignore",
        )
        writer.writeheader()
        for student in data["students"]:
            writer.writerow(
                {
                    "Class": student["class_name"],
                    **student["fields"],
                }
            )
        return output.getvalue()
