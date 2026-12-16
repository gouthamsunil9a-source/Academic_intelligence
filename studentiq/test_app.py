import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))

import app as studentiq_app
import chatbot


class StudentIQApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(
            chatbot.chatbot_logic,
            "check_ollama",
            return_value=(False, []),
        ):
            cls.service = chatbot.StudentChatbotService()
        cls.app = studentiq_app.create_app(cls.service)
        cls.app.config.update(TESTING=True)
        cls.client = cls.app.test_client()

    def test_dashboard_contains_actual_dataset_statistics(self):
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["total_students"], 20)
        self.assertEqual(data["class_a_students"], 10)
        self.assertEqual(data["class_b_students"], 10)
        self.assertAlmostEqual(data["average_marks"], 81.85)
        self.assertEqual(data["highest_marks"], 95)
        self.assertEqual(data["lowest_marks"], 66)

    def test_students_endpoint_supports_class_filter_and_csv_fields(self):
        response = self.client.get("/api/students?class=Class%20B")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["total"], 10)
        self.assertTrue(all(row["class_name"] == "Class B" for row in data["students"]))
        self.assertIn("Place", data["students"][0]["fields"])
        self.assertIn("Phone", data["students"][0]["fields"])

    def test_analytics_endpoint_returns_real_class_comparison(self):
        response = self.client.get("/api/analytics")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertAlmostEqual(data["classes"]["Class A"]["average_mark"], 82.3)
        self.assertAlmostEqual(data["classes"]["Class B"]["average_mark"], 81.4)
        self.assertEqual(len(data["classes"]["Class A"]["top_five"]), 5)
        self.assertEqual(data["marks_distribution"]["values"], [0, 3, 5, 7, 5])

    def test_chat_answers_deterministically_without_ollama(self):
        response = self.client.post(
            "/api/chat",
            json={"question": "How many students are there?"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["answer"], "There are 20 students in total.")

    def test_chat_validates_input_and_reports_unavailable_semantic_service(self):
        self.assertEqual(
            self.client.post("/api/chat", json={"question": " "}).status_code,
            400,
        )
        response = self.client.post(
            "/api/chat",
            json={"question": "Tell me about an unstructured student question."},
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "chat_unavailable")

    def test_health_clear_chat_and_csv_report_endpoints(self):
        with patch.object(
            chatbot.chatbot_logic,
            "check_ollama",
            return_value=(False, []),
        ):
            health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertFalse(health.get_json()["ollama_connected"])
        self.assertTrue(health.get_json()["csv_loaded"])

        cleared = self.client.post("/api/clear-chat")
        self.assertEqual(cleared.status_code, 200)
        self.assertTrue(cleared.get_json()["cleared"])

        report = self.client.get("/api/reports.csv")
        self.assertEqual(report.status_code, 200)
        self.assertIn("text/csv", report.content_type)
        self.assertIn("Arjun", report.get_data(as_text=True))

    def test_all_navigation_pages_render(self):
        for path in ("/", "/chat", "/students", "/analytics", "/reports", "/about"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"StudentIQ", response.data)


if __name__ == "__main__":
    unittest.main()
