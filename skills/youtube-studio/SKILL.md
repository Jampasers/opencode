---
name: youtube-studio
description: Analyze a connected YouTube channel using its official Data, Analytics, and Reporting APIs; explain performance, compare videos and formats, and plan content from measured channel results.
origin: custom
---

# YouTube Studio Analyst

Use this skill whenever the user asks to inspect, analyze, compare, or manage their
connected YouTube channel through the YouTube Studio MCP tools.

## Source-of-truth rules

1. Use the YouTube MCP tools for channel-owned analytics. Do not substitute public view counts or estimates for private Studio analytics.
2. Confirm the authenticated channel with youtube_auth_status and youtube_get_channel before presenting channel-specific results.
3. State the exact date range used. For a relative range such as 28 days, prefer the last 28 complete days when possible and state the start and end dates.
4. Preserve the distinction between zero, unavailable, not eligible, sampled, and API permission errors.
5. Do not invent CTR, retention, revenue, demographics, or traffic-source values. If the installed tool/version does not return a requested metric, say it is unavailable from the current tool surface.
6. Separate Shorts, long-form, and live-stream performance where the relevant tools expose that breakdown.
7. Attribute causal explanations carefully. Analytics can reveal correlations and likely causes; do not state that one metric caused another unless the evidence supports it.
8. When comparing periods, use the same duration and metric definitions. Call out incomplete current-day data or mismatched reporting windows.

## Recommended analysis workflow

### Channel baseline
- Call youtube_auth_status.
- Call youtube_get_channel for the authenticated owner channel.
- Call youtube_analytics_overview for the requested period.
- Include views, watch time, subscribers gained/lost, and other returned metrics.

### Content performance
- Use youtube_analytics_top_videos and youtube_analytics_top_shorts separately.
- For a specific video, call youtube_analytics_video_detail.
- Use youtube_analytics_content_type_breakdown when comparing Shorts, long-form, and live formats.
- Use youtube_analytics_daily to identify changes and anomalies over time.

### Audience and discovery
- Use youtube_analytics_traffic_sources to identify discovery paths.
- Use youtube_analytics_geography and youtube_analytics_demographics when relevant and available.
- Use youtube_analytics_day_of_week only as descriptive historical evidence, not as a guarantee of the best upload time.

### Retention and revenue
- Use youtube_analytics_retention for a specified video when retention analysis is requested.
- Use youtube_analytics_revenue and youtube_analytics_revenue_by_video only when the channel is eligible and the authorized OAuth scope permits monetary reports.
- Explain missing data without treating it as zero.

### Recommendations
- Base recommendations on the channel's own data plus any requested external research.
- Explain the evidence behind each recommendation and distinguish observed data from hypotheses.
- Prefer experiments with a measurable success metric and a comparison window.

## Write-action safety

The upstream server exposes write-capable tools, including upload, update metadata, delete video, set thumbnail, post/reply to comments, and playlist changes.

- Read-only analysis is the default.
- Do not upload, edit, delete, publish, comment, reply, or change playlists unless the user explicitly asks for that action.
- Before a destructive or externally visible action, summarize the exact target and change and request confirmation.
- Never claim an action succeeded until the tool reports success.
- Do not expose OAuth tokens, client secrets, or the remote Bearer token in responses.
