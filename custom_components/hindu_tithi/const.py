"""Constants for the Hindu Tithi Calendar integration."""

from pathlib import Path

from .tithi_data import DayMeasure, KshayaRule, VriddhiRule

DOMAIN = "hindu_tithi"
DEVICE_NAME = "Hindu Calendar"
DATA_FILE = Path(__file__).parent / "data" / "tithis.json"

CONF_TRACKED_TITHIS = "tracked_tithis"
CONF_KSHAYA_RULE = "kshaya_rule"
CONF_VRIDDHI_RULE = "vriddhi_rule"
CONF_DAY_MEASURE = "day_measure"

# Tithi numbers are stored as strings because selectors return strings.
DEFAULT_OPTIONS = {
    CONF_TRACKED_TITHIS: ["30", "15", "11", "26"],  # Amavasya, Purnima, both Ekadasis
    CONF_KSHAYA_RULE: KshayaRule.MOST_OF_DAY.value,
    CONF_VRIDDHI_RULE: VriddhiRule.MOST_OF_DAY.value,
    CONF_DAY_MEASURE: DayMeasure.CIVIL.value,
}
