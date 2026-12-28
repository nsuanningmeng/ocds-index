import json
import time
import traceback
from pathlib import Path

import pytest
from click.testing import CliRunner

from ocdsindex.__main__ import main


def test_extension_explorer():
    result = CliRunner().invoke(main, ["extension-explorer", str(Path("tests", "fixtures", "extensions.json"))])

    assert result.exit_code == 0, traceback.print_exception(*result.exc_info)
    assert json.loads(result.output) == {
        "base_url": "https://extensions.open-contracting.org",
        "created_at": pytest.approx(time.time(), abs=2),
        "documents": {
            "en": [
                {
                    "url": "https://extensions.open-contracting.org/en/extensions/location/master/",
                    "title": "Location",
                    "text": "Use addresses and coordinates.\nExample\nSet latitude.",
                },
                {
                    "url": "https://extensions.open-contracting.org/en/extensions/lots/1.1/",
                    "title": "Lots",
                    "text": "Group items into lots.",
                },
            ],
            "es": [
                {
                    "url": "https://extensions.open-contracting.org/es/extensions/location/master/",
                    "title": "Ubicación",
                    "text": "Usa las coordenadas.",
                },
            ],
        },
    }
