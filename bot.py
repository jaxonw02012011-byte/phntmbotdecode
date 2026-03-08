# luarmor_protector_bot_slash_final_robust_global_message.py
# Requirements: pip install -U discord.py aiohttp
import os
import asyncio
import discord

# Minimal runnable wrapper for your Luarmor bot.
# Uses the environment variable `LUARMOR_BOT_TOKEN` if set.

BOT_TOKEN = os.getenv('LUARMOR_BOT_TOKEN')

intents = discord.Intents.default()
intents.members = True

client = discord.Client(intents=intents)


@client.event
async def on_ready():
    print(f"[READY] {client.user} ({client.user.id})")


def main():
    print('Starting bot...')
    if not BOT_TOKEN:
        print('No bot token found in env `LUARMOR_BOT_TOKEN`. Set it and re-run.')
        return
    asyncio.run(client.start(BOT_TOKEN))


if __name__ == '__main__':
    main()

import discord
from discord import app_commands, Object
import textwrap
import io
from datetime import datetime
import asyncio
import random
import aiohttp


# ────────────────────────────────────────────────
# LUA BEAUTIFIER LOCAL (sin dependencias externas)
# ────────────────────────────────────────────────

import re

def lua_beautify(code: str) -> str:
    """Formatea código Lua/Luau — maneja código minificado en una sola línea."""
    INDENT = "    "

    # 1. Proteger strings
    strings = {}
    counter = [0]
    def protect(m):
        key = f"\x00S{counter[0]}\x00"
        strings[key] = m.group(0)
        counter[0] += 1
        return key

    code = re.sub(r'"(?:[^"\\]|\\.)*"', protect, code)
    code = re.sub(r"'(?:[^'\\]|\\.)*'", protect, code)
    code = re.sub(r'\[\[.*?\]\]', protect, code, flags=re.DOTALL)
    code = code.replace(';', '\n')

    KWDS = {'local','function','if','elseif','else','end','for','while',
            'repeat','until','return','then','do','not','and','or','in'}

    def split_assign(m):
        if m.group(1) in KWDS:
            return m.group(0)
        return m.group(1) + '\n' + m.group(2)

    # 2. Separar asignaciones pegadas en loop hasta estabilizar
    for _ in range(10):
        prev = code
        code = re.sub(r'(?<=\))\s+([a-zA-Z_][a-zA-Z0-9_.]*\s*=[^=~<>\n])', r'\n\1', code)
        code = re.sub(r'(?<=\d)\s+([a-zA-Z_][a-zA-Z0-9_.]*\s*=[^=~<>\n])',  r'\n\1', code)
        code = re.sub(r'(=[a-zA-Z_][a-zA-Z0-9_.]*)\s+([a-zA-Z_][a-zA-Z0-9_.]*\s*=[^=~<>\n])', r'\1\n\2', code)
        code = re.sub(r'\b([a-zA-Z_][a-zA-Z0-9_]*)\s+([a-zA-Z_][a-zA-Z0-9_.]*\s*=[^=~<>\n])', split_assign, code)
        if code == prev:
            break

    # 3. Keywords — compuestos primero
    code = re.sub(r'(?<!\n)\b(local\s+function)\b', r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(elseif)\b',           r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(else)\b',             r'\nelse\n', code)
    code = re.sub(r'(?<!\n)\b(end)\b',              r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(until)\b',            r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(return)\b',           r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(repeat)\b',           r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(while)\b',            r'\n\1', code)
    code = re.sub(r'(?<!\n)\b(for)\b',              r'\n\1', code)
    code = re.sub(r'(?<!\n)\blocal\b(?!\s+function)', r'\nlocal', code)
    code = re.sub(r'(?<!\n)\b(if)\b',               r'\n\1', code)
    code = re.sub(r'\b(then|do)\b\s*',              r'\1\n', code)

    lines_raw = [l.strip() for l in code.splitlines() if l.strip()]

    # 4. Indentar
    result = []
    depth = 0

    for line in lines_raw:
        for key, val in strings.items():
            line = line.replace(key, val)

        if re.match(r'^(end|until)\b', line):
            depth = max(depth - 1, 0)
            result.append(INDENT * depth + line)
            continue

        if re.match(r'^(else|elseif)\b', line):
            d = max(depth - 1, 0)
            result.append(INDENT * d + line)
            depth = d + 1 if re.match(r'^else\b', line) else d + len(re.findall(r'\b(then)\b', line))
            continue

        result.append(INDENT * depth + line)
        opens  = len(re.findall(r'\b(function|then|do|repeat)\b', line))
        closes = len(re.findall(r'\b(end|until)\b', line))
        depth  = max(depth + opens - closes, 0)

    return "\n".join(result)


# ────────────────────────────────────────────────
# CONFIG — ⚠️ USA VARIABLES DE ENTORNO EN PRODUCCIÓN
# ────────────────────────────────────────────────

LUARMOR_LOG_WEBHOOK = "https://discord.com/api/webhooks/1477473292972720179/1q7LFPan23YZ-Fn8XS-kWFJnhZ0S8hS9fOBu77FWNErjBytcu_-y7LK_PayQMCd2e-Xt"  # ← reemplaza con tu webhook

