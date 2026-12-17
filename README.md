# Reitti Tracker

[![Validate](https://github.com/EdgarM73/reitti-ha-bridge/actions/workflows/validate.yaml/badge.svg)](https://github.com/EdgarM73/reitti-ha-bridge/actions/workflows/validate.yaml)
![Marketplace: custom repository](https://img.shields.io/badge/Marketplace-custom_repository-orange.svg)

Pushes the position of a Home Assistant `device_tracker` to a [Reitti](https://github.com/dedicatedcode/reitti)
server via its OwnTracks ingest endpoint (`/api/v1/ingest/owntracks`).

Useful if the Home Assistant Companion App already tracks your phone and you want
that location history in Reitti without running a second tracking app.

## Install

### Marketplace (custom repository)
The Marketplace is what HACS became in Home Assistant 2026.11.

1. Settings → Marketplace → add `https://github.com/EdgarM73/reitti-ha-bridge` as a custom repository,
   category *Integration*. Adding a custom repository needs a connected GitHub account.
2. Install *Reitti Tracker*, restart Home Assistant.
3. Settings → Devices & services → Add integration → *Reitti Tracker*.

Every change to the integration is published as a beta (pre-release). To get betas, turn on beta
versions for this repository in the Marketplace; otherwise only stable releases are offered.

### Manual
Copy `custom_components/reitti_tracker` into your Home Assistant `config/custom_components/` folder and restart.

## Setup
- **URL**: address of your Reitti server, e.g. `https://reitti.example.com` or `http://reitti.local:8080`
- **API token**: created in Reitti (Settings → API tokens). The token must have a **device attached**,
  otherwise Reitti answers with HTTP 500 (`Token has no device attached`).
- **Device tracker**: the entity whose position is forwarded

Options (changeable later):
- enable/disable pushing, URL and token
- **Check interval** (default 30 s): how often the tracker is checked. A changed position is also sent on every state change.
- **Interval when position unchanged** (default 300 s): minimum time between two reports while the position has not changed.
- **Tolerance for the same position** (default 3 m): a new position at most this far from the last
  reported point counts as unchanged, so GPS jitter of a phone lying still does not cause extra reports.
  It is measured from the last reported point, so slow movement in small steps still adds up.
  0 compares the coordinates exactly.
- **Maximum inaccuracy** (default 0 = off): positions whose accuracy radius (`gps_accuracy`) is larger
  than this are not sent and do not count as movement. Phones mix precise GPS fixes with coarse network
  positions of 100 m and more; those scatter the timeline in Reitti. `push_now` sends regardless.
  The Status sensor counts the dropped reports in its attributes (`filtered_points`, `last_filtered_accuracy`).
  A limit of about 50 m keeps GPS fixes and drops network positions; check the `gps_accuracy`
  attribute of your tracker in the history to see which values your phone reports.

## What is sent
Positions are filtered first: a position worse than *Maximum inaccuracy* is dropped (if the option is set),
and a position within the *Tolerance for the same position* counts as unchanged.

Each point carries latitude, longitude, altitude, accuracy and a timestamp. The timestamp is the
moment the tracker reported the position to Home Assistant (Home Assistant does not know the time of
the GPS fix itself); repeated reports of an unchanged position use the current time.
If the last report showed movement (speed of 1 m/s or more) and the tracker then stays silent, the position is
not repeated for up to 15 minutes, because it is stale and the device has already moved on.
If the tracker provides them, battery level (`batt`), speed in km/h (`vel`), course (`cog`) and
vertical accuracy (`vac`) are added. Reitti currently stores position, altitude, accuracy and time only.

## Buffering
Every point is buffered until Reitti has accepted it. If Reitti is down or rejects the push,
points are kept (up to 10 000, also across Home Assistant restarts) and delivered later in order
with their original timestamp. Retries run on their own timer, independent of the check interval, and back off from 30 s up to 10 min; `push_now` retries immediately.
The log warns once per outage and then every 30 minutes.

## Sensors
| Sensor | Description |
|---|---|
| Status | `ok`, `unreachable`, `rejected` or `auth_failed`; attributes: last error, and with *Maximum inaccuracy* set the number of dropped positions since start (`filtered_points`) and the accuracy of the last one (`last_filtered_accuracy`) |
| Last successful push | time Reitti last accepted a point |
| Buffered points | points waiting for delivery |

If Reitti answers 401/403, Home Assistant asks for a new API token (re-authentication).

## Services
| Service | Description |
|---|---|
| `reitti_tracker.push_now` | Sends the current position immediately. |

## Troubleshooting
- *Reitti rejected push: 500* → attach a device to the API token in Reitti.
- *Could not reach Reitti* → check URL, reverse proxy and that Home Assistant can reach the host.
- *Fewer points than expected / gaps in Reitti* → check *Maximum inaccuracy*: if `filtered_points` grows
  quickly, the limit is too strict for your phone (indoors many phones report 100 m or more). Raise it or set 0.
- Enable debug logging for `custom_components.reitti_tracker` to see every pushed payload.

## Development
Home Assistant core needs Linux, so on Windows use WSL.

```bash
scripts/setup_wsl_env.sh   # venv with Home Assistant + pytest plugin
scripts/run_tests.sh       # tests with a mocked Reitti server
scripts/run_ha.sh          # local Home Assistant with this integration
```

Optional live tests against a real Reitti instance: put `REITTI_URL` and `REITTI_TOKEN` into
`~/.reitti-live.env`. They send real location points; the simulated bike ride additionally needs `REITTI_LIVE_RIDE=1`.

## License
MIT
