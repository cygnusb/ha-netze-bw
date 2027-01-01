"""The Home Assistant test helpers, from whichever package is installed.

`pytest-homeassistant` is Home Assistant's own package and exists since
2026.12. The minimum version in CI predates it and still uses the community
package `pytest-homeassistant-custom-component`, which has the same helpers.
"""

try:
    from pytest_homeassistant.components.recorder.common import async_wait_recording_done
except ModuleNotFoundError:
    from pytest_homeassistant_custom_component.components.recorder.common import (
        async_wait_recording_done,
    )

__all__ = ["async_wait_recording_done"]
