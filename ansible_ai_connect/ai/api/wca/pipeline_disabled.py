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

"""410 Gone for the endpoints that depend on WCA while the WCA pipeline is disabled
(WCA_PIPELINE_ENABLED=false).

This is a view mixin rather than a permission class on purpose: it leaves every view's
``permission_classes`` untouched, and it can be removed with the rest of the WCA code.
"""

from django.apps import apps
from rest_framework.views import APIView

from ansible_ai_connect.ai.api.exceptions import WcaPipelineDisabledException
from ansible_ai_connect.ai.api.model_pipelines.wca.pipeline_switch import (
    is_wca_provider,
    wca_disabled,
)


class WcaPipelineDisabledMixin(APIView):
    # Not a docstring: drf-spectacular would copy it into the OpenAPI descriptions.
    # Answer `410 Gone` to authenticated callers while the WCA pipeline is disabled.
    #
    # `wca_pipeline_type` names the model pipeline the view relies on. When it is `None` (the
    # WCA management endpoints) the view is gone whenever the WCA pipeline is disabled.
    # Otherwise the
    # view is gone only if that pipeline is configured with a WCA provider, so endpoints served by
    # any other provider, including `wca-dummy`, keep working.
    #
    # Unauthenticated requests are left to the normal authentication handling, so they still get
    # their usual 401/403.

    wca_pipeline_type = None

    def check_permissions(self, request):
        if wca_disabled() and self._depends_on_wca() and self._is_authenticated(request):
            raise WcaPipelineDisabledException()
        super().check_permissions(request)

    @staticmethod
    def _is_authenticated(request) -> bool:
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated)

    def _depends_on_wca(self) -> bool:
        if self.wca_pipeline_type is None:
            return True
        provider = apps.get_app_config("ai").get_configured_provider(self.wca_pipeline_type)
        return is_wca_provider(provider)
