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

"""Organizations and the home page need no WCA secret manager while WCA is disabled."""

from unittest.mock import patch

from django.apps import apps
from django.test import override_settings
from django.urls import reverse

from ansible_ai_connect.ai.apps import AiConfig
from ansible_ai_connect.organizations.models import Organization
from ansible_ai_connect.test_utils import WisdomServiceAPITestCaseBaseOIDC


class TestOrganizationApiKeyWhenWcaIsDisabled(WisdomServiceAPITestCaseBaseOIDC):

    def setUp(self):
        super().setUp()
        self.organization = Organization.objects.get_or_create(id=1)[0]

    @override_settings(WCA_PIPELINE_ENABLED=False)
    def test_no_api_key_and_no_secret_manager(self):
        with patch.object(
            AiConfig, "get_wca_secret_manager", side_effect=RuntimeError("no credentials")
        ) as get_secret_manager:
            self.assertFalse(Organization.objects.get(id=1).has_api_key)
        get_secret_manager.assert_not_called()

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_secret_manager_still_used_while_enabled(self):
        with patch.object(AiConfig, "get_wca_secret_manager") as get_secret_manager:
            get_secret_manager.return_value.secret_exists.return_value = True
            self.assertTrue(Organization.objects.get(id=1).has_api_key)
        get_secret_manager.assert_called_once()

    @override_settings(WCA_PIPELINE_ENABLED=False)
    def test_home_view_does_not_create_the_secret_manager(self):
        self.client.force_login(self.user)
        with patch.object(
            apps.get_app_config("ai").__class__,
            "get_wca_secret_manager",
            side_effect=RuntimeError("no credentials"),
        ) as get_secret_manager:
            response = self.client.get(reverse("home"))
        get_secret_manager.assert_not_called()
        self.assertEqual(response.status_code, 200)