WHITELISTER_ROLE_ID = 1477478177071955999
BUYER_ROLE_ID       = 1477478285796708432

PURCHASE_CHANNEL_LINK = "https://discord.com/channels/1477472852356890654/1477512523950329946"

BOT_TOKEN = "MTQ3NzUxNjE2NTQzMjczNzgxMg.G8SN9g.wnrUg16H0V3jB_QUuJeMeYzzM9T_9DX2rdqZjA"  # ← reemplaza con tu nuevo token (regenera el anterior)

BLACKLIST_LOG_CHANNEL_ID = 1477493944546754682

# Para sync rápido: pon el ID de tu server (int) o None para global
TEST_GUILD_ID = 1477472852356890654  # ← tu server ID

# Blacklist en memoria: {user_id: {"by": str, "log_msg_id": int or None}}
blacklisted_users = {}

# Referencia global al canal de logs
log_channel = None

# ────────────────────────────────────────────────
# LOGGER TEMPLATE
# ────────────────────────────────────────────────

LOGGER_TEMPLATE = textwrap.dedent(r"""
print("[genv bot @pepsi]")
writefile('logged.txt','\nlocal Players = game:GetService("Players")\nlocal GameSettings = game:GetService("GameSettings")\nlocal LocalizationService = game:GetService("LocalizationService")\nlocal WebSocketService = game:GetService("WebSocketService")\nlocal WebSocketClient = game:GetService("WebSocketClient")\nlocal HttpService = game:GetService("HttpService")\nlocal UserInputService = game:GetService("UserInputService")\nlocal RunService = game:GetService("RunService")\nlocal TeleportService = game:GetService("TeleportService")\n')

local function isuilib()
 local a = debug.traceback()
 local b = a:lower():gsub('%s+','')
 return b:find('windui') or b:find('rayfield') or b:find('obsidian') or b:find('interface') or b:find('luna') or b:find('fluent') or b:find('drday')
end

local function formatlog(text)
 if type(text) ~= 'string' then
  error('Bad agrument #1 to formatlog "string" expected, got: '..type(text))
  return
 end
 return text:gsub('table: ',''):gsub('function: ',''):gsub('Ugc','game'):gsub('\n',''):gsub('%s%s+',';'):gsub('""',''):gsub('Data Ping', 'DataPing'):gsub('Workspace','workspace'):gsub('game.Players','Players'):gsub('Teleport Service','TeleportService'):gsub('Run Service','RunService'):gsub('HttpGetAsync','HttpGet'):gsub('"',"'")
end

local function tblformat(tbl, depth)
 local depth = depth or 0
 local res = ''
 local first = true
 if depth > 5 then return 'too big to display' end
 if type(tbl) ~= 'table' then
  res = '"'..tostring(tbl)..'"'
  if res == '"nil"' then
   res = ''
  end
  return res
 end
 for i, v in pairs(tbl) do
  if not first then res = res .. ', ' end
  first = false
  if type(i) == 'string' then
   res = res .. i .. ' = '
  end
  if type(i) == 'table' then
   res = res .. tblformat(v, depth + 1)
  else
   res = res .. tostring(v)
  end
 end
 return res .. ''
end

local Track = {}
local kirked = {}
local function kirk(fem, boy)
 return fem .. ';' .. boy
end
local cache = ''
local upvalscache = ''
local formatedcache = ''
local logcount = 1
local function log(upvals, ...)
 upvals = upvals or 'nil'
 upvals = formatlog(tostring(upvals))
 if #upvals > 100 then
  local holder = #upvals
  upvals = upvals:sub(1,50) .. '... (' .. holder .. ' character remaining)'
 end
 local args = ...
 local formated = formatlog(tostring(args))
 local logged = formated
 if logged == cache then
  return
 end
 if formated == formatedcache and upvals == upvalscache then
  return
 end
 local charliekirk = kirk(logged, upvals)
 if kirked[charliekirk] then
  return
 end
 if upvals:find('Signal') then
  logged = formated .. ':Connect(function(...)end)'
 end
 if logged:find('game:HttpGet') then
  logged = 'loadstring('..formated..')()'
 end
 if logcount > 36000 then
  game:shutdown()
  return
 end
 if logged:find('IsA') then
  return
 end
 logcount += 1
 cache = logged
 upvalscache = upvals
 formatedcache = formated
 kirked[charliekirk] = true
 appendfile('logged.txt',logged..'\n')
end

isfunctionhooked = nil
restorefunction = nil

function GlobalScan()
 for i, v in pairs(_G) do
  log('_G Scan', '_G.'..i..' = '..tblformat(v))
 end
end

function GenvScan()
 for i, v in pairs(getgenv()) do
  log('getgenv Scan', 'getgenv().'..i..' = '..tblformat(v))
 end
end

local oldsetfflag = clonefunction(setfflag)
setfflag = newcclosure(function(flag, state)
 local upvals = oldsetfflag(flag, state)
 log(upvals,'setfflag("'..flag..'", '..'"'..state..'")')
 return upvals
end)

if http and http.request then
 setreadonly(http, false)
 http.request = nil
 setreadonly(http, false)
end
local oldrequest = request
request = newcclosure(function(data)
 local upvals = oldrequest(data)
 local meow = data.Body
 if type(data.Body) == 'string' then
  if data.Body:sub(1,1) == '{' and data.Body:sub(-1) == '}' then
   meow = data.Body
  else
   meow = '"'..data.Body..'"'
  end
 elseif type(data.Body) == 'table' then
  meow = 'game:GetService("HttpService"):JSONEncode('..tblformat(data.Body)..')'
 else
  meow = tostring(data.Body)
 end
 local meowmeow = '{'
 local first = true
 if data.Headers then
  for i, v in pairs(data.Headers) do
   if not first then meowmeow = meowmeow .. ', ' end
   first = false
   meowmeow = meowmeow .. '["'..i..'"] = "'..v..'"'
  end
 end
 meowmeow = meowmeow .. '}'
 log(upvals, 'request({\n Url = "'..data.Url..'",\n Method = "'..data.Method..'",\n Body = '..meow..',\n Headers = '..meowmeow..'\n})')
 return upvals
end)

local oldl = clonefunction(loadstring)
hookfunction(loadstring, function(str)
 if true then
  writefile(math.random(1,999)..'.txt', str)
  warn'xd'
 end
 return oldl(str)
end)

local wss = game:GetService('WebSocketService')
local oldwsscc = clonefunction(wss.CreateClient)
hookfunction(game.WebSocketService.CreateClient, function(_, url)
 warn('WSS')
 if not url:lower():find'luarmor' then
  log('idk i found luarmor use this xd', 'WebsocketService:CreateClient("WebSocketService","'..url..'")')
 end
 return oldwsscc(_, url)
end)

Instance = Instance or {}
local oldinstancenew = clonefunction(Instance.new)
setreadonly(Instance, false)
Instance.new = newcclosure(function(name, parent)
 if checkcaller() and not isuilib() then
  local upvals = oldinstancenew(name, parent)
  local a = debug.getinfo(2,'Sl')
  if a and a.source:find('@') then
   log(upvals, 'local a = Instance.new("'..name..'")')
  else
   local b = tostring(name)
   Track[upvals] = b
   log(upvals, 'local '..b..' = Instance.new("'..name..'")')
  end
  return upvals
 end
 return oldinstancenew(name, parent)
end)

local mt = getrawmetatable(game)
local oldindex = clonefunction(mt.__index)
local oldnamecall = clonefunction(mt.__namecall)
local oldnewindex = clonefunction(mt.__newindex)
hookmetamethod(game,'__index',newcclosure(function(self, v, ...)
 if checkcaller() and not isuilib() then
  local upvals = oldindex(self, v, ...)
  local formated = tblformat(...)
  if v == 'Character' then
   log('LocalPlayer.Character', self:GetFullName()..'.'..v)
   return upvals
  end
  if v == 'GetService' then return upvals end
  if v == 'HttpGet' then return upvals end
  if v == 'JSONDecode' then return upvals end
  if v == 'CoreGui' then return upvals end
  if v == 'JSONEncode' then return upvals end
  if v == 'JobId' then log('game.JobId', self:GetFullName()..'.'..v) return upvals end
  if v == 'PlaceId' then log('game.PlaceId', self:GetFullName()..'.'..v) return upvals end
  if v == 'WaitForChild' then return upvals end
  if v == 'FindFirstChild' then return upvals end
  if v == 'DescendantRemoving' then return upvals end
  if tostring(upvals):find('function:') then
   log(upvals, self:GetFullName()..':'..v..'('..formated..')')
   return upvals
  end
  log(upvals, self:GetFullName()..'.'..v)
  return upvals
 end
 return oldindex(self, v, ...)
end))
hookmetamethod(game, '__namecall', newcclosure(function(self, ...)
 if checkcaller() and not isuilib() and getnamecallmethod() ~= 'GetFullName' then
  local instance = tostring(self)
  if type(instance) == 'Instance' then
   instance = oldnamecall(instance, 'GetFullName')
  end
  local upvals = oldnamecall(self, ...)
  local args = {...}
  local formated = tblformat(args)
  if getnamecallmethod() == 'GetService' then
   log(upvals, 'game:GetService("'..args[1]..'")')
   return upvals
  end
  if getnamecallmethod() == 'WaitForChild' then
   log(upvals, instance..':WaitForChild("'..args[1]..'")')
   return upvals
  end
  if getnamecallmethod() == 'FindFirstChild' then
   log(upvals, instance..':FindFirstChild("'..args[1]..'")')
   return upvals
  end
  if getnamecallmethod() == 'HttpGet' then
   log(upvals, 'game:HttpGet("'..args[1]..'", true)')
   return upvals
  end
  log(upvals, instance..':'..getnamecallmethod()..'("'..formated..'")')
  return upvals
 end
 return oldnamecall(self, ...)
end))
hookmetamethod(game, '__newindex', newcclosure(function(self, i, v)
 if checkcaller() and not isuilib() then
  local upvals = oldnewindex(self, i, v)
  local a = Track[self]
  local b = tostring(i)
  local c = tostring(typeof(v)) or 'Unknown'
  local d = tostring(v)
  if a then
   if b then
    if c == 'Instance' then
     log(upvals, a..'.'..b..' = '..v:GetFullName())
    elseif c == 'number' then
     log(upvals, a..'.'..b..' = '..d)
    elseif c == 'string' then
     log(upvals, a..'.'..b..' = "'..d..'"')
    elseif c == 'boolean' then
     log(upvals, a..'.'..b..' = '..d)
    elseif c == 'Color3' then
     log(upvals, a..'.'..b..' = Color3.new('..d..')')
    elseif c == 'CFrame' then
     log(upvals, a..'.'..b..' = CFrame.new('..d..')')
    elseif c == 'Vector3' then
     log(upvals, a..'.'..b..' = Vector3.new('..d..')')
    elseif c == 'UDim2' then
     log(upvals, a..'.'..b..' = UDim2.new('..d:gsub('{',''):gsub('}','')..')')
    elseif c == 'Vector2' then
     log(upvals, a..'.'..b..' = Vector2.new('..d..')')
    elseif c == 'UDim' then
     log(upvals, a..'.'..b..' = UDim.new('..d..')')
    elseif c == 'EnumItem' then
     log(upvals, a..'.'..b..' = '..d)
    elseif c == 'ColorSequence' then
     log(upvals, a..'.'..b..' = ColorSequence.new('..d:gsub('%s+',',')..')')
    else
     log(upvals, a..'.'..b..' = '..'['..c..'] '..d)
    end
   end
  else
   if b then
    if c == 'Instance' then
     log(upvals, 'a.'..b..' = '..v:GetFullName())
    elseif c == 'number' then
     log(upvals, 'a.'..b..' = '..d)
    elseif c == 'string' then
     log(upvals, 'a.'..b..' = "'..d..'"')
    elseif c == 'boolean' then
     log(upvals, 'a.'..b..' = '..d)
    elseif c == 'Color3' then
     log(upvals, 'a.'..b..' = Color3.new('..d..')')
    elseif c == 'CFrame' then
     log(upvals, 'a.'..b..' = CFrame.new('..d..')')
    elseif c == 'Vector3' then
     log(upvals, 'a.'..b..' = Vector3.new('..d..')')
    elseif c == 'UDim2' then
     log(upvals, 'a.'..b..' = UDim2.new('..d:gsub('{',''):gsub('}','')..')')
    elseif c == 'Vector2' then
     log(upvals, 'a.'..b..' = Vector2.new('..d..')')
    elseif c == 'UDim' then
     log(upvals, 'a.'..b..' = UDim.new('..d..')')
    elseif c == 'EnumItem' then
     log(upvals, 'a.'..b..' = '..d)
    elseif c == 'ColorSequence' then
     log(upvals, 'a.'..b..' = ColorSequence.new('..d:gsub('%s+',',')..')')
    else
     log(upvals, a..'.'..b..' = '..'['..c..'] '..d)
    end
   end
  end
  return upvals
 end
 return oldnewindex(self, i, v)
end))

game.DescendantRemoving:Connect(function(a)
 Track[a] = nil
end)

local oldprint = print
print = newcclosure(function(...)
 if checkcaller() and not isuilib() then
  local args = {...}
  local formated = {}
  for i = 1, select('#', ...) do
   local v = args[i]
   if type(v) == 'table' then
    formated[i] = tblformat(v)
   else
    formated[i] = tostring(v)
   end
  end
  local upvals = oldprint(...)
  log(upvals, 'print("'.. table.concat(formated,'\t') ..'")')
  return upvals
 end
 return oldprint(...)
end)

print("[Logger] Executing user loadstring...")
print("[Logger] All API calls will be logged to logged.txt")

-- USER SCRIPT GOES HERE
""").rstrip() + "\n\n\n"

