# Changelog

All notable changes to this Home Assistant SearXNG App are documented here.

## 1.4.2

### Fixed
- Run the MQTT entity monitor under UID/GID 65534, separate from the SearXNG
  web process.
- Migrate the legacy MQTT engine cache without following symlinks and without
  later `chown` or `chmod` operations inside the monitor-owned state directory.
- Protect the SearXNG virtual environment from modification by the web process
  and execute root Python helpers with isolated mode or a restricted
  environment where required.
- Restore settings generation compatibility by removing isolated mode from the
  settings helper and explicitly retaining the script directory in `sys.path`.
- Remove the recursive `chown` on the private Valkey data directory and use a
  dedicated `/run/searxng-monitor/` location for monitor options.
- Normalize and document line endings for shell, Python, YAML and Docker files.

### Changed
- Update searxng/searxng image from 2026-11-23 to 2026-12-12 @[Rog294super](https://github.com/Rog294super)
- Update searxng/searxng image from 2026-12-12 to 2026-12-26 @[Rog294super](https://github.com/Rog294super)
- Update valkey/valkey from 9.2.0 to 9.2.2 @[Dependabot](https://github.com/apps/dependabot) ([#13](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/13)).
- Bump valkey/valkey from sha256:1789cb9 to sha256:4f4df43 @[Dependabot](https://github.com/apps/dependabot)
- Update pyyaml from 6.0.4 to 6.0.5 @[Dependabot](https://github.com/apps/dependabot) ([#15](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/15))
- Validate trusted proxy CIDR values strictly and preserve SearXNG limiter
  defaults when no trusted proxies are configured. Existing host bits in
  CIDR values such as `10.0.0.7/24` are now rejected instead of silently
  normalized; use `10.0.0.0/24` or `/32` for a single proxy.
- Warn about known non-upstream engine names and correct the English and Dutch
  UI labels and engine lists.
- Add workflow concurrency and timeout limits for publish jobs.
- Scan amd64 image dependencies with `pip-audit`, remove unnecessary publish
  OIDC permissions, and record the CI and image Python versions.
- Add licensing information for this MIT project and the AGPL-3.0-only
  SearXNG component.

## 1.4.1

### Fixed
- Provide the monitor with a private, least-privilege copy of its required app
  options instead of reading Home Assistant's protected `/data/options.json`.
- Configure SearXNG's `general.contact_url` so engines that require it can
  initialize.
- Store the MQTT engine cache in a dedicated directory writable only by the
  unprivileged monitor, migrating the existing cache on startup.

### Changed
- Added separate opt-in settings for CSV and RSS search formats; these are disabled by default. @[Rog294super](https://github.com/Rog294super)
- Exit cleanly after handling SIGTERM or SIGINT so Supervisor does not report exit code 143. @[Rog294super](https://github.com/Rog294super)
- Use the multi-architecture GHCR manifest so Supervisor pulls one image name
  for both supported architectures. @[Rog294super](https://github.com/Rog294super)
- Set `org.opencontainers.image.source` to the Public repository. @[Rog294super](https://github.com/Rog294super)
- Changed the default value for `enable_json_api` to `false` for safety reasons for when app is exposed to WAN.
- Update searxng/searxng image from 2026-11-1 to 2026-11-2 @[Rog294super](https://github.com/Rog294super)
- Update searxng/searxng image from 2026-11-2 to 2026-11-20 @[Rog294super](https://github.com/Rog294super)
- Update searxng/searxng image from 2026-11-20 to 2026-11-23 @[Rog294super](https://github.com/Rog294super)
- Update valkey/valkey from 9.1.2 to 9.1.3 (Pre-release) @[Dependabot](https://github.com/apps/dependabot) ([#5](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/5))
- Update valkey/valkey from 9.1.2 to 9.2.0 @[Dependabot](https://github.com/apps/dependabot) ([#7](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/7))
- Update paho-mqtt from 2.1.0 to 2.2.0 @[Dependabot](https://github.com/apps/dependabot) ([#6](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/6))
- Update pyyaml from 6.0.3 to 6.0.4 @[Dependabot](https://github.com/apps/dependabot) ([#9](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/9))

## 1.4.0

### Breaking changes
- The configurable runtime port was removed and the app now always uses port
  `18080`. Users with a custom port must update bookmarks, reverse proxies, and
  automations.
- Automatic updates from 1.3.x are intentionally blocked so users can read this
  entry before upgrading.
- Deprecated legacy `disabled_engines` and `engines` configurations are no longer shown in the app schema, while remaining supported for existing installations.

### Added
- Added Home Assistant app metadata validation and a non-publishing BuildKit
  image build for `amd64` and `aarch64` to CI.
- Added an optional rate limiter backed by a private Valkey instance managed
  by the app. No separate Valkey app or service configuration is required.
- Added the `enable_json_api` option to allow the JSON search API to be
  disabled while keeping the HTML interface available.
- Added an MQTT TLS connection when the Supervisor MQTT service requests SSL.

### Changed
- Removed the configurable runtime port and fixed the app's internal port at
  `18080` to keep the Home Assistant UI link, watchdog, and generated
  settings consistent.
- Strengthened `base_url` validation to reject credentials, query strings,
  fragments, malformed hosts, and double-slash paths.
- Updated the documentation and translations to match the current app
  configuration and options.
- Made MQTT engine state writes atomic and cleaned up removed discovery and
  state topics by publishing empty retained messages.
- Redacted invalid `base_url` values from startup warnings to prevent credentials
  from appearing in app logs.
- Enforced the fixed port `18080` in the startup script and statistics monitor,
  including when old installations retain a removed `port` option.
- Added an explicit `Disabled` autocomplete option and made it the default;
  users can select a provider to enable suggestions.
- Run the SearXNG web process as the unprivileged `searxng` user and restart
  the statistics monitor if it exits unexpectedly.
- Validate MQTT topic prefixes and sanitize the broker client ID derived from
  the instance name.
- Corrected response-time reporting to match SearXNG's average-time gauge.
- Pinned the CI Python version; CI builds `amd64` and `aarch64` images.
- Update searxng/searxng image from 2026-10-29 to 2026-11-1


### Fixed
- Fixed reproducible dependency installation by pinning the Python dependency
  hashes used by CI and the image build.

## 1.3.1

### Changed
- Translations recarding base_url corrected for better explanations.
- Update searxng from 2026.10.02 to 2026.10.11 @[Rog294super](https://github.com/Rog294super)
- Update searxng to 2026.10.19 @[Dependabot](https://github.com/apps/dependabot) ([#1](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/1))
- Update searxng to 2026.10.29 @[Rog294super](https://github.com/Rog294super)
- Update actions/setup-python to 7.1.0 @[Dependabot](https://github.com/apps/dependabot) ([#2](https://github.com/Rog294super/Home-Assistant-APP-Searxng/pull/2))

## 1.3.0

### Message DEV
**LEGACY ENGINES**: Legacy `engines` and `disabled_engines` settings remain
  supported for existing installations. New installations should use the
  per-category `disabled_engines_<category>` settings.

### Added
- Extracted complete SearXNG settings generation from `run.sh` into a tested
  Python module, including coverage for legacy settings and the single `search`
  mapping.
- Added Dependabot updates for the Docker base image, Python dependencies, and
  GitHub Actions.

### Changed
- Added a startup sanity check for the `base_url` option. Values without an
  `http://` or `https://` prefix, or with a malformed double-slash path,
  are now rejected with a clear warning in the logs instead of silently
  starting SearXNG with a broken base URL that can trigger CSRF and redirect
  issues in the browser.
- The `autocomplete` provider is now selected from a dropdown.
- The default `base_url` is now empty. New installations use SearXNG's upstream
  engine defaults; saved legacy engine settings remain available when no
  category override is set.
- MQTT credentials are fetched by the monitor directly from Supervisor with
  retries. SearXNG starts without waiting for MQTT, and the credentials are no
  longer exported into the Granian process. MQTT is requested as optional.
- MQTT statistics are marked as diagnostic; per-engine sensors are disabled
  by default and expire after three polling intervals. The response-time
  sensor is now named Median Response Time, obsolete discovery `object_id` is
  removed, and the existing entity ID is retained.
- Updated Home Assistant metadata with application startup, an MQTT `want`
  dependency, and a health watchdog. Removed the unused writable configuration
  mapping and unnecessary Supervisor API permission.
- Pinned the SearXNG base image by multi-architecture digest and `paho-mqtt`
  to version 2.1.0. Added the required Home Assistant Docker labels.
- Added LF line endings for shell scripts.

### Fixed
- Redacted `secret_key` and `open_metrics` from startup logs and restricted
  permissions on generated secrets and settings files.
- Added graceful SIGTERM/SIGINT cleanup, including retained MQTT offline status.
- Added a warning in the documentation not to expose the unauthenticated search
  service directly to the internet.

### Upgrade notes
- Version 1.3.0 is marked as breaking and requires a manual update. If metrics
  are disabled, SearXNG still starts; stats entities remain unavailable until
  the metrics endpoint is enabled again.
- The legacy `engines` and `disabled_engines` options remain supported for now,
  and per-category settings take precedence. Move saved engine choices to the
  category fields when convenient.

## 1.2.1

### Added
- Added per-category disabled-engine fields while retaining the existing
  `disabled_engines` list and `engines` switches for compatibility.

### Fixed
- The statistics monitor no longer restarts when stats entities are disabled.
- Disabling metrics while stats entities are enabled now skips the monitor
  without stopping the SearXNG search service.

## 1.2.0

### Added
- **MQTT Discovery**: Statistics sensors are published with retained discovery and state messages.
  - Added configurable discovery prefix and state topic prefix; broker host, port, 
    and credentials are supplied automatically by HAOS.
  - Added `enable_mqtt_discovery` configuration option to enable/disable MQTT Discovery
    (default: enabled).
  - Added MQTT availability with an `online` state and retained Last Will `offline` state.
  - Per-engine discovery topics are stable and stale engine configurations are cleared.
  - MQTT broker connection details are obtained automatically from the HAOS `mqtt:need` service.
  - Added translations for `enable_mqtt_discovery`.
- **Home Assistant Entity Registration**: Automatic registration of SearXNG statistics as Home Assistant entities (sensor platforms).
  - New `enable_stats_entities` configuration option to enable/disable entity registration 
    (default: enabled).
  - Entities created include: total requests, average response time, engine count, and per-engine
    statistics.
  - Entity monitor runs as a background service alongside SearXNG, similar to other HA integrations.
  - Entities can be used in Home Assistant automations, dashboards, and templates.
  - Added comprehensive documentation for entity usage and troubleshooting.
  - Added optional `disabled_engines` configuration for explicitly disabling
    SearXNG engines while preserving upstream defaults for all other engines.
  - Added translations for `enable_stats_entities` and `disabled_engines`.

### Changed
- Modified `run.sh` to start both SearXNG and the MQTT statistics monitor service.
- Removed direct Home Assistant Core API entity registration; 
  MQTT Discovery is now the primary and only registration path.
- Entity polling uses a fixed 60-second interval; dashboard and Recorder
  refresh behavior remains controlled by Home Assistant.
- `run.sh` now uses `disabled_engines` only when the list is non-empty.
- Existing `engines` configuration remains supported for backwards
  compatibility and is used when `disabled_engines` is empty or absent.
- The legacy `engines` configuration will not be considered for deprecation
  before version 1.4.0.
- `Icon.png` changed to size: 128 x 128.
- `Logo.png` added with size 256 x 256


## 1.1.0

### Fixed
- Use the current `SUPERVISOR_TOKEN` environment variable for Home Assistant
  Core API entity registration.
- Store a separately generated password for the authenticated metrics endpoint
  instead of reusing SearXNG's `server.secret_key`.
- Add an `enable_metrics` option and use POSIX-compatible shell redirections.
- URL-encode entity IDs before sending Home Assistant API requests.
- Fixed a bug where `settings.yml` ended up with two top-level `search:` keys
  (one from the template for `safesearch`/`formats`, one appended for
  `autocomplete`). YAML doesn't merge duplicate keys, so the second one
  silently replaced the first — `safesearch` and the JSON API (`formats`)
  were being dropped on every boot where `autocomplete` was set, which is
  the default. Settings generation is now a single Python dict dumped once,
  so this class of bug can't happen again.
- `brave` and `wikidata` were still hardcoded into the `run.sh` engine loop
  even after being intentionally removed from `config.yaml`/`schema`/
  translations (see 1.0.9 notes below). They were silently force-enabled
  with no user control. The engine override list is now generated directly
  from whatever keys exist under `options.engines`, so `run.sh` can't drift
  out of sync with `config.yaml` again.
- `image_proxy` was present in `config.yaml`, `schema`, and translations but
  never actually read anywhere — the toggle did nothing. It's now wired
  into `server.image_proxy`(run.sh).

### Changed
- Switched the server process from `python -m searx.webapp --host ... --port
  ...` (Flask's built-in development server — the flags were silently
  ignored since that entry point doesn't parse CLI args at all) to Granian,
  the production WSGI server the official SearXNG container itself uses.
- `webui` now defaults to `http` instead of `https`, since this app doesn't
  terminate TLS anywhere. Fork the repo for yourself and change it back to `[PROTO:https]` if you're
  fronting it with a TLS-terminating reverse proxy.
- Removed `settings.yml.template` — settings generation now lives entirely
  in `run.sh` as a single YAML dump, removing the sed-substitution step.


### Fixed


## 1.0.8

### Added
- Configurable SearXNG port.
- Configurable autocomplete provider.
- Additional search-engine configuration.
- Icon added.
- Changelog added.
- Install button README added.

### Changed
- Translation changed so as autocomplete.
- DOCS.md changed to fit better the situation.

### Fixed
- SearXNG now listens on the configured port.
- Changed default autocomplete because issue around duckduckgo as default Advice to use default Brave.