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

"""The WCA secret manager is never reached while the WCA pipeline is disabled."""

from unittest.mock import patch

from django.test import override_settings

from ansible_ai_connect.ai.apps import AiConfig
from ansible_ai_connect.healthcheck.backends import AWSSecretManagerHealthCheck
from ansible_ai_connect.test_utils import WisdomTestCase


@override_settings(ENABLE_HEALTHCHECK_SECRET_MANAGER=True)
class TestSecretManagerHealthCheckWhenWcaIsDisabled(WisdomTestCase):

    def _run(self) -> AWSSecretManagerHealthCheck:
        check = AWSSecretManagerHealthCheck()
        check.run_check()
        return check

    @override_settings(WCA_PIPELINE_ENABLED=False)
    def test_not_checked_and_never_fails(self):
        # Even if the secret manager would fail (no credentials), nothing is reported.
        with patch.object(
            AiConfig, "get_wca_secret_manager", side_effect=RuntimeError("no credentials")
        ) as get_secret_manager:
            check = self._run()
        get_secret_manager.assert_not_called()
        self.assertEqual(check.errors, [])
        self.assertEqual(check.pretty_status(), "disabled")

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_still_checked_while_enabled(self):
        with patch.object(AiConfig, "get_wca_secret_manager") as get_secret_manager:
            check = self._run()
        get_secret_manager.assert_called_once()
        self.assertEqual(check.errors, [])
        self.assertEqual(check.pretty_status(), "ok")

    @override_settings(WCA_PIPELINE_ENABLED=True)
    def test_failures_are_still_reported_while_enabled(self):
        with patch.object(
            AiConfig, "get_wca_secret_manager", side_effect=RuntimeError("no credentials")
        ):
            check = self._run()
        self.assertEqual(len(check.errors), 1)

    @override_settings(WCA_PIPELINE_ENABLED=True, ENABLE_HEALTHCHECK_SECRET_MANAGER=False)
    def test_disabled_by_its_own_setting(self):
        with patch.object(AiConfig, "get_wca_secret_manager") as get_secret_manager:
            check = self._run()
        get_secret_manager.assert_not_called()
        self.assertEqual(check.pretty_status(), "disabled")
