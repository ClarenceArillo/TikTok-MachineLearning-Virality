import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import Pipeline

from src.api import PredictionInput, create_app
from src.config import Config, ROOT
from src.data import dataset_files, extract_splits, fit_cutoffs, label_records, prepare_records, split_records
from src.evaluation import metrics
from src.features import FEATURES, build_enriched_features, build_features, make_preprocessor
from src.model import ModelBundle, load_bundle
from src.security import SecuritySettings


def rows_for_date(created, available, count, start_id=0):
    return pd.DataFrame({
        "id": np.arange(start_id, start_id + count), "user_id": np.arange(count),
        "create_time": int(pd.Timestamp(created).timestamp()), "stats_time": available,
        "collected_time": available, "duration": 30, "desc": "Recipe? @friend",
        "challenges": '["food", "recipe"]', "music_duration": 40, "music_original": "t",
        "poi_category": "Food and Drink", "poi_tt_type_name_super": "Food",
        "play_count": np.arange(count) * 10, "digg_count": 0, "comment_count": 0,
        "share_count": 0, "collect_count": 0,
    })


class DataTests(unittest.TestCase):
    def setUp(self):
        self.raw = pd.concat([
            rows_for_date("2025-04-01T00:00:00Z", "2025-04-11T00:00:00Z", 200),
            rows_for_date("2025-05-01T00:00:00Z", "2025-05-11T00:00:00Z", 200, 200),
            rows_for_date("2025-06-01T00:00:00Z", "2025-06-11T00:00:00Z", 200, 400),
        ], ignore_index=True)

    def test_future_training_snapshots_are_excluded(self):
        extra = self.raw.iloc[[0]].copy()
        extra["stats_time"] = "2025-07-01T00:00:00Z"
        extra["play_count"] = 10**9
        prepared = prepare_records(pd.concat([self.raw, extra], ignore_index=True))
        splits = split_records(prepared, Config())
        self.assertEqual(len(splits.train), 200)
        self.assertEqual(splits.train.loc[splits.train.id.eq(0), "play_count"].iloc[0], 0)
        self.assertLess(splits.train.available_time.max(), splits.validation.create_time_dt.min())
        self.assertLess(splits.validation.available_time.max(), splits.test.create_time_dt.min())
        self.assertFalse(set(splits.train.id) & set(splits.validation.id))

    def test_collection_availability_is_respected(self):
        self.raw.loc[0, "collected_time"] = "2025-06-10T00:00:00Z"
        splits = split_records(prepare_records(self.raw), Config())
        self.assertNotIn(0, set(splits.train.id))

    def test_batch_etl_resolves_shard_duplicates_after_availability(self):
        early = self.raw.iloc[[0]].copy()
        early["stats_time"] = "2025-04-18T00:00:00Z"
        early["play_count"] = 300
        early["digg_count"] = -1
        late = early.copy()
        late["stats_time"] = "2025-07-01T00:00:00Z"
        late["play_count"] = 10**8
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.raw.to_parquet(path / "train-a.parquet")
            pd.concat([early, late], ignore_index=True).to_parquet(path / "train-b.parquet")
            parts, audit = extract_splits(dataset_files(path / "train-*.parquet"), Config(), batch_size=75)
        chosen = parts.train.loc[parts.train.id.eq(0)].iloc[0]
        self.assertEqual(chosen.play_count, 300)
        self.assertTrue(pd.isna(chosen.digg_count))
        self.assertEqual(audit["unavailable_before_split"], 1)
        self.assertEqual(audit["selected_snapshots"]["train"], 200)
        self.assertEqual(audit["raw_unique_posts"], 600)

    def test_enriched_caption_handles_unicode_and_uses_publication_fields(self):
        frame = self.raw.iloc[[0]].copy()
        frame["desc"] = "Try this! \U0001f600 #Food #\u98df\u8b5c @example https://example.com"
        features = build_enriched_features(frame)
        self.assertEqual(set(features.iloc[0].tag_text.split()), {"food", "recipe", "\u98df\u8b5c"})
        self.assertEqual(features.iloc[0].caption_emoji, 1)
        self.assertNotIn("example", features.iloc[0].story_text)
        frame["play_count"], frame["user_id"] = 10**9, 322
        pd.testing.assert_frame_equal(build_enriched_features(frame), features)

    def test_training_cutoffs_ignore_test_outcomes(self):
        splits = split_records(prepare_records(self.raw), Config())
        cutoffs = fit_cutoffs(splits.train, minimum_cohort=20)
        original = cutoffs.copy()
        splits.test["play_count"] = 10**12
        pd.testing.assert_frame_equal(original, fit_cutoffs(splits.train, minimum_cohort=20))
        self.assertTrue(label_records(splits.test, cutoffs).viral.eq(1).all())

    def test_unsupported_age_has_no_label(self):
        prepared = prepare_records(self.raw)
        cutoffs = fit_cutoffs(prepared, minimum_cohort=20)
        prepared["age_band"] = "0-1d"
        self.assertTrue(label_records(prepared, cutoffs).viral.isna().all())

    def test_engagement_and_identifiers_cannot_change_features(self):
        original = build_features(self.raw)
        self.raw["play_count"], self.raw["user_id"], self.raw["digg_count"] = 10**9, 99, 10**6
        pd.testing.assert_frame_equal(original, build_features(self.raw))
        self.assertEqual(original.columns.tolist(), FEATURES)
        self.assertEqual(original.challenge_count.iloc[0], 2)

    def test_invalid_age_and_missing_times_are_excluded(self):
        self.raw.loc[0, "stats_time"] = "2024-01-01T00:00:00Z"
        self.raw.loc[1, "collected_time"] = None
        prepared = prepare_records(self.raw)
        self.assertFalse(prepared.loc[[0, 1], "eligible"].any())

    def test_single_class_metrics_do_not_crash(self):
        result = metrics([0, 0], [.1, .2])
        self.assertIsNone(result["average_precision"])
        self.assertEqual(result["confusion_matrix"], [[2, 0], [0, 0]])


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.model_path = Path(cls.temporary.name) / "fixture.joblib"
        raw = rows_for_date("2025-04-01T00:00:00Z", "2025-04-11T00:00:00Z", 200)
        prepared = prepare_records(raw)
        cutoffs = fit_cutoffs(prepared, minimum_cohort=20)
        pipeline = Pipeline([("preprocess", make_preprocessor()), ("model", DummyClassifier(strategy="prior"))])
        pipeline.fit(build_features(raw), np.r_[np.zeros(190), np.ones(10)])
        metadata = {
            "artifact_schema": 1, "run_id": "test", "versions": {"scikit-learn": sklearn.__version__},
            "decision_threshold": .5, "training_post_range": ["2025-04-01T00:00:00Z", "2025-04-30T00:00:00Z"],
            "target": "Test age-adjusted observed reach",
        }
        joblib.dump(ModelBundle(pipeline, None, metadata, cutoffs), cls.model_path)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        security_dir = tempfile.TemporaryDirectory()
        self.addCleanup(security_dir.cleanup)
        self.security = SecuritySettings(state_path=Path(security_dir.name) / "security.sqlite3")
        self.client_context = TestClient(create_app(self.model_path, security_settings=self.security))
        self.client = self.client_context.__enter__()
        self.payload = {"duration": 30, "scheduled_at": "2026-11-16T18:00:00+08:00"}

    def tearDown(self):
        self.client_context.__exit__(None, None, None)

    def test_predict_and_artifact_round_trip(self):
        response = self.client.post("/api/predict", json=self.payload)
        self.assertEqual(response.status_code, 200, response.text)
        probability = load_bundle(self.model_path).predict(PredictionInput(**self.payload).as_frame())[0]
        self.assertAlmostEqual(response.json()["historical_probability"], probability)
        self.assertTrue(response.json()["warnings"])

    def test_outcomes_unknown_inputs_and_invalid_numbers_rejected(self):
        for field in [{"play_count": 1000}, {"duration": 0}, {"duration": -1}, {"scheduled_at": "2025-01-01T00:00:00"}]:
            response = self.client.post("/api/predict", json={**self.payload, **field})
            self.assertEqual(response.status_code, 422, response.text)

    def test_benchmark_zero_views_and_unsupported_cohort(self):
        response = self.client.post("/api/benchmark", json={"views": 0, "age_days": 10, "likes": 0})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(response.json()["engagement_rates"]["likes_per_view"])
        self.assertEqual(self.client.post("/api/benchmark", json={"views": 100, "age_days": 1}).status_code, 422)

    def test_nonfinite_inputs_are_rejected_without_echoing_input(self):
        body = json.dumps({**self.payload, "duration": float("nan")})
        response = self.client.post("/api/predict", content=body, headers={"content-type": "application/json"})
        self.assertEqual(response.status_code, 422, response.text)
        self.assertNotIn("input", response.json()["detail"][0])

    def test_api_key_rejects_unexpected_bytes(self):
        with patch.dict(os.environ, {"VIRALITY_API_KEY": "test-secret"}):
            response = self.client.post("/api/predict", json=self.payload, headers=[(b"x-api-key", b"\xff")])
            self.assertEqual(response.status_code, 401, response.text)

    def test_api_key(self):
        with patch.dict(os.environ, {"VIRALITY_API_KEY": "test-secret"}):
            self.assertEqual(self.client.post("/api/predict", json=self.payload).status_code, 401)
            self.assertEqual(self.client.post("/api/predict", json=self.payload, headers={"X-API-Key": "test-secret"}).status_code, 200)

    def test_limits_and_static_ui(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/assets/app.js").status_code, 200)
        self.assertEqual(self.client.post("/api/predict", content="x" * 70000).status_code, 413)
        self.assertEqual(self.client.get("/health/ready").status_code, 200)

    def test_missing_model_is_not_false_ready(self):
        with TestClient(create_app(Path(self.temporary.name) / "missing.joblib", security_settings=self.security)) as client:
            self.assertEqual(client.get("/health/live").status_code, 200)
            self.assertEqual(client.get("/health/ready").status_code, 503)


class NotebookTests(unittest.TestCase):
    def test_every_code_cell_has_description_and_interpretation(self):
        for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
            notebook = json.loads(path.read_text(encoding="utf-8"))
            for index, cell in enumerate(notebook["cells"]):
                if cell["cell_type"] != "code":
                    continue
                self.assertGreater(index, 0, str(path))
                self.assertLess(index + 1, len(notebook["cells"]), str(path))
                before, after = notebook["cells"][index - 1], notebook["cells"][index + 1]
                self.assertEqual(before["cell_type"], "markdown", str(path))
                self.assertIn("**Description:**", "".join(before["source"]), str(path))
                self.assertEqual(after["cell_type"], "markdown", str(path))
                self.assertTrue("".join(after["source"]).startswith("**Interpretation:**"), str(path))
                self.assertFalse("".join(after["source"]).startswith("#"))


if __name__ == "__main__":
    unittest.main()
