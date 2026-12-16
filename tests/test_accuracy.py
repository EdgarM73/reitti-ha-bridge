"""Positions with a large accuracy radius are dropped if a limit is set."""

from unittest.mock import patch

from homeassistant.data_entry_flow import FlowResultType

from custom_components.reitti_tracker.const import CONF_MAX_ACCURACY

from .test_push import URL, _setup

TRACKER = "device_tracker.iphone13"
MONO = "custom_components.reitti_tracker.time.monotonic"


async def _setup_with(hass, aioclient_mock, limit=None):
    entry = await _setup(hass, aioclient_mock)  # first point: accuracy 5 m
    if limit is not None:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_MAX_ACCURACY: limit}
        )
        await hass.async_block_till_done()
        entry = hass.config_entries.async_get_entry(entry.entry_id)
    return entry, len(aioclient_mock.mock_calls)


async def _report(hass, lat, accuracy):
    attrs = {"latitude": lat, "longitude": 11.5}
    if accuracy is not None:
        attrs["gps_accuracy"] = accuracy
    hass.states.async_set(TRACKER, "not_home", attrs)
    await hass.async_block_till_done()


async def test_filter_off_by_default(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock)
    await _report(hass, 48.21, 500)
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_inaccurate_position_is_dropped(hass, aioclient_mock):
    entry, n = await _setup_with(hass, aioclient_mock, limit=50)
    await _report(hass, 48.21, 100)
    assert len(aioclient_mock.mock_calls) == n
    pusher = entry.runtime_data
    assert pusher.filtered == 1 and pusher.last_filtered_accuracy == 100
    status = hass.states.get("sensor.mock_title_status")  # MockConfigEntry title
    assert status.attributes["filtered_points"] == 1


async def test_accurate_position_is_sent(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock, limit=50)
    await _report(hass, 48.21, 50)  # exactly at the limit is fine
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_position_without_accuracy_is_sent(hass, aioclient_mock):
    _, n = await _setup_with(hass, aioclient_mock, limit=50)
    await _report(hass, 48.21, None)
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_same_report_is_counted_once(hass, aioclient_mock):
    """The interval timer checks the same dropped report again: no double count."""
    entry, n = await _setup_with(hass, aioclient_mock, limit=50)
    await _report(hass, 48.21, 100)
    with patch(MONO, return_value=1e9):
        await entry.runtime_data.push()
        await entry.runtime_data.push()
    assert entry.runtime_data.filtered == 1
    assert len(aioclient_mock.mock_calls) == n


async def test_dropped_outlier_does_not_move_the_anchor(hass, aioclient_mock):
    """After a dropped outlier, a good fix back home is still 'unchanged'."""
    _, n = await _setup_with(hass, aioclient_mock, limit=50)
    await _report(hass, 48.21, 100)  # ~1 km away, coarse: dropped
    await _report(hass, 48.2, 5)  # back at the last sent point
    assert len(aioclient_mock.mock_calls) == n


async def test_push_now_sends_regardless(hass, aioclient_mock):
    entry, n = await _setup_with(hass, aioclient_mock, limit=50)
    await _report(hass, 48.21, 100)
    await entry.runtime_data.push(force=True)
    assert len(aioclient_mock.mock_calls) == n + 1


async def test_options_flow_stores_limit(hass, aioclient_mock):
    entry, _ = await _setup_with(hass, aioclient_mock)
    aioclient_mock.get(URL, status=200)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["data_schema"]({})[CONF_MAX_ACCURACY] == 0
    r = await hass.config_entries.options.async_configure(
        r["flow_id"],
        {
            "url": URL,
            "api_key": "tok",
            "enable_push": True,
            "interval_seconds": 30,
            "idle_interval_seconds": 300,
            "same_position_meters": 3,
            CONF_MAX_ACCURACY: 75,
        },
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_MAX_ACCURACY] == 75
