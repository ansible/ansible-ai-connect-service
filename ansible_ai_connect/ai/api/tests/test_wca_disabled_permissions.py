"""SaaS seat permissions while the WCA pipeline is disabled (WCA_PIPELINE_ENABLED=false)."""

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

from http import HTTPStatus
from unittest.mock import Mock, PropertyMock, patch

from django.test import override_settings

from ansible_ai_connect.ai.api.model_pipelines.tests import mock_config
from ansible_ai_connect.ai.api.permissions import (
    BlockUserWithoutSeatAndWCAReadyOrg,
    BlockUserWithSeatButWCANotReady,
    BlockWCANotReadyButTrialAvailable,
)
from ansible_ai_connect.ai.api.tests.test_wca_disabled_api import (
    AI_ENDPOINTS,
    WcaDisabledApiTestBase,
)
from ansible_ai_connect.test_utils import WisdomAppsBackendMocking
from ansible_ai_connect.users.models import User
from ansible_ai_connect.users.tests.test_users import create_user

CONTINUE = True
BLOCK = False


@override_settings(WCA_SECRET_BACKEND_TYPE="dummy", WCA_SECRET_DUMMY_SECRETS="")
class TestWcaReadinessPermissions(WisdomAppsBackendMocking):
    """A seated user of an org without a WCA key: blocked while WCA is enabled, let through
    while it is disabled (the views answer 410 for the requests that do need WCA)."""

    def setUp(self):
        super().setUp()
        self.user = create_user(provider="oidc")
        self.request = Mock()
        self.request.user = self.user
        self.seat = patch.object(
            User, "rh_user_has_seat", new_callable=PropertyMock, return_value=True
        )
        self.seat.start()

    def tearDown(self):
        self.seat.stop()
        self.user.delete()
        super().tearDown()

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_seated_user_is_blocked_while_wca_is_enabled(self):
        self.assertEqual(
            BlockUserWithSeatButWCANotReady().has_permission(self.request, None), BLOCK
        )

    @override_settings(WCA_PIPELINE_ENABLED=False)
    def test_seated_user_is_allowed_while_wca_is_disabled(self):
        for permission in (
            BlockUserWithSeatButWCANotReady,
            BlockUserWithoutSeatAndWCAReadyOrg,
            BlockWCANotReadyButTrialAvailable,
        ):
            with self.subTest(permission=permission.__name__):
                self.assertEqual(permission().has_permission(self.request, None), CONTINUE)


@override_settings(WCA_SECRET_DUMMY_SECRETS="")
class TestWcaDisabledSaasRequests(WcaDisabledApiTestBase):
    """Requests served by a non-WCA provider must not be 403 for a seated user."""

    def setUp(self):
        super().setUp()
        seat = patch.object(User, "rh_user_has_seat", new_callable=PropertyMock, return_value=True)
        seat.start()
        self.addCleanup(seat.stop)

    def _statuses(self, provider):
        self.use_model_mesh_config(mock_config(provider))
        self.authenticate()
        return {
            name: self.client.post(self.api_version_reverse(name), {}, format="json").status_code
            for name in AI_ENDPOINTS
        }

    @override_settings(WCA_PIPELINE_ENABLED=False)
    def test_not_forbidden_when_served_by_another_provider(self):
        for provider in ("http", "wca-dummy"):
            with self.subTest(provider=provider):
                for name, status in self._statuses(provider).items():
                    self.assertNotIn(status, (HTTPStatus.FORBIDDEN, HTTPStatus.GONE), name)
