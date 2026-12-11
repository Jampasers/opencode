# YouTube Studio MCP

This optional integration connects the upstream YouTube MCP server to the
YouTube Data API v3, YouTube Analytics API, and YouTube Reporting API.

Upstream: https://github.com/pauling-ai/youtube-mcp-server  
Package: youtube-studio-mcp 0.3.1  
License: MIT · Upstream status: Alpha

The upstream project advertises 40 tools for channel/video data, analytics,
audience, retention, revenue, publishing, comments, playlists, transcripts,
SEO discovery, and bulk reporting. Tool availability and API permissions still
depend on Google's APIs and the channel's eligibility.

## Two connection modes

| Client | Transport | How it connects |
| --- | --- | --- |
| OpenCode CLI | Local STDIO | Runs youtube-studio-mcp directly on this Windows PC |
| Claude Web | Remote Streamable HTTP | Runs this repo's authenticated bridge on loopback, exposed through Cloudflare Tunnel |

A local STDIO MCP entry cannot be reached by Claude Web. Claude's cloud service
must be able to reach a public HTTPS endpoint. The remote bridge below exists
for that purpose; it is not required for OpenCode.

## 1. Install the package

From the repository root, run:

~~~powershell
.\scripts\setup-youtube-mcp.ps1
~~~

The installer:
- installs uv and a managed Python 3.11 runtime if needed;
- installs the pinned youtube-studio-mcp 0.3.1 package;
- registers youtube-studio as a global OpenCode STDIO server when OpenCode CLI is installed;
- creates a random remote Bearer token at %USERPROFILE%\.youtube-mcp\remote.env.

The script does not create Google credentials, authorize an account, or write
secrets into the repository. Re-running it preserves the existing remote token.

To install the package but skip OpenCode registration:

~~~powershell
.\scripts\setup-youtube-mcp.ps1 -SkipOpenCode
~~~

## 2. Configure Google Cloud and OAuth

Use the Google account that owns the YouTube channel. The upstream project
notes that a channel manager account may not be sufficient for Analytics data.

1. Open https://console.cloud.google.com/ and create a project.
2. Enable these APIs in API Library:
   - YouTube Data API v3
   - YouTube Analytics API
   - YouTube Reporting API
3. Open Google Auth Platform and configure the app branding and audience.
4. For an External app in Testing status, add the channel-owner account as a test user.
5. Create an OAuth Client ID with application type Desktop app.
6. Download the JSON file and save it as:

~~~text
%USERPROFILE%\.youtube-mcp\client_secret.json
~~~

The upstream package currently requests these OAuth scopes:

- https://www.googleapis.com/auth/youtube.readonly
- https://www.googleapis.com/auth/youtube
- https://www.googleapis.com/auth/youtube.upload
- https://www.googleapis.com/auth/youtube.force-ssl
- https://www.googleapis.com/auth/yt-analytics.readonly
- https://www.googleapis.com/auth/yt-analytics-monetary.readonly

If Google Auth Platform asks you to declare scopes under Data Access, add the
scopes required by the package. Review the permission screen before consenting.
The package does not currently expose a read-only scope profile, so authorizing
it grants broader access than analytics-only reading.

Google OAuth apps left in Testing status can have refresh tokens expire after
seven days when using scopes beyond basic identity. A stable long-term setup
may require moving the consent configuration to Production and completing any
Google verification requirements that apply to the requested scopes. Do not
assume that merely changing the status removes Google's verification rules.

## 3. Authorize the channel

After saving client_secret.json, run this command from PowerShell. It works
even when you are setting up Claude Web without OpenCode:

~~~powershell
uv run --python 3.11 --no-project --with "youtube-studio-mcp==0.3.1" -- python -c "from youtube_mcp.server import auth; auth.authenticate(); print(auth.status())"
~~~

A browser window opens on this PC. Sign in as the Google account that owns the
channel and review/approve the requested scopes. The command prints the local
authentication status when the OAuth flow completes.

When using OpenCode, restart it after setup and call youtube_auth_status and
youtube_get_channel with mine enabled to confirm the connected account/channel.

OAuth state is kept outside the repository:

- client_secret.json — OAuth client credentials
- token.json — Google's authorized-user token

Both live under %USERPROFILE%\.youtube-mcp. Never commit or send either file.

## 4. Use it in OpenCode

The setup script registers the upstream STDIO executable globally. Confirm
with:

~~~powershell
opencode mcp list
~~~

If registration was skipped, add it manually:

~~~powershell
opencode mcp add youtube-studio --global -- youtube-studio-mcp
~~~

Restart OpenCode, then try a read-only prompt:

> Check the connected channel, then report views, watch time, subscribers
> gained/lost, traffic sources, and the top videos for the last 28 complete
> days. Do not change anything.

## 5. Expose the bridge for Claude Web

