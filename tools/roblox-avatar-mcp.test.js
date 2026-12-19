import test from "node:test";
import assert from "node:assert/strict";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";

test("MCP starts, exposes all Roblox tools, and constrains catalog page limits", async () => {
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: ["tools/roblox-avatar-mcp.js"],
    cwd: process.cwd(),
    env: { ...process.env, ROBLOX_COOKIE: "" },
  });
  const client = new Client({ name: "roblox-mcp-test", version: "1.0.0" });

  try {
    await client.connect(transport);
    const { tools } = await client.listTools();
    const byName = new Map(tools.map((tool) => [tool.name, tool]));

    for (const name of ["search_roblox_catalog", "get_user_avatar", "render_tryon_avatar"]) {
      assert.ok(byName.has(name), `missing MCP tool: ${name}`);
    }

    const limit = byName.get("search_roblox_catalog").inputSchema.properties.limit;
    assert.equal(limit.anyOf[0].const, 10);
    assert.equal(limit.anyOf[1].const, 28);
    assert.equal(limit.anyOf[2].const, 30);
  } finally {
    await client.close();
  }
});
