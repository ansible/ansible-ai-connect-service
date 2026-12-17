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

"""While the WCA pipeline is enabled (the default) nothing changes: WCA settings are validated
and the WCA pipelines are built, exactly as before WCA_PIPELINE_ENABLED existed."""

import json

from django.test import override_settings
from rest_framework.exceptions import ValidationError

from ansible_ai_connect.ai.api.model_pipelines.config_loader import load_config
from ansible_ai_connect.ai.api.model_pipelines.factory import ModelPipelineFactory
from ansible_ai_connect.ai.api.model_pipelines.pipelines import ModelPipelineCompletions
from ansible_ai_connect.ai.api.model_pipelines.tests import mock_config
from ansible_ai_connect.ai.api.model_pipelines.wca.pipelines_onprem import (
    WCAOnPremCompletionsPipeline,
)
from ansible_ai_connect.ai.api.model_pipelines.wca.pipelines_saas import (
    WCASaaSCompletionsPipeline,
)
from ansible_ai_connect.test_utils import WisdomTestCase


class TestWcaEnabledUnchanged(WisdomTestCase):

    def test_enabled_by_default(self):
        from django.conf import settings

        self.assertTrue(settings.WCA_PIPELINE_ENABLED)

    def _assert_wca_built(self, setting_overrides: dict):
        for provider, expected in (
            ("wca", WCASaaSCompletionsPipeline),
            ("wca-onprem", WCAOnPremCompletionsPipeline),
        ):
            with self.subTest(provider=provider):
                with override_settings(
                    ANSIBLE_AI_MODEL_MESH_CONFIG=mock_config(provider), **setting_overrides
                ):
                    factory = ModelPipelineFactory()
                    self.assertIsInstance(factory.get_pipeline(ModelPipelineCompletions), expected)

    def test_wca_pipelines_are_built_with_the_setting_unset_in_the_test_settings(self):
        self._assert_wca_built({})

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_wca_pipelines_are_built_when_explicitly_enabled(self):
        self._assert_wca_built({})

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_incomplete_wca_configuration_is_still_rejected(self):
        incomplete = {
            "ModelPipelineCompletions": {
                "provider": "wca",
                "config": {"inference_url": "https://wca.example.com"},
            }
        }
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=json.dumps(incomplete)):
            with self.assertRaises(ValidationError):
                load_config()

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_wca_onprem_without_username_is_still_rejected(self):
        incomplete = {
            "ModelPipelineCompletions": {
                "provider": "wca-onprem",
                "config": {
                    "inference_url": "https://wca.example.com",
                    "health_check_api_key": "a-key",
                    "health_check_model_id": "a-model",
                },
            }
        }
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=json.dumps(incomplete)):
            with self.assertRaises(ValidationError):
                load_config()