Claude Web custom connectors use remote MCP, not a process running on your PC.
This bridge provides a Streamable HTTP endpoint at /mcp and requires a
high-entropy Bearer token on every request.

### Start the local bridge

In the first PowerShell window:

~~~powershell
.\scripts\start-youtube-remote.ps1
~~~

It listens only on 127.0.0.1:8000. Keep the window open.

### Start Cloudflare Quick Tunnel

Install cloudflared if needed:

~~~powershell
winget install --exact --id Cloudflare.cloudflared
~~~

In a second PowerShell window:

~~~powershell
cloudflared tunnel --url http://127.0.0.1:8000
~~~

Cloudflare prints a temporary HTTPS URL similar to
https://example-words.trycloudflare.com. Your MCP endpoint is that URL plus
/mcp, for example:

~~~text
https://example-words.trycloudflare.com/mcp
~~~

Quick Tunnel URLs are temporary and can change when the tunnel restarts. Your
PC and both processes must remain running while Claude uses the connector.
For stable always-on access, use a named Cloudflare Tunnel and a domain you
control, or deploy the bridge to a secured server with a persistent OAuth
token store.

### Add the Claude connector

In Claude Web:

1. Open Customize → Connectors.
2. Click Add, then choose Custom → Web (or Add custom connector if that label appears).
3. Name it YouTube Studio and paste the HTTPS endpoint ending in /mcp.
4. Select No sign-in; this bridge uses a fixed Bearer token rather than OAuth between Claude and the MCP server.
5. Under Request headers, add a header named Authorization with value Bearer followed by one space and the token value.
6. Read the token locally from the first line of:

~~~powershell
Get-Content "$HOME\.youtube-mcp\remote.env"
~~~

Use only the value after YOUTUBE_MCP_ACCESS_TOKEN= and prefix it with Bearer plus one space in the Authorization header. Do not include the variable name.

Claude's current documentation lists remote custom connectors for Free, Pro,
Max, Ultra, Team, and Enterprise plans; Free is limited to one custom
connector. Anthropic connects to the endpoint from its cloud infrastructure,
so the URL must be publicly reachable over HTTPS.

## 6. Test in Claude

Enable the YouTube Studio connector in a new Claude conversation and send:

> Use YouTube Studio to identify my connected channel. Analyze the last 28
> complete days: views, watch time, subscribers gained and lost, traffic
> sources, audience geography, top videos, and revenue if available. Cite the
> exact date range and distinguish unavailable metrics from zero. Read-only:
> do not upload, edit, delete, comment, or change playlists.

If Claude cannot connect:
- 401: the Authorization header or Bearer token does not match remote.env.
- 404: ensure the connector URL ends in /mcp.
- 502/connection refused: make sure the bridge is running and the Cloudflare tunnel points to port 8000.
- 403 from Google: check the authorized channel-owner account, OAuth scopes, API enablement, and YouTube eligibility.
- OAuth consent reappears: check whether the Google OAuth app is still in Testing status and whether its refresh token expired.

## Security notes

- The upstream package is a third-party Alpha project, not an official Google or YouTube product. Review its source before granting channel access.
- The OAuth client secret, Google token, and remote Bearer token are stored outside Git under %USERPROFILE%\.youtube-mcp.
- The HTTP bridge binds to loopback only. Do not change it to 0.0.0.0 or expose port 8000 directly.
- The bridge disables the MCP SDK's static Host allowlist because a Quick Tunnel hostname is randomly generated. Bearer authentication is therefore mandatory, and Cloudflare Tunnel is the intended ingress.
- The upstream package includes write-capable tools. Treat uploads, edits, deletions, comments, and playlist changes as consequential actions; require explicit user instruction and review before invoking them.
- YouTube API quota applies. Check the quota assigned to this Google Cloud project; search and upload operations can consume substantially more quota than basic reads.

## Updating or removing

The package version is pinned in scripts/setup-youtube-mcp.ps1 and
scripts/start-youtube-remote.ps1. Review upstream release notes before changing
the pin.

To remove the local OpenCode entry, use the OpenCode MCP management command or
edit its global configuration. Remove youtube-studio-mcp with uv tool uninstall
youtube-studio-mcp if no other client needs it.

To revoke Google access, use https://myaccount.google.com/permissions. Then
delete local OAuth files from %USERPROFILE%\.youtube-mcp after confirming you
no longer need them.

## References

- [Upstream YouTube MCP server](https://github.com/pauling-ai/youtube-mcp-server)
- [Anthropic: custom connectors using remote MCP](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
- [Anthropic: use connectors to extend Claude](https://support.claude.com/en/articles/11176164-use-connectors-to-extend-claude-s-capabilities)
- [Google: OAuth 2.0 for Google APIs](https://developers.google.com/identity/protocols/oauth2)
- [uv CLI reference](https://docs.astral.sh/uv/reference/cli/)
- [Cloudflare Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/)
