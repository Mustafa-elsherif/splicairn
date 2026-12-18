# Where to find Splicairn

Splicairn is free, MIT licensed and local-first. Start with the [installation guide](guide.md) and [client verification record](clients.md). The following distribution status uses prior release records and the owner's marketplace notification. No directory was queried for this offline update.

| Destination | Recorded status |
|---|---|
| [GitHub Releases](https://github.com/Mustafa-elsherif/splicairn/releases/tag/v0.4.0) | v0.4.0 wheel, source archive, MCP bundle, server metadata, checksums and software inventory. Earlier releases stay available. |
| [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Mustafa-elsherif%2Fsplicairn/versions/0.4.0) | v0.4.0 listing published from the released bundle metadata |
| [GitHub Container Registry](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) | Linux amd64 image `ghcr.io/mustafa-elsherif/splicairn:0.4.0`, built from the released wheel |
| [Project website](https://mustafa-elsherif.github.io/splicairn/) | Walkthrough and [static Dispatch example](https://mustafa-elsherif.github.io/splicairn/demo/) |
| Serverdex, AI.tn, MCP Index | Pending verification |

## Publishing a release

The [publish workflow](../.github/workflows/publish.yml) runs only on demand from `main`. It needs two inputs: `destination`, which is `mcp`, `container` or `pypi`, and `version`, the released version without the leading `v`, for example `0.4.0`. Before publishing, it confirms the GitHub release is final and not a prerelease, downloads its assets and checks them against `SHA256SUMS`. The PyPI destination stays unused until the owner configures a trusted publisher.

## MCPRush

[![Splicairn MCP server](https://mcprush.com/badge/splicairn-mcp/card.svg)](https://mcprush.com/to/splicairn-mcp?ref=badge)

The owner confirmed claiming the [Splicairn MCP listing](https://mcprush.com/mustafa-elsherif/splicairn-mcp). MCPRush reported **Grade A** to the owner. This is a marketplace assessment. It provides no independent scientific validation or security certification. See the [research methods](phase3.md) and [security model](../SECURITY.md) separately.

The card is hosted by MCPRush. Viewing a document that embeds it may cause the browser or its image proxy to contact MCPRush. The text link remains usable if the card cannot load. The installed engine has no dependency on the marketplace.

## A private adoption log

When online, use an authorized account and the providers' aggregate displays. Record one row per source, metric, version and time window. Start with a weekly review. Use the same time zone and record any changes in the metrics the provider exposes.

| Measure | Where to look | Interpretation |
|---|---|---|
| Page views and unique visitors | Repository → Insights → Traffic → views | Views include repeat visits. Unique visitors reflect GitHub's counting method for the selected window. They may never install. |
| Clones and unique cloners | Repository → Insights → Traffic → clones | Repository copies and provider-deduplicated cloners can include automation. Release downloads are separate. |
| Release downloads | [Release list](https://github.com/Mustafa-elsherif/splicairn/releases) and the GitHub release metadata for each tag | Record each asset's `download_count` separately if available. Keep the wheel, source archive and MCP bundle distinct from checksums. Retries, CI and release verification can add downloads. |
| Stars and forks | Repository header and fork list | Take dated snapshots. A change reflects net interest or copies and can be negative. |
| MCPRush installs | Owner-visible listing analytics, if provided | Preserve the provider's exact label and definition. Install events may include reinstalls or multiple clients. |
| MCPRush calls | Owner-visible marketplace analytics, if provided | Repeated calls can come from one installation. The provider may have no visibility into local stdio calls. |
| Listing views and referrals | Marketplace reporting, where available | Keep impressions, clicks and referrals separate from installs. Use the provider's attribution window. |

Suggested columns are `observed_at_utc,source,metric,tag_or_asset,window_start,window_end,value,cumulative,notes`. Use “unavailable” for missing data. Subtract comparable cumulative snapshots to estimate activity between them. Never sum daily uniques to estimate monthly uniques or combine overlapping windows. Avoid adding totals across providers.

**Unique active users remain unknown.** A defensible count would need a defined user, qualifying activity, deduplication method and time period. These aggregate counters cannot provide that. Keep notes private and exclude client identifiers, raw traffic logs, prompts, source and project histories. No analytics script, tracking pixel, account integration or usage reporting is required.
