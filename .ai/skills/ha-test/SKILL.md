---
name: ha-test
description: Run Home Assistant in Docker with this integration mounted, to verify config flows, entities and UI.
---

# Local Home Assistant for testing

```
docker run -d --name ha-test -p 8123:8123 \
  -v <repo>/.ha-test/config:/config \
  -v <repo>/custom_components/stundenplan:/config/custom_components/stundenplan:ro \
  ghcr.io/home-assistant/home-assistant:2026.8
```

* Git Bash on Windows: prefix `MSYS_NO_PATHCONV=1` and use `$(pwd -W)` for paths.
* `.ha-test/` is git-ignored; use `default_config:` and a throwaway user.
* Restart the container after code changes, remove it when done.
* Flows can be driven over REST with a bearer token (expires after 30 min):
  `/api/config/config_entries/flow` (start with `{"handler":"stundenplan"}`) and
  `/api/config/config_entries/options/flow` (`{"handler": <entry_id>}`); menu steps take
  `{"next_step_id": ...}`.
* The `local_calendar` integration works as a holiday calendar.
