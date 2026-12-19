#!/usr/bin/env node
/** Roblox Marketplace + Avatar Try-On MCP server. Transport: MCP stdio. */
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const RENDER_DIR = path.join(ROOT, "renders");
const CATALOG_URL = "https://catalog.roblox.com/v1/search/items/details";
const AVATAR_RENDER_URL = "https://avatar.roblox.com/v1/avatar/render";
const AVATAR_V4_URL = "https://avatar.roblox.com/v4/avatar/users";
const AVATAR_V1_URL = "https://avatar.roblox.com/v1/users";
const ASSET_THUMBNAIL_URL = "https://thumbnails.roblox.com/v1/assets";

const SUBCATEGORY_ID = { featured:0, all:1, collectibles:2, clothing:3, bodyparts:4, gear:5, hats:9, face:10, shirts:12, tshirts:13, pants:14, heads:15, accessories:19, hair:20, hairaccessories:20, faceaccessories:21, neckaccessories:22, shoulderaccessories:23, frontaccessories:24, backaccessories:25, waistaccessories:26, avataranimations:27, bundles:37, animationbundles:38, emoteanimations:39, communitycreations:40, headaccessories:54, classictshirts:55, classicshirts:56, classicpants:57, tshirtaccessories:58, shirtaccessories:59, pantsaccessories:60, jacketaccessories:61, sweateraccessories:62, shortsaccessories:63, shoesbundles:64, dressskirtaccessories:65, dynamicheads:66 };
const CATEGORY_ALIASES = { hair:"hairaccessories", hat:"headaccessories", face:"face", shirt:"shirts", pants:"pants", jacket:"jacketaccessories", shoes:"shoesbundles", accessories:"accessories", "t-shirt":"tshirts", tshirt:"tshirts" };

function cookieHeader(value) {
  if (!value) return null;
  const trimmed = value.trim();
  return trimmed.startsWith(".ROBLOSECURITY=") ? trimmed : ".ROBLOSECURITY=" + trimmed;
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, { ...options, headers: { accept:"application/json", "user-agent":"Jampasers/opencode-roblox-avatar-mcp", ...(options.headers || {}) } });
  const text = await response.text();
  let data = null; try { data = text ? JSON.parse(text) : null; } catch { data = { raw:text }; }
  if (!response.ok) { const detail = typeof data === "object" && data?.message ? data.message : text.slice(0,500); throw new Error("Roblox HTTP " + response.status + ": " + (detail || response.statusText)); }
  return data;
}

function resolveSubcategory(value) {
  if (value == null || value === "") return undefined;
  if (typeof value === "number") return value;
  const key = String(value).trim().toLowerCase().replace(/[ _-]+/g, "");
  const alias = CATEGORY_ALIASES[key] || key;
  const numeric = Number(alias);
  return Number.isInteger(numeric) ? numeric : SUBCATEGORY_ID[alias];
}

function normalizeItem(item) {
  const assetId = Number(item.id ?? item.assetId);
  if (!Number.isInteger(assetId) || assetId <= 0 || !item.name) return null;
  const price = Number.isFinite(Number(item.price)) ? Number(item.price) : null;
  const itemType = item.itemType ?? item.itemTypeName ?? "Asset";
  const creator = item.creatorName ?? item.creator?.name ?? "Unknown";
  const priceStatus = String(item.priceStatus ?? item.priceStatusName ?? "").toLowerCase();
  const offSale = priceStatus.includes("off sale") || priceStatus.includes("offsale") || item.isForSale === false;
  return { assetId, name:String(item.name), itemType:String(itemType), price, creatorName:String(creator), offSale, url:"https://www.roblox.com/catalog/" + assetId };
}

function textResult(text, isError = false) { return { content:[{type:"text", text}], ...(isError ? {isError:true} : {}) }; }

