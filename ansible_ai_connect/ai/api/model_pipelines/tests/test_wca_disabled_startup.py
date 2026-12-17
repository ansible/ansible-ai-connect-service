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

"""Startup behaviour while the WCA pipeline is disabled (WCA_PIPELINE_ENABLED=false).

These tests only rely on the switch, not on WCA internals, so that they outlive the WCA code.
"""

import json
from unittest.mock import patch

from django.apps import apps
from django.test import override_settings

from ansible_ai_connect.ai.api.model_pipelines.config_loader import load_config
from ansible_ai_connect.ai.api.model_pipelines.factory import ModelPipelineFactory
from ansible_ai_connect.ai.api.model_pipelines.http.pipelines import (
    HttpChatBotPipeline,
    HttpCompletionsPipeline,
)
from ansible_ai_connect.ai.api.model_pipelines.nop.pipelines import (
    NopCompletionsPipeline,
    NopContentMatchPipeline,
    NopMetaData,
    NopPlaybookGenerationPipeline,
)
from ansible_ai_connect.ai.api.model_pipelines.pipelines import (
    MetaData,
    ModelPipelineChatBot,
    ModelPipelineCompletions,
    ModelPipelineContentMatch,
    ModelPipelinePlaybookGeneration,
)
from ansible_ai_connect.ai.api.model_pipelines.tests import mock_config
from ansible_ai_connect.ai.api.model_pipelines.wca.pipelines_dummy import (
    WCADummyCompletionsPipeline,
)
from ansible_ai_connect.test_utils import WisdomTestCase

WCA_PROVIDERS = ("wca", "wca-onprem")


def _config(provider: str, config: dict) -> str:
    return json.dumps(
        {
            name: {"provider": provider, "config": config}
            for name in (
                "MetaData",
                "ModelPipelineCompletions",
                "ModelPipelineContentMatch",
                "ModelPipelinePlaybookGeneration",
            )
        }
    )


INCOMPLETE_CONFIGS = {
    "no health check settings": {"inference_url": "https://wca.example.com"},
    "no username (wca-onprem)": {
        "inference_url": "https://wca.example.com",
        "health_check_api_key": "a-key",
        "health_check_model_id": "a-model",
    },
    "empty": {},
}


@override_settings(WCA_PIPELINE_ENABLED=False)
class TestWcaDisabledStartup(WisdomTestCase):
    """The service starts, with or without WCA settings, and WCA is never used."""

    def _assert_wca_ignored(self, config_str: str):
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=config_str):
            load_config()
            factory = ModelPipelineFactory()
            with self.assertLogs(
                "ansible_ai_connect.ai.api.model_pipelines.factory", "WARNING"
            ) as logs:
                completions = factory.get_pipeline(ModelPipelineCompletions)
            self.assertIsInstance(completions, NopCompletionsPipeline)
            self.assertIn("WCA_PIPELINE_ENABLED=false", logs.output[0])
            self.assertIsInstance(factory.get_pipeline(MetaData), NopMetaData)
            self.assertIsInstance(
                factory.get_pipeline(ModelPipelineContentMatch), NopContentMatchPipeline
            )
            self.assertIsInstance(
                factory.get_pipeline(ModelPipelinePlaybookGeneration),
                NopPlaybookGenerationPipeline,
            )

    def test_complete_wca_configuration_is_accepted_and_ignored(self):
        for provider in WCA_PROVIDERS:
            with self.subTest(provider=provider):
                self._assert_wca_ignored(mock_config(provider))

    def test_incomplete_wca_configuration_does_not_prevent_startup(self):
        for provider in WCA_PROVIDERS:
            for name, config in INCOMPLETE_CONFIGS.items():
                with self.subTest(provider=provider, config=name):
                    self._assert_wca_ignored(_config(provider, config))

    def test_wca_configuration_without_config_section(self):
        for provider in WCA_PROVIDERS:
            with self.subTest(provider=provider):
                names = ("MetaData", "ModelPipelineCompletions", "ModelPipelineContentMatch")
                config = {name: {"provider": provider} for name in names}
                config["ModelPipelinePlaybookGeneration"] = {"provider": provider}
                self._assert_wca_ignored(json.dumps(config))

    def test_no_model_mesh_configuration_at_all(self):
        for value in (None, "", "{}"):
            with self.subTest(value=value):
                with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=value):
                    load_config()
                    factory = ModelPipelineFactory()
                    self.assertIsInstance(factory.get_pipeline(MetaData), NopMetaData)

    def test_wca_secret_settings_set_or_unset(self):
        secrets = {
            "WCA_SECRET_MANAGER_ACCESS_KEY": "an-access-key",
            "WCA_SECRET_MANAGER_SECRET_ACCESS_KEY": "a-secret-access-key",
            "WCA_SECRET_MANAGER_KMS_KEY_ID": "a-kms-key",
            "WCA_SECRET_MANAGER_PRIMARY_REGION": "us-east-1",
        }
        unset = {name: "" for name in secrets}
        for label, overrides in (("set", secrets), ("unset", unset)):
            with self.subTest(wca_secret_settings=label):
                with override_settings(**overrides):
                    self._assert_wca_ignored(mock_config("wca"))

    def test_operator_shaped_environment(self):
        # What the operator gives its pods: on-prem mode, no secret manager, no WCA_SECRET_*.
        with override_settings(
            DEPLOYMENT_MODE="onprem",
            ENABLE_HEALTHCHECK_SECRET_MANAGER=False,
            WCA_SECRET_MANAGER_ACCESS_KEY="",
            WCA_SECRET_MANAGER_SECRET_ACCESS_KEY="",
            WCA_SECRET_MANAGER_PRIMARY_REGION="",
        ):
            self._assert_wca_ignored(mock_config("wca-onprem"))

    def test_the_wca_secret_manager_is_never_created(self):
        ai_config = apps.get_app_config("ai")
        with patch.object(type(ai_config), "get_wca_secret_manager") as get_secret_manager:
            self._assert_wca_ignored(mock_config("wca"))
        get_secret_manager.assert_not_called()

    def test_app_ready_succeeds(self):
        ai_config = apps.get_app_config("ai")
        previous = ai_config._pipeline_factory
        self.addCleanup(setattr, ai_config, "_pipeline_factory", previous)
        for provider in WCA_PROVIDERS:
            with self.subTest(provider=provider):
                with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=mock_config(provider)):
                    ai_config.ready()
                    self.assertIsInstance(
                        ai_config.get_model_pipeline(ModelPipelineCompletions),
                        NopCompletionsPipeline,
                    )

    def test_wca_dummy_is_not_affected(self):
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=mock_config("wca-dummy")):
            factory = ModelPipelineFactory()
            self.assertIsInstance(
                factory.get_pipeline(ModelPipelineCompletions), WCADummyCompletionsPipeline
            )

    def test_non_wca_provider_is_not_affected(self):
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=mock_config("http")):
            factory = ModelPipelineFactory()
            self.assertIsInstance(
                factory.get_pipeline(ModelPipelineCompletions), HttpCompletionsPipeline
            )

    def test_chatbot_is_not_affected_when_other_pipelines_use_wca(self):
        config = json.loads(mock_config("wca"))
        config["ModelPipelineChatBot"] = json.loads(mock_config("http"))["ModelPipelineChatBot"]
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=json.dumps(config)):
            factory = ModelPipelineFactory()
            self.assertIsInstance(factory.get_pipeline(ModelPipelineChatBot), HttpChatBotPipeline)
            self.assertIsInstance(
                factory.get_pipeline(ModelPipelineCompletions), NopCompletionsPipeline
            )
