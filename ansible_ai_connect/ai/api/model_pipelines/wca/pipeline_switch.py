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

"""Runtime switch for the WCA pipeline (``WCA_PIPELINE_ENABLED``).

While the pipeline is disabled the ``wca`` and ``wca-onprem`` providers are never used and the
WCA endpoints answer ``410 Gone``. ``wca-dummy`` is not affected.
"""

from django.conf import settings

WCA_PROVIDERS = frozenset({"wca", "wca-onprem"})


def wca_disabled() -> bool:
    return not settings.WCA_PIPELINE_ENABLED


def is_wca_provider(provider: str | None) -> bool:
    return provider in WCA_PROVIDERS