async function renderWithCookie({ assetIds, bodyColors, scales, playerAvatarType }) {
  const cookie = cookieHeader(process.env.ROBLOX_COOKIE);
  if (!cookie) return null;
  const body = { thumbnailConfig:{thumbnailId:1,size:"420x420",thumbnailType:"2d"}, avatarDefinition:{ assets:assetIds.map(function(id){return {id};}), ...(bodyColors ? {bodyColors} : {}), ...(scales ? {scales} : {}), playerAvatarType:{playerAvatarType} } };
  let csrf;
  let response = await fetch(AVATAR_RENDER_URL, { method:"POST", headers:{accept:"application/json","content-type":"application/json",cookie,"user-agent":"Jampasers/opencode-roblox-avatar-mcp"}, body:JSON.stringify(body) });
  csrf = response.headers.get("x-csrf-token");
  if (response.status === 403 && csrf) response = await fetch(AVATAR_RENDER_URL, { method:"POST", headers:{accept:"application/json","content-type":"application/json",cookie,"x-csrf-token":csrf,"user-agent":"Jampasers/opencode-roblox-avatar-mcp"}, body:JSON.stringify(body) });
  let text = await response.text();
  let state; try { state = text ? JSON.parse(text) : null; } catch { state = null; }
  if (!response.ok) throw new Error("Avatar render failed (" + response.status + "): " + text.slice(0,500));
  for (let attempt=0; attempt<15 && !state?.imageUrl; attempt++) {
    await new Promise(function(resolve){setTimeout(resolve,1000);});
    response = await fetch(AVATAR_RENDER_URL, { method:"POST", headers:{accept:"application/json","content-type":"application/json",cookie,...(csrf?{"x-csrf-token":csrf}:{}),"user-agent":"Jampasers/opencode-roblox-avatar-mcp"}, body:JSON.stringify(body) });
    const refreshed = response.headers.get("x-csrf-token"); if (refreshed) csrf = refreshed;
    text = await response.text(); try { state = text ? JSON.parse(text) : state; } catch {}
    if (!response.ok && response.status !== 403) throw new Error("Avatar render retry failed (" + response.status + "): " + text.slice(0,500));
  }
  if (!state?.imageUrl) throw new Error("Roblox avatar render remained " + (state?.state || "unknown") + " after 15 retries.");
  const imageResponse = await fetch(state.imageUrl, {headers:{"user-agent":"Jampasers/opencode-roblox-avatar-mcp"}});
  if (!imageResponse.ok) throw new Error("Rendered image download failed: HTTP " + imageResponse.status);
  return Buffer.from(await imageResponse.arrayBuffer());
}

async function renderFallback(assetIds) {
  const params = new URLSearchParams({assetIds:assetIds.join(","),returnPolicy:"PlaceHolder",size:"420x420",format:"Png",isCircular:"false"});
  const data = await fetchJson(ASSET_THUMBNAIL_URL + "?" + params);
  const first = data?.data?.find(function(item){return item?.state === "Completed" && item?.imageUrl;});
  if (!first) throw new Error("Roblox thumbnail fallback returned no completed asset image.");
  const imageResponse = await fetch(first.imageUrl);
  if (!imageResponse.ok) throw new Error("Thumbnail download failed: HTTP " + imageResponse.status);
  return Buffer.from(await imageResponse.arrayBuffer());
}

async function saveRender(buffer) {
  await mkdir(RENDER_DIR,{recursive:true});
  const filename = "roblox-" + new Date().toISOString().replace(/[:.]/g,"-") + ".png";
  const filePath = path.join(RENDER_DIR,filename); await writeFile(filePath,buffer);
  return path.relative(ROOT,filePath).replaceAll(path.sep,"/");
}

const server = new McpServer({name:"roblox-avatar",version:"1.0.0"});

