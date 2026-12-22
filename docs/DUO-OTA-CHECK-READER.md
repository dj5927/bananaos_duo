# Duo Lite OTA result compatibility (Alpha.3)
The release feed, Test versions setting, same-board asset selection, SHA256SUMS, and A/B installer do not change.
The Duo settings process reads the updater's actual `banana/updates/.check` file. Do not fall back to the RG Korean
edition's `.check-ko512`; a Duo result is scoped to the running release, board, selected setting, and channel.
An explicit check contacts the same feed even if its cache is fresh, revalidating via ETag. Concurrent manual
checks can share a completed network attempt for the exact same context. A network error does not mean no release:
`state=error`, `error`, `http_code`, `curl_code`, `attempted`, and `check_source` tell checks apart, and a matching previous
result is labeled separately. Diagnostics contain no tokens or payloads. The in-app checks work even with no
`BANANA_UPDATE_FEED` override, which is how the firmware launches in production.

Read-only triage on a device, after confirming the device and access: `cat /etc/banana/{board,release}` (or pass
both paths separately in ash), inspect only `update_prerelease` and `update_daily` in `/data/banana/settings.conf`,
and inspect state/last_state/board/current/latest/channel/prerelease_setting/fetched/checked/attempted/check_source/
http_code/curl_code in `/data/banana/updates/.check`. Do not remove stale files or settings to force detection.
QA proved the released Alpha.1 ARM menu showed text such as state=newer without enabling Download, while its
own unchanged updater selected the exact official Alpha.2 OTA. Alpha.2 source has the same reader/writer mismatch.
Offline cases: `make test`; separately, run `tests/test-ota-refresh.py` with the archived exact official Alpha.2
release-list file set as `DUOLITE_QA_ALPHA2_FEED` to replay that specific metadata.
