#  Copyright Red Hat
#
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.

import importlib
import os
from unittest import TestCase
from unittest.mock import patch

from django.test import override_settings

from ansible_ai_connect.ai.api.model_pipelines.wca.pipeline_switch import (
    is_wca_provider,
    wca_disabled,
)
from ansible_ai_connect.main.settings.wca_pipeline import parse_wca_pipeline_enabled
from ansible_ai_connect.test_utils import WisdomTestCase


class TestParseWcaPipelineEnabled(TestCase):
    def test_unset_means_enabled(self):
        self.assertTrue(parse_wca_pipeline_enabled(None))

    def test_empty_or_blank_means_enabled(self):
        for value in ("", " ", "\t"):
            with self.subTest(value=value):
                self.assertTrue(parse_wca_pipeline_enabled(value))

    def test_true_values(self):
        for value in ("true", "True", "TRUE", " true ", "1", "yes", "on"):
            with self.subTest(value=value):
                self.assertTrue(parse_wca_pipeline_enabled(value))

    def test_false_values(self):
        for value in ("false", "False", "FALSE", " false ", "0", "no", "off"):
            with self.subTest(value=value):
                self.assertFalse(parse_wca_pipeline_enabled(value))

    def test_unrecognised_value_keeps_wca_enabled_and_warns(self):
        with self.assertLogs("ansible_ai_connect.main.settings.wca_pipeline", "WARNING") as logs:
            self.assertTrue(parse_wca_pipeline_enabled("flase"))
        self.assertIn("WCA_PIPELINE_ENABLED", logs.output[0])


class TestSettingFromEnvironment(TestCase):
    """The settings modules honour the environment, and unset means enabled."""

    @staticmethod
    def _load(module_name: str, **env):
        clean = {k: v for k, v in os.environ.items() if k != "WCA_PIPELINE_ENABLED"}
        clean.update(env)
        with patch.dict(os.environ, clean, clear=True):
            module = importlib.import_module(module_name)
            return importlib.reload(module).WCA_PIPELINE_ENABLED

    def tearDown(self):
        # Leave the settings modules as they were for the rest of the run.
        for name in (
            "ansible_ai_connect.main.settings.base",
            "ansible_ai_connect.main.settings.development",
        ):
            importlib.reload(importlib.import_module(name))

    def test_base_unset_is_enabled(self):
        self.assertTrue(self._load("ansible_ai_connect.main.settings.base"))

    def test_base_false_is_disabled(self):
        self.assertFalse(
            self._load("ansible_ai_connect.main.settings.base", WCA_PIPELINE_ENABLED="false")
        )

    def test_base_true_is_enabled(self):
        self.assertTrue(
            self._load("ansible_ai_connect.main.settings.base", WCA_PIPELINE_ENABLED="true")
        )

    def test_development_unset_is_enabled(self):
        self.assertTrue(self._load("ansible_ai_connect.main.settings.development"))

    def test_development_false_is_disabled(self):
        self.assertFalse(
            self._load("ansible_ai_connect.main.settings.development", WCA_PIPELINE_ENABLED="false")
        )


class TestPipelineSwitch(WisdomTestCase):
    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_enabled(self):
        self.assertFalse(wca_disabled())

    @override_settings(WCA_PIPELINE_ENABLED=False)
    def test_disabled(self):
        self.assertTrue(wca_disabled())

    def test_is_wca_provider(self):
        self.assertTrue(is_wca_provider("wca"))
        self.assertTrue(is_wca_provider("wca-onprem"))

    def test_wca_dummy_and_others_are_not_wca_providers(self):
        for provider in ("wca-dummy", "http", "ollama", "llamacpp", "dummy", "nop", None):
            with self.subTest(provider=provider):
                self.assertFalse(is_wca_provider(provider))