server.tool("search_roblox_catalog","Search real Roblox Marketplace avatar items. Never fabricate AssetIds; use this tool for current catalog names and prices.",{
  keyword:z.string().min(1), category:z.union([z.string(),z.number()]).optional(), subcategory:z.union([z.string(),z.number()]).optional(), maxPrice:z.number().int().min(0).optional(), limit:z.union([z.literal(10),z.literal(28),z.literal(30)]).default(10)
}, async function({keyword,category,subcategory,maxPrice,limit}) {
  try {
    const params = new URLSearchParams({Keyword:keyword,Limit:String(limit),SortType:"0",SortAggregation:"5"});
    const categoryId = category == null ? 11 : (typeof category === "number" ? category : Number(category));
    if (Number.isInteger(categoryId)) {
      params.set("Category",String(categoryId));
    } else if (category != null) {
      const categoryAsSubcategory = resolveSubcategory(category);
      if (categoryAsSubcategory != null) params.set("Subcategory",String(categoryAsSubcategory));
    }
    const subcategoryId = resolveSubcategory(subcategory); if (subcategoryId != null) params.set("Subcategory",String(subcategoryId));
    if (maxPrice != null) params.set("MaxPrice",String(maxPrice));
    const data = await fetchJson(CATALOG_URL + "?" + params);
    const items = (Array.isArray(data?.data) ? data.data : []).map(normalizeItem).filter(Boolean).filter(function(item){return maxPrice == null || (!item.offSale && item.price != null && item.price <= maxPrice);});
    const lines = ["Found " + items.length + " verified Roblox catalog item(s) for \"" + keyword + "\"."].concat(items.map(function(item){return "- " + item.name + " | " + item.itemType + " | " + (item.price == null ? "price unavailable" : item.price + " R$") + " | " + item.creatorName + " | AssetId " + item.assetId + " | " + item.url;}));
    return textResult(lines.join("\n"));
  } catch(error) { return textResult(String(error?.message || error),true); }
});

server.tool("get_user_avatar","Get a user avatar definition for use as the base rig. Uses v4 and falls back to the requested legacy v1 route when necessary.",{userId:z.number().int().positive()},async function({userId}) {
  try {
    let data; try { data = await fetchJson(AVATAR_V4_URL + "/" + userId + "?selectionTypes=AvatarModel"); } catch { data = await fetchJson(AVATAR_V1_URL + "/" + userId + "/avatar"); }
    const model = data?.avatarModel ?? data;
    const assetIds = Array.isArray(model?.assets) ? model.assets.map(function(asset){return Number(asset.id);}).filter(Number.isInteger) : [];
    return textResult(JSON.stringify({userId,assetIds,bodyColors:model?.bodyColors ?? null,scales:model?.scales ?? model?.scale ?? null,playerAvatarType:model?.playerAvatarType ?? null,source:data?.avatarModel ? "v4" : "v1-fallback"},null,2));
  } catch(error) { return textResult(String(error?.message || error),true); }
});

server.tool("render_tryon_avatar","Render a Roblox avatar try-on and return the PNG directly as MCP image content for visual inspection.",{
  assetIds:z.array(z.number().int().positive()).min(1).max(50), bodyColors:z.record(z.string(),z.string()).optional(), scales:z.record(z.string(),z.number()).optional(), playerAvatarType:z.enum(["R15","R6"]).default("R15")
},async function({assetIds,bodyColors,scales,playerAvatarType}) {
  try {
    const authenticated = Boolean(process.env.ROBLOX_COOKIE);
    const image = authenticated ? await renderWithCookie({assetIds,bodyColors,scales,playerAvatarType}) : await renderFallback(assetIds);
    const relativePath = await saveRender(image);
    return {content:[{type:"text",text:"Render mode: " + (authenticated ? "authenticated Roblox avatar render" : "public asset-thumbnail fallback (not a combined outfit render)") + ". Assets: " + assetIds.join(", ") + ". Rig: " + playerAvatarType + ". Local debug copy: " + relativePath + ". Inspect this image for color harmony, proportions, hair/hat interaction, layered-clothing overlap, and visible clipping before finalizing."},{type:"image",data:image.toString("base64"),mimeType:"image/png"}]};
  } catch(error) { return textResult(String(error?.message || error),true); }
});

await server.connect(new StdioServerTransport());
