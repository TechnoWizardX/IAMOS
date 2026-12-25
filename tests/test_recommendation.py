import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.data.templates.data import DEFAULT_CONFIG
from src.services.ai_service.recommendation import (
    METHOD_LABELS,
    PROMPT_PATH,
    RecommendationCache,
    RecommendationParser,
    RecommendationResult,
    normalize_methods,
)


class RecommendationMappingTests(unittest.TestCase):
    def test_method_labels_match_merged_ui(self):
        self.assertEqual(
            METHOD_LABELS,
            {
                "chat": "Чат",
                "gesture": "Жестовый чат",
                "stt": "Распознавание речи (STT)",
                "tts": "Озвучка",
            },
        )

    def test_legacy_methods_are_normalized(self):
        self.assertEqual(
            normalize_methods(["voice", "text", "gesture", "stt", "tts"]),
            ["stt", "chat", "gesture", "tts"],
        )
        self.assertEqual(
            normalize_methods(["text", " chat ", "voice", "STT", "GESTURE", "unknown"]),
            ["chat", "stt", "gesture"],
        )

    def test_default_config_uses_new_methods(self):
        self.assertEqual(
            DEFAULT_CONFIG["recommended_methods"], ["chat", "gesture", "stt", "tts"]
        )

    def test_prompt_uses_new_methods(self):
        prompt = PROMPT_PATH.read_text(encoding="utf-8")

        self.assertIn("chat, gesture, stt, tts", prompt)
        self.assertIn("METHODS: chat,gesture,stt,tts", prompt)
        self.assertNotIn("voice,gesture,text", prompt)


class RecommendationParsingTests(unittest.TestCase):
    def test_text_response_normalizes_legacy_methods(self):
        result = RecommendationParser.parse(
            "METHODS: voice, text, gesture, tts\n"
            "TEXT: Подойдут чат, жестовый чат и озвучка."
        )

        self.assertEqual(result.methods, ["stt", "chat", "gesture", "tts"])
        self.assertEqual(result.user_text, "Подойдут чат, жестовый чат и озвучка.")

    def test_json_response_keeps_new_methods(self):
        result = RecommendationParser.parse(
            '{"METHODS": "chat,gesture,stt,tts", "TEXT": "Рекомендация"}'
        )

        self.assertEqual(result.methods, ["chat", "gesture", "stt", "tts"])
        self.assertEqual(result.user_text, "Рекомендация")


class RecommendationCacheMigrationTests(unittest.TestCase):
    def test_cache_reads_legacy_methods_as_chat(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache_path = Path(temp_dir) / "accessibility_cache.json"
            diagnosis = "нарушение зрения"
            payload = {
                RecommendationCache._key(diagnosis): {
                    "methods": ["voice", "text", "gesture", "tts"],
                    "text": "Старая рекомендация",
                    "model": "local",
                    "ts": datetime.now().isoformat(),
                }
            }
            cache_path.write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )

            result = RecommendationCache(path=cache_path).get(diagnosis)

            self.assertIsNotNone(result)
            self.assertEqual(result.methods, ["stt", "chat", "gesture", "tts"])
            self.assertEqual(result.user_text, "Старая рекомендация")

    def test_cache_writes_normalized_methods(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache_path = Path(temp_dir) / "accessibility_cache.json"
            cache = RecommendationCache(path=cache_path)
            cache.set(
                "нарушение слуха",
                RecommendationResult(["text", "voice", "stt", "tts"], "Текст"),
                "local",
            )

            stored = json.loads(
                cache_path.read_text(encoding="utf-8")
            )[RecommendationCache._key("нарушение слуха")]
            self.assertEqual(stored["methods"], ["chat", "stt", "tts"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
