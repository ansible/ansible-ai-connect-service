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

"""HTTP behaviour while the WCA pipeline is disabled (WCA_PIPELINE_ENABLED=false).

The endpoints that depend on WCA answer 410 Gone; everything else keeps working. These tests rely
on the switch and on the URL names only, so that they outlive the WCA code.
"""

import json
from http import HTTPStatus
from unittest.mock import patch

from django.apps import apps
from django.test import override_settings
from django.urls import NoReverseMatch

from ansible_ai_connect.ai.api.model_pipelines.factory import ModelPipelineFactory
from ansible_ai_connect.ai.api.model_pipelines.tests import mock_config
from ansible_ai_connect.ai.apps import AiConfig
from ansible_ai_connect.test_utils import (
    APIVersionTestCaseBase,
    WisdomAppsBackendMocking,
    WisdomServiceAPITestCaseBaseOIDC,
)

GONE_CODE = "error__wca_pipeline_disabled"

# (URL name, HTTP methods) of the WCA management endpoints.
MANAGEMENT_ENDPOINTS = [
    ("wca_api_key", ("get", "post", "delete")),
    ("wca_api_key_validator", ("get",)),
    ("wca_model_id", ("get", "post")),
    ("wca_model_id_validator", ("get",)),
]

# URL names of the AI endpoints served by a pipeline that can be backed by WCA.
AI_ENDPOINTS = [
    "completions",
    "contentmatches",
    "explanations",
    "explanations/role",
    "generations/playbook",
    "generations/role",
]


def _config_with_chatbot(provider: str) -> str:
    """Every pipeline served by `provider`, except the chatbot which stays on http."""
    config = json.loads(mock_config(provider))
    config["ModelPipelineChatBot"] = json.loads(mock_config("http"))["ModelPipelineChatBot"]
    return json.dumps(config)


@override_settings(DEPLOYMENT_MODE="saas", WCA_SECRET_BACKEND_TYPE="dummy")
class WcaDisabledApiTestBase(
    APIVersionTestCaseBase, WisdomAppsBackendMocking, WisdomServiceAPITestCaseBaseOIDC
):
    def use_model_mesh_config(self, config: str):
        with override_settings(ANSIBLE_AI_MODEL_MESH_CONFIG=config):
            factory = ModelPipelineFactory()
        patcher = patch.object(apps.get_app_config("ai"), "_pipeline_factory", factory)
        patcher.start()
        self.addCleanup(patcher.stop)

    def authenticate(self):
        self.client.force_authenticate(user=self.user)

    def assert_gone(self, response):
        self.assertEqual(response.status_code, HTTPStatus.GONE, response.content)
        self.assertEqual(response.json()["code"], GONE_CODE)


@override_settings(WCA_PIPELINE_ENABLED=False)
class TestWcaDisabledManagementEndpoints(WcaDisabledApiTestBase):
    """The WCA endpoints are gone whatever the model mesh configuration is."""

    def _assert_all_gone(self):
        self.authenticate()
        with patch.object(AiConfig, "get_wca_secret_manager") as get_secret_manager:
            for name, methods in MANAGEMENT_ENDPOINTS:
                for method in methods:
                    with self.subTest(endpoint=name, method=method):
                        response = getattr(self.client, method)(self.api_version_reverse(name))
                        self.assert_gone(response)
        get_secret_manager.assert_not_called()

    def test_gone_with_a_wca_configuration(self):
        self.use_model_mesh_config(mock_config("wca"))
        self._assert_all_gone()

    def test_gone_with_an_incomplete_wca_configuration(self):
        self.use_model_mesh_config(json.dumps({"MetaData": {"provider": "wca"}}))
        self._assert_all_gone()

    def test_gone_with_no_wca_configuration(self):
        self.use_model_mesh_config(mock_config("http"))
        self._assert_all_gone()

    def test_gone_without_any_model_mesh_configuration(self):
        self.use_model_mesh_config("{}")
        self._assert_all_gone()

    def test_unauthenticated_requests_are_still_unauthorized(self):
        for name, methods in MANAGEMENT_ENDPOINTS:
            with self.subTest(endpoint=name):
                response = self.client.get(self.api_version_reverse(name))
                self.assertEqual(response.status_code, HTTPStatus.UNAUTHORIZED)


