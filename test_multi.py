import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd

import multi


class StudentChatbotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames, cls.records, cls.counts = multi.load_csv_files()

    def test_both_csv_files_load_and_counts_are_correct(self):
        self.assertEqual(self.counts, {"Class A": 10, "Class B": 10})
        self.assertEqual(len(self.records), 20)
        self.assertIn("Rahul", self.records[2])

    def test_class_count_and_class_filtering(self):
        self.assertIn(
            "There are 10 students in Class A.",
            multi.answer_deterministically(
                "How many students are in Class A?", self.frames, self.counts
            ),
        )
        answer = multi.answer_deterministically(
            "What is the average mark in Class A?", self.frames, self.counts
        )
        self.assertEqual(answer, "The average mark is 82.30.")
        student_class = multi.answer_deterministically(
            "Which class does Rahul belong to?", self.frames, self.counts
        )
        self.assertIn("Class: Class A", student_class)

    def test_student_lookup_is_case_insensitive_and_exact(self):
        answer = multi.answer_deterministically(
            "  WHAT ARE THE MARKS OF   rAhUl?  ", self.frames, self.counts
        )
        self.assertIn("Rahul", answer)
        self.assertIn("Marks: 75", answer)

        partial = multi.answer_deterministically(
            "What are the marks of Rahulski?", self.frames, self.counts
        )
        self.assertEqual(partial, multi.UNAVAILABLE_ANSWER)

    def test_missing_student_is_reported_as_unavailable(self):
        answer = multi.answer_deterministically(
            "What are the marks of NoSuchStudent?", self.frames, self.counts
        )
        self.assertEqual(answer, multi.UNAVAILABLE_ANSWER)

    def test_duplicate_names_require_class_clarification(self):
        duplicate_frames = {
            "Class A": pd.DataFrame(
                [{"Name": "Sam", "Marks": 70, "_class": "Class A"}]
            ),
            "Class B": pd.DataFrame(
                [{"Name": " Sam ", "Marks": 80, "_class": "Class B"}]
            ),
        }
        answer = multi.answer_deterministically(
            "What are the marks of sam?", duplicate_frames, {"Class A": 1, "Class B": 1}
        )
        self.assertIn("Please specify Class A or Class B", answer)

    def test_highest_lowest_average_and_threshold_results(self):
        highest = multi.answer_deterministically(
            "Who scored the highest marks?", self.frames, self.counts
        )
        self.assertIn("Anu", highest)
        self.assertIn("95", highest)

        lowest = multi.answer_deterministically(
            "Who scored the lowest marks in Class B?", self.frames, self.counts
        )
        self.assertIn("Abhijith", lowest)
        self.assertIn("66", lowest)

        average = multi.answer_deterministically(
            "What is the average mark?", self.frames, self.counts
        )
        self.assertEqual(average, "The average mark is 81.85.")

        above = multi.answer_deterministically(
            "Show students who scored above 80.", self.frames, self.counts
        )
        self.assertEqual(above.count(" | Class:"), 12)

        comparison = multi.answer_deterministically(
            "Compare Class A and Class B performance.", self.frames, self.counts
        )
        self.assertIn("Class A: 10 students, average mark 82.30", comparison)
        self.assertIn("Class B: 10 students, average mark 81.40", comparison)

    def test_top_five_and_all_student_roster(self):
        top_five = multi.answer_deterministically(
            "Show the top five students.", self.frames, self.counts
        )
        self.assertEqual(top_five.count(" | Class:"), 5)

        roster = multi.answer_deterministically(
            "Show all student names.", self.frames, self.counts
        )
        self.assertEqual(roster.count(" | Class:"), 20)

    def test_missing_marks_do_not_break_calculations(self):
        frame = pd.Series({"Name": "Taylor", "Marks": None})
        self.assertIsNone(multi.mark_of(frame))
        frames = {"Class A": pd.DataFrame([frame])}
        answer = multi.answer_deterministically(
            "Who scored the highest marks?", frames, {"Class A": 1}
        )
        self.assertIn("not available", answer)
        student = multi.format_student("Class A", frame)
        self.assertIn("Marks: unavailable", student)

    def test_csv_aliases_missing_values_and_unnamed_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            class_a = Path(directory) / "a.csv"
            class_b = Path(directory) / "b.csv"
            class_a.write_text(
                "Student Name,Total Score,Roll Number\nTaylor,,1\n,90,2\n",
                encoding="utf-8",
            )
            class_b.write_text(
                "Full Name,Score,Student ID\nJordan,91,3\n",
                encoding="utf-8",
            )
            with patch.dict(
                multi.CSV_FILES,
                {"Class A": class_a, "Class B": class_b},
                clear=True,
            ):
                frames, records, counts = multi.load_csv_files()

        self.assertEqual(counts, {"Class A": 1, "Class B": 1})
        self.assertEqual(len(records), 2)
        self.assertIsNone(multi.mark_of(frames["Class A"].iloc[0]))
        self.assertEqual(
            multi.mark_of(frames["Class B"].iloc[0]),
            91.0,
        )

    def test_retrieval_passes_class_filter_and_handles_empty_results(self):
        store = MagicMock()
        store.similarity_search.return_value = []
        self.assertEqual(multi.relevant_context(store, "Find a student in Class B"), "")
        store.similarity_search.assert_called_once()
        args, kwargs = store.similarity_search.call_args
        self.assertEqual(args, ("Find a student in Class B",))
        self.assertEqual(kwargs["k"], multi.TOP_K)
        class_filter = kwargs["filter"]
        self.assertTrue(class_filter(MagicMock(metadata={"class_name": "Class B"})))
        self.assertFalse(class_filter(MagicMock(metadata={"class_name": "Class A"})))

    def test_embedding_failure_is_reported_without_raising(self):
        with patch.object(multi, "OllamaEmbeddings", side_effect=RuntimeError("offline")):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(multi.initialize_embeddings(self.records))

    def test_vector_store_failure_is_reported_without_raising(self):
        embedding = MagicMock()
        with (
            patch.object(multi, "OllamaEmbeddings", return_value=embedding),
            patch.object(
                multi.InMemoryVectorStore,
                "from_texts",
                side_effect=RuntimeError("index failed"),
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertIsNone(multi.initialize_embeddings(self.records))

    def test_connection_failure_is_reported_as_unavailable(self):
        with patch.object(
            multi.urllib.request,
            "urlopen",
            side_effect=OSError("connection refused"),
        ):
            available, models = multi.check_ollama()
        self.assertFalse(available)
        self.assertEqual(models, [])

    def test_ollama_unavailable_does_not_block_deterministic_questions(self):
        output = io.StringIO()
        with (
            patch.object(multi, "check_ollama", return_value=(False, [])),
            patch("builtins.input", side_effect=["How many students are there?", "exit"]),
            patch.object(multi, "OllamaEmbeddings") as embeddings,
            contextlib.redirect_stdout(output),
        ):
            result = multi.main()

        self.assertEqual(result, 0)
        self.assertIn("There are 20 students in total.", output.getvalue())
        embeddings.assert_not_called()

    def test_missing_models_do_not_attempt_initialization(self):
        output = io.StringIO()
        with (
            patch.object(multi, "check_ollama", return_value=(True, [])),
            patch.object(multi, "load_csv_files", return_value=(self.frames, self.records, self.counts)),
            patch.object(multi, "initialize_embeddings") as initialize_embeddings,
            patch.object(multi, "create_qa_chain") as create_chain,
            patch("builtins.input", side_effect=["How many students are there?", "exit"]),
            contextlib.redirect_stdout(output),
        ):
            result = multi.main()

        self.assertEqual(result, 0)
        initialize_embeddings.assert_not_called()
        create_chain.assert_not_called()
        self.assertIn("There are 20 students in total.", output.getvalue())

    def test_llm_generation_failure_does_not_end_chat(self):
        store = MagicMock()
        store.similarity_search.return_value = [
            MagicMock(page_content="Class: Class A | Name: Arjun", metadata={})
        ]
        chain = MagicMock()
        chain.invoke.side_effect = RuntimeError("model unavailable")
        output = io.StringIO()

        with (
            patch.object(
                multi,
                "check_ollama",
                return_value=(True, ["nomic-embed-text:latest", "llama3.2:latest"]),
            ),
            patch.object(multi, "load_csv_files", return_value=(self.frames, self.records, self.counts)),
            patch.object(multi, "initialize_embeddings", return_value=(MagicMock(), store)),
            patch.object(multi, "create_qa_chain", return_value=chain),
            patch("builtins.input", side_effect=["Tell me about student performance.", "How many students are there?", "exit"]),
            contextlib.redirect_stdout(output),
        ):
            result = multi.main()

        self.assertEqual(result, 0)
        self.assertIn("Ollama could not generate an answer", output.getvalue())
        self.assertIn("There are 20 students in total.", output.getvalue())


if __name__ == "__main__":
    unittest.main()