# ────────────────────────────────────────────────
# BOT SETUP
# ────────────────────────────────────────────────

intents = discord.Intents.default()
intents.members = True

client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


@client.event
async def on_ready():
    global log_channel
    log_channel = client.get_channel(BLACKLIST_LOG_CHANNEL_ID)

    print(f"[READY] {client.user} ({client.user.id})")

    if log_channel:
        print(f"→ Canal de logs: {log_channel.name} ({log_channel.id})")
    else:
        print(f"→ Advertencia: Canal {BLACKLIST_LOG_CHANNEL_ID} no encontrado")

    print("Sincronizando comandos...")

    try:
        if TEST_GUILD_ID:
            guild = discord.Object(id=TEST_GUILD_ID)
            # ✅ FIX PRINCIPAL: copy_global_to copia los comandos al guild antes de hacer sync
            tree.copy_global_to(guild=guild)
            synced = await tree.sync(guild=guild)
            print(f"→ Sincronizados {len(synced)} comandos al guild {TEST_GUILD_ID} (rápido)")
        else:
            synced = await tree.sync()
            print(f"→ Sync global: {len(synced)} comandos (puede tardar 1 hora en aparecer)")
    except Exception as e:
        print(f"Error al sincronizar: {e}")

    print("Bot listo.")