class TestWcaDisabledManagementEndpointsV1(TestWcaDisabledManagementEndpoints):
    api_version = "v1"


@override_settings(WCA_PIPELINE_ENABLED=False)
class TestWcaDisabledAiEndpoints(WcaDisabledApiTestBase):
    """AI endpoints are gone only when their pipeline is served by WCA."""

    def _post(self, name: str):
        return self.client.post(self.api_version_reverse(name), {}, format="json")

    def test_gone_when_served_by_wca(self):
        for provider in ("wca", "wca-onprem"):
            with self.subTest(provider=provider):
                self.use_model_mesh_config(mock_config(provider))
                self.authenticate()
                with patch.object(AiConfig, "get_wca_secret_manager") as get_secret_manager:
                    for name in AI_ENDPOINTS:
                        with self.subTest(provider=provider, endpoint=name):
                            self.assert_gone(self._post(name))
                get_secret_manager.assert_not_called()

    def test_gone_with_an_incomplete_wca_configuration(self):
        self.use_model_mesh_config(
            json.dumps(
                {
                    "ModelPipelineCompletions": {"provider": "wca", "config": {}},
                    "ModelPipelinePlaybookGeneration": {"provider": "wca-onprem"},
                }
            )
        )
        self.authenticate()
        self.assert_gone(self._post("completions"))
        self.assert_gone(self._post("generations/playbook"))

    def test_only_the_wca_pipelines_are_gone(self):
        # Completions are served by WCA, content matching by another provider.
        config = json.loads(mock_config("wca"))
        config["ModelPipelineContentMatch"] = json.loads(mock_config("http"))[
            "ModelPipelineContentMatch"
        ]
        self.use_model_mesh_config(json.dumps(config))
        self.authenticate()
        self.assert_gone(self._post("completions"))
        self.assertNotEqual(self._post("contentmatches").status_code, HTTPStatus.GONE)

    def test_not_gone_when_served_by_another_provider(self):
        for provider in ("http", "wca-dummy"):
            with self.subTest(provider=provider):
                self.use_model_mesh_config(mock_config(provider))
                self.authenticate()
                for name in AI_ENDPOINTS:
                    with self.subTest(provider=provider, endpoint=name):
                        self.assertNotEqual(self._post(name).status_code, HTTPStatus.GONE)

    def test_chatbot_is_not_affected(self):
        self.use_model_mesh_config(_config_with_chatbot("wca"))
        self.authenticate()
        for name in ("chat", "streaming_chat"):
            with self.subTest(endpoint=name):
                try:
                    response = self._post(name)
                except NoReverseMatch:
                    continue  # not every endpoint exists in every API version
                self.assertNotEqual(response.status_code, HTTPStatus.GONE)

    def test_unauthenticated_requests_are_still_unauthorized(self):
        self.use_model_mesh_config(mock_config("wca"))
        for name in AI_ENDPOINTS:
            with self.subTest(endpoint=name):
                self.assertEqual(self._post(name).status_code, HTTPStatus.UNAUTHORIZED)


class TestWcaDisabledAiEndpointsV1(TestWcaDisabledAiEndpoints):
    api_version = "v1"


@override_settings(WCA_PIPELINE_ENABLED=True)
class TestWcaEnabledEndpointsAreNotGone(WcaDisabledApiTestBase):
    """With the pipeline enabled (the default) no endpoint answers 410."""

    def test_nothing_is_gone(self):
        self.use_model_mesh_config(mock_config("wca"))
        self.authenticate()
        for name, methods in MANAGEMENT_ENDPOINTS:
            for method in methods:
                with self.subTest(endpoint=name, method=method):
                    response = getattr(self.client, method)(self.api_version_reverse(name))
                    self.assertNotEqual(response.status_code, HTTPStatus.GONE)
        for name in AI_ENDPOINTS:
            with self.subTest(endpoint=name):
                response = self.client.post(self.api_version_reverse(name), {}, format="json")
                self.assertNotEqual(response.status_code, HTTPStatus.GONE)
