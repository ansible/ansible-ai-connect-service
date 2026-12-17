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

"""Parsing of the ``WCA_PIPELINE_ENABLED`` switch.

Kept free of Django and of ``ansible_ai_connect.ai`` imports so that settings modules can use it
without a circular import.
"""

import logging

logger = logging.getLogger(__name__)

ENV_NAME = "WCA_PIPELINE_ENABLED"

_TRUE_VALUES = frozenset({"true", "1", "yes", "on"})
_FALSE_VALUES = frozenset({"false", "0", "no", "off"})


def parse_wca_pipeline_enabled(value: str | None) -> bool:
    """Return whether the WCA pipeline is enabled.

    Unset or empty means enabled, so that nothing changes for a deployment that does not set it.
    An unrecognised value also keeps WCA enabled (with a warning) rather than silently
    disabling a pipeline because of a typo.
    """
    if value is None or not value.strip():
        return True
    normalised = value.strip().lower()
    if normalised in _TRUE_VALUES:
        return True
    if normalised in _FALSE_VALUES:
        return False
    logger.warning(
        "Unrecognised value %r for %s; expected true or false. Keeping the WCA pipeline enabled.",
        value,
        ENV_NAME,
    )
    return True
