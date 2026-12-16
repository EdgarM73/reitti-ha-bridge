"""Positions within the configured tolerance count as unchanged (GPS jitter)."""

from unittest.mock import patch

from homeassistant.data_entry_flow import FlowResultType

from custom_components.reitti_tracker.const import CONF_SAME_DISTANCE

from .test_push import URL, _setup

TRACKER = "device_tracker.iphone13"
MONO = "custom_components.reitti_tracker.time.monotonic"

# _setup reports 48.2 / 11.5. At this latitude 0.00001° is about 1.1 m north.
LAT, LON = 48.2, 11.5
M = 0.00001 / 1.112  # one meter in degrees of latitude


async def _move(hass, lat, lon=LON):
    hass.states.async_set(TRACKER, "not_home", {"latitude": lat, "longitude": lon})
    await hass.async_block_till_done()


async def _setup_with(hass, aioclient_mock, meters=None):
    entry = await _setup(hass, aioclient_mock)
    if meters is not None:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SAME_DISTANCE: meters}
        )
        await hass.async_block_till_done()
        entry = hass.config_entries.async_get_entry(entry.entry_id)
    return entry, len(aioclient_mock.mock_calls)


async def test_jitter_within_default_tolerance_is_not_sent(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock)
    await _move(hass, LAT + 2 * M)
    await _move(hass, LAT - 2.5 * M)
    assert len(aioclient_mock.mock_calls) == n


async def test_movement_beyond_tolerance_is_sent(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock)
    await _move(hass, LAT + 5 * M)
    assert len(aioclient_mock.mock_calls) == n + 1
    assert aioclient_mock.mock_calls[-1][2]["lat"] == LAT + 5 * M


async def test_small_steps_add_up(hass, aioclient_mock):
    """Measured from the last sent point, not from the last report."""
    _, n = await _setup_with(hass, aioclient_mock)
    await _move(hass, LAT + 2 * M)
    await _move(hass, LAT + 4 * M)  # 2 m from the last report, 4 m from the last point
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_jitter_is_repeated_after_idle_interval(hass, aioclient_mock):
    entry, n = await _setup_with(hass, aioclient_mock)
    await _move(hass, LAT + 2 * M)
    assert len(aioclient_mock.mock_calls) == n
    with patch(MONO, return_value=1e9):
        await entry.runtime_data.push()
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_configured_tolerance(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock, meters=10)
    await _move(hass, LAT + 8 * M)
    assert len(aioclient_mock.mock_calls) == n
    await _move(hass, LAT + 12 * M)
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_zero_tolerance_compares_exactly(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock, meters=0)
    await _move(hass, LAT + 0.5 * M)
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_options_flow_stores_tolerance(hass, aioclient_mock):
    entry, _ = await _setup_with(hass, aioclient_mock)
    aioclient_mock.get(URL, status=200)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] == FlowResultType.FORM
    assert r["data_schema"]({})[CONF_SAME_DISTANCE] == 3.0
    r = await hass.config_entries.options.async_configure(
        r["flow_id"],
        {
            "url": URL,
            "api_key": "tok",
            "enable_push": True,
            "interval_seconds": 30,
            "idle_interval_seconds": 300,
            CONF_SAME_DISTANCE: 7.5,
        },
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_SAME_DISTANCE] == 7.5