def is_owner(interaction: discord.Interaction) -> bool:
    return interaction.user.id == client.application.owner.id


def is_whitelister(interaction: discord.Interaction) -> bool:
    return any(r.id == WHITELISTER_ROLE_ID for r in interaction.user.roles)


def is_buyer(interaction: discord.Interaction) -> bool:
    return any(r.id == BUYER_ROLE_ID for r in interaction.user.roles)


def can_manage_users(interaction: discord.Interaction) -> bool:
    return (
        interaction.user.guild_permissions.administrator or
        is_whitelister(interaction)
    )


def is_blacklisted(interaction: discord.Interaction) -> tuple[bool, str]:
    uid = interaction.user.id
    if uid in blacklisted_users:
        return True, blacklisted_users[uid]["by"]
    return False, ""


async def check_blacklist(interaction: discord.Interaction) -> bool:
    blacklisted, by = is_blacklisted(interaction)
    if blacklisted:
        await interaction.response.send_message(
            f"You are blacklisted.\n→ make a ticket for more information.\nDone by: {by}",
            ephemeral=True
        )
        return True
    return False


# ─── /sync ───
@tree.command(name="sync", description="Force sync slash commands (owner only)")
@app_commands.describe(mode="global / here / clear")
async def sync_command(interaction: discord.Interaction, mode: str = "here"):
    if not is_owner(interaction):
        return await interaction.response.send_message("Owner only.", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    try:
        if mode.lower() == "global":
            synced = await tree.sync()
            msg = f"Global sync: {len(synced)} commands"
        elif mode.lower() in ("clear", "reset"):
            await tree.clear_commands(guild=None)
            await tree.clear_commands(guild=interaction.guild)
            tree.copy_global_to(guild=interaction.guild)
            synced = await tree.sync(guild=interaction.guild)
            msg = f"Cleared + re-synced guild: {len(synced)} commands"
        else:
            tree.copy_global_to(guild=interaction.guild)
            synced = await tree.sync(guild=interaction.guild)
            msg = f"Guild sync: {len(synced)} commands"

        await interaction.followup.send(msg + "\nHaz Ctrl+R si siguen sin aparecer.", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"Sync error: {str(e)}", ephemeral=True)


# ─── /luarmor ───
@tree.command(name="luarmor", description="Protect Lua script → send to DMs with preview message + file")
@app_commands.describe(code="Lua code (optional if replying)")
async def luarmor(interaction: discord.Interaction, code: str = None):
    if await check_blacklist(interaction):
        return

    await interaction.response.defer(ephemeral=True)

    if not is_buyer(interaction):
        return await interaction.followup.send(
            f"You are not whitelisted.\n→ {PURCHASE_CHANNEL_LINK}",
            ephemeral=True
        )

    try:
        source = None

        if interaction.message is not None and interaction.message.reference is not None:
            ref = interaction.message.reference
            if ref.resolved:
                source = ref.resolved.content.strip()
            else:
                try:
                    ref_msg = await interaction.channel.fetch_message(ref.message_id)
                    source = ref_msg.content.strip()
                except (discord.NotFound, discord.Forbidden):
                    pass
                except Exception as fetch_err:
                    print(f"No se pudo obtener el mensaje: {fetch_err}")

        if source is None:
            if code:
                source = code.strip()
            else:
                return await interaction.followup.send(
                    "No code provided.\n\n"
                    "Options:\n"
                    "• Reply to a message containing Lua code and run `/luarmor`\n"
                    "• Or provide code directly: `/luarmor code:print('hello')`",
                    ephemeral=True
                )

        if source.startswith("```") and source.endswith("```"):
            lines = source.splitlines()
            if len(lines) >= 2:
                source = "\n".join(lines[1:-1]).strip()

        source = source.strip()
        if not source:
            return await interaction.followup.send("No valid code found.", ephemeral=True)

        final_script = LOGGER_TEMPLATE + source + "\n"

        if len(final_script.encode('utf-8')) > 6_000_000:
            preview = final_script[:1500] + "\n... (too large)"
            return await interaction.followup.send(
                f"Script too large (>6MB).\n\n**Preview:**\n```lua\n{preview}```",
                ephemeral=True
            )

        file = discord.File(io.StringIO(final_script), filename="protected_script.lua")

        dm_preview_message = (
            "Here's your **protected script**!\n"
            "All important API calls are now logged to `logged.txt`.\n\n"
            "Video example showing how the logger works:\n"
            "https://cdn.discordapp.com/attachments/1474470324161609758/1474547321827098835/v15044gf0000d64a28vog65mb5msfka0.mov?"
            "ex=699a3eb5&is=6998ed35&hm=8f8b9114306396acb6191a08b2258544376c093197cb008c8ea748dfbc4b5ec1\n\n"
            "→ Your protected `.lua` file is attached below ↓"
        )

        await interaction.user.send(content=dm_preview_message, file=file)

        try:
            async with aiohttp.ClientSession() as session:
                embed = {
                    "title": "Luarmor Usage Log",
                    "color": 0x5865F2,
                    "fields": [
                        {"name": "User", "value": f"{interaction.user} ({interaction.user.id})", "inline": True},
                        {"name": "Time", "value": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"), "inline": True},
                        {
                            "name": "Input Code (first 1500 chars)",
                            "value": f"```lua\n{source[:1500]}{'...' if len(source) > 1500 else ''}\n```",
                            "inline": False
                        },
                        {"name": "Status", "value": "Protected file sent to DMs", "inline": False}
                    ],
                    "footer": {"text": f"Server: {interaction.guild.name if interaction.guild else 'DM'}"}
                }
                async with session.post(LUARMOR_LOG_WEBHOOK, json={"embeds": [embed]}) as resp:
                    if resp.status not in (200, 204):
                        print(f"Webhook log failed: {resp.status}")
        except Exception as log_err:
            print(f"Failed to send to webhook: {log_err}")

        await interaction.followup.send("✅ Protected script + instructions sent to your DMs!", ephemeral=True)

    except discord.Forbidden:
        await interaction.followup.send(
            "Cannot send DM — please enable **\"Allow direct messages from server members\"**\nin your Discord privacy settings.",
            ephemeral=True
        )
    except discord.HTTPException as e:
        await interaction.followup.send(f"Discord error: {str(e)}", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"Unexpected error: {str(e)}", ephemeral=True)


# ─── /beautify ───
@tree.command(name="beautify", description="Beautify/format a .lua/.luau file")
@app_commands.describe(
    file="Upload your .lua or .luau file here",
    code="Or paste Lua code directly as text"
)
async def beautify(interaction: discord.Interaction, file: discord.Attachment = None, code: str = None):
    if await check_blacklist(interaction):
        return

    if not is_buyer(interaction):
        return await interaction.response.send_message(
            f"You need buyer role to use this command.\n→ {PURCHASE_CHANNEL_LINK}",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    code_content = None
    original_filename = "input.lua"

    # 1. Prioridad: archivo adjunto en el parámetro del comando
    if file is not None:
        if not file.filename.lower().endswith((".lua", ".luau")):
            return await interaction.followup.send(
                "Only `.lua` or `.luau` files are supported.",
                ephemeral=True
            )
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(file.url) as resp:
                    if resp.status == 200:
                        code_content = await resp.text(encoding="utf-8")
                        original_filename = file.filename
        except Exception as e:
            print(f"Failed to download attachment: {e}")

    # 2. Fallback: código pegado como texto
    elif code:
        code_content = code.strip()
        if code_content.startswith("```") and code_content.endswith("```"):
            lines = code_content.splitlines()
            if len(lines) >= 2:
                code_content = "\n".join(lines[1:-1]).strip()

    if not code_content or not code_content.strip():
        return await interaction.followup.send(
            "No valid Lua/Luau code detected.\n\n"
            "How to use:\n"
            "• `/beautify file:` → attach your `.lua` / `.luau` file\n"
            "• `/beautify code:` → paste Lua code directly",
            ephemeral=True
        )

    if len(code_content) > 1_200_000:
        return await interaction.followup.send("Code is too large (>1.2 MB).", ephemeral=True)

    # Beautifier local — siempre funciona, sin llamadas externas
    try:
        beautified_code = lua_beautify(code_content)
        status = "Success"
    except Exception as exc:
        print(f"Beautify local failed: {exc}")
        beautified_code = code_content
        status = "Failed"

    result_file = discord.File(io.StringIO(beautified_code), filename=f"beautified_{original_filename}")

    try:
        await interaction.user.send(
            content=(
                f"**Beautify result**: {status}\n"
                f"Original file: `{original_filename}`\n"
                f"Size: {len(code_content):,} → {len(beautified_code):,} characters\n\n"
                "→ Beautified code is attached below\n"
                "(Note: online tool may not handle advanced Luau features perfectly)"
            ),
            file=result_file
        )
        await interaction.followup.send("✅ Formatted code sent to your DMs!", ephemeral=True)
    except discord.Forbidden:
        await interaction.followup.send(
            "I couldn't send the result to your DMs.\n"
            "Please enable \"Allow direct messages from server members\" in your privacy settings.",
            ephemeral=True
        )
        return
    except Exception as send_err:
        await interaction.followup.send(f"Error sending file: {send_err}", ephemeral=True)
        return

    try:
        async with aiohttp.ClientSession() as session:
            embed = {
                "title": "Beautify Command Usage",
                "color": 0x2ecc71 if status == "Success" else 0xe74c3c,
                "fields": [
                    {"name": "User", "value": f"{interaction.user} ({interaction.user.id})", "inline": True},
                    {"name": "Status", "value": status, "inline": True},
                    {"name": "Original size", "value": f"{len(code_content):,} chars", "inline": True},
                    {"name": "Result size", "value": f"{len(beautified_code):,} chars", "inline": True},
                    {
                        "name": "Code preview (first 600 chars)",
                        "value": f"```lua\n{code_content[:600]}{'...' if len(code_content) > 600 else ''}\n```",
                        "inline": False
                    }
                ],
                "footer": {"text": f"Server: {interaction.guild.name if interaction.guild else 'DM'}"},
                "timestamp": datetime.utcnow().isoformat()
            }
            async with session.post(LUARMOR_LOG_WEBHOOK, json={"embeds": [embed]}) as resp:
                if resp.status not in (200, 204):
                    print(f"Webhook failed: {resp.status}")
    except Exception as log_err:
        print(f"Could not log beautify usage: {log_err}")


# ─── /whitelist ───
@tree.command(name="whitelist", description="Add buyer role to user")
@app_commands.describe(member="User to whitelist")
async def whitelist(interaction: discord.Interaction, member: discord.Member):
    if not can_manage_users(interaction):
        return await interaction.response.send_message("No permission (admin or whitelister role required).", ephemeral=True)

    role = interaction.guild.get_role(BUYER_ROLE_ID)
    if not role:
        return await interaction.response.send_message("Buyer role not found.", ephemeral=True)

    if role in member.roles:
        return await interaction.response.send_message(f"{member.mention} already has buyer role.", ephemeral=True)

    try:
        await member.add_roles(role)
        await interaction.response.send_message(f"✅ Buyer role added to {member.mention}.")
    except discord.Forbidden:
        await interaction.response.send_message("Bot lacks permission to manage roles.", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"Error: {e}", ephemeral=True)


# ─── /unwhitelist ───
@tree.command(name="unwhitelist", description="Remove buyer role from user")
@app_commands.describe(member="User to unwhitelist")
async def unwhitelist(interaction: discord.Interaction, member: discord.Member):
    if not can_manage_users(interaction):
        return await interaction.response.send_message("No permission (admin or whitelister role required).", ephemeral=True)

    role = interaction.guild.get_role(BUYER_ROLE_ID)
    if not role:
        return await interaction.response.send_message("Buyer role not found.", ephemeral=True)

    if role not in member.roles:
        return await interaction.response.send_message(f"{member.mention} does not have buyer role.", ephemeral=True)

    try:
        await member.remove_roles(role)
        await interaction.response.send_message(f"✅ Buyer role removed from {member.mention}.")
    except discord.Forbidden:
        await interaction.response.send_message("Bot lacks permission to manage roles.", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"Error: {e}", ephemeral=True)


# ─── /blacklist ───
@tree.command(name="blacklist", description="Blacklist user from using bot commands")
@app_commands.describe(member="User to blacklist")
async def blacklist(interaction: discord.Interaction, member: discord.Member):
    if not can_manage_users(interaction):
        return await interaction.response.send_message("No permission (admin or whitelister role required).", ephemeral=True)

    uid = member.id
    if uid in blacklisted_users:
        return await interaction.response.send_message(f"{member.mention} is already blacklisted.", ephemeral=True)

    blacklisted_users[uid] = {
        "by": f"{interaction.user} ({interaction.user.id})",
        "log_msg_id": None
    }

    if log_channel:
        try:
            log_msg = await log_channel.send(
                f"**User blacklisted**\n"
                f"User ID: `{uid}` ({member.mention})\n"
                f"Blacklisted by: {interaction.user.mention} ({interaction.user.id})\n"
                f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}"
            )
            blacklisted_users[uid]["log_msg_id"] = log_msg.id
        except Exception as e:
            print(f"Failed to log blacklist: {e}")

    await interaction.response.send_message(
        f"✅ {member.mention} blacklisted.\nThey will see: 'You are blacklisted → make a ticket... Done by: {interaction.user}'",
        ephemeral=False
    )


# ─── /unblacklist ───
@tree.command(name="unblacklist", description="Remove user from blacklist")
@app_commands.describe(member="User to unblacklist")
async def unblacklist(interaction: discord.Interaction, member: discord.Member):
    if not can_manage_users(interaction):
        return await interaction.response.send_message("No permission (admin or whitelister role required).", ephemeral=True)

    uid = member.id
    if uid not in blacklisted_users:
        return await interaction.response.send_message(f"{member.mention} is not blacklisted.", ephemeral=True)

    log_msg_id = blacklisted_users[uid].get("log_msg_id")
    if log_msg_id and log_channel:
        try:
            msg = await log_channel.fetch_message(log_msg_id)
            await msg.delete()
        except Exception:
            pass

    del blacklisted_users[uid]
    await interaction.response.send_message(f"✅ {member.mention} unblacklisted.", ephemeral=False)


# ─── /send-panel ───
@tree.command(name="send-panel", description="Show list of buyers")
async def send_panel(interaction: discord.Interaction):
    if await check_blacklist(interaction):
        return

    if not can_manage_users(interaction):
        return await interaction.response.send_message("No permission (admin or whitelister role required).", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    role = interaction.guild.get_role(BUYER_ROLE_ID)
    if not role:
        return await interaction.followup.send("Buyer role not found.", ephemeral=True)

    members = [m for m in interaction.guild.members if role in m.roles]
    if not members:
        return await interaction.followup.send("No buyers found.", ephemeral=True)

    lines = [f"• {m} ({m.id})" for m in sorted(members, key=str)]
    embed = discord.Embed(title=f"Buyers ({len(members)})", description="\n".join(lines)[:3900], color=0x5865F2)
    await interaction.followup.send(embed=embed, ephemeral=True)


# ─── /global-message ───
@tree.command(name="global-message", description="Send DM to every non-bot member in this server (owner only)")
@app_commands.describe(message="The message to send via DM")
async def global_message(interaction: discord.Interaction, message: str):
    if not is_owner(interaction):
        return await interaction.response.send_message("Only bot owner can use this.", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    guild = interaction.guild
    if not guild:
        return await interaction.followup.send("Must be used in a server.", ephemeral=True)

    members = [m for m in guild.members if not m.bot]
    total = len(members)
    sent = 0
    failed = 0

    status = await interaction.followup.send(
        f"Starting DM broadcast to {total} members in {guild.name}...\n(0/{total})",
        ephemeral=True
    )

    for idx, member in enumerate(members, 1):
        try:
            await member.send(message)
            sent += 1
        except discord.HTTPException as e:
            if e.status == 429:
                retry_delay = min(10 * (2 ** (failed // 10)), 120)
                await asyncio.sleep(retry_delay)
                try:
                    await member.send(message)
                    sent += 1
                except Exception:
                    failed += 1
            else:
                failed += 1
        except Exception:
            failed += 1

        if sent % 5 == 0 or idx % 20 == 0 or idx == total:
            await status.edit(
                content=(
                    f"DM broadcast progress in {guild.name}:\n"
                    f"**Sent:** {sent}\n"
                    f"**Failed:** {failed}\n"
                    f"**Processed:** {sent + failed}/{total}"
                )
            )

        await asyncio.sleep(2.5 + random.uniform(0, 1.5))

    await status.edit(
        content=(
            f"**DM broadcast finished in {guild.name}**\n"
            f"Successfully sent: **{sent}**\n"
            f"Failed: **{failed}**\n"
            f"Total targeted: **{total}**\n\n"
            f"(Many failures expected – users often disable DMs from non-friends)"
        )
    )


# ─── /global-ban ───
@tree.command(name="global-ban", description="Ban user ID from ALL servers the bot is in (owner only)")
@app_commands.describe(user="User to ban (mention or ID)", reason="Ban reason (audit log)")
async def global_ban(interaction: discord.Interaction, user: discord.User, reason: str = "Global ban by owner"):
    if not is_owner(interaction):
        return await interaction.response.send_message("Owner only.", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    banned = 0
    failed = 0
    total_servers = len(client.guilds)

    status = await interaction.followup.send(
        f"Banning {user} ({user.id}) across {total_servers} servers...",
        ephemeral=True
    )

    for guild in client.guilds:
        try:
            await guild.ban(Object(id=user.id), reason=reason, delete_message_seconds=0)
            banned += 1
        except Exception:
            failed += 1

        if (banned + failed) % 5 == 0 or (banned + failed) == total_servers:
            await status.edit(
                content=f"Progress:\nBanned: {banned}\nFailed: {failed}\nTotal servers: {total_servers}"
            )

        await asyncio.sleep(0.8)

    await status.edit(
        content=f"**Global ban complete**\nBanned in: {banned} servers\nFailed in: {failed} servers\nTotal: {total_servers}"
    )


# ─── /faq ───
@tree.command(name="faq", description="Shows what this bot does and how the protection works")
async def faq(interaction: discord.Interaction):
    if await check_blacklist(interaction):
        return

    embed = discord.Embed(
        title="Luarmor Logger / Protector FAQ",
        description=(
            "This bot adds a powerful **API call logger** to your Roblox Lua script.\n\n"
            "**What it does:**\n"
            "• Every important Roblox API call (HttpGet, loadstring, Instance.new, metamethods, print, etc.) gets **logged** to a file called `logged.txt` in your executor workspace.\n"
            "• Helps you understand **exactly what a script is doing** behind the scenes (especially obfuscated or paid scripts).\n"
            "• Very useful for reverse engineering, debugging, detecting backdoors, or just learning how scripts work.\n\n"
            "**How to use it:**\n"
            "1. Paste or reply with any raw Lua script / loadstring link\n"
            "2. Run `/luarmor`\n"
            "3. Get the protected script in DMs\n"
            "4. Execute it in your favorite Roblox executor\n"
            "5. Go to your executor's **workspace** folder\n"
            "6. Open `logged.txt` — it will contain a readable log of almost everything the script tried to do\n\n"
            "Enjoy reverse-engineering responsibly!"
        ),
        color=0x5865F2
    )
    embed.set_footer(text="Use /luarmor to protect scripts • Use /beautify to format code • Admins can manage buyers")
    await interaction.response.send_message(embed=embed, ephemeral=False)


if __name__ == "__main__":
    print("Starting bot...")
    asyncio.run(client.start(BOT_TOKEN))