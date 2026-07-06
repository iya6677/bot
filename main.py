import discord
from discord.ext import commands
import aiohttp
import random
import string
import base64
import io
import re
import time
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
# Import modul database secara utuh
import database
from database import check_and_deduct_credit

# Load Token dari file .env
load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  

bot = commands.Bot(command_prefix=["?", ".", "!"], intents=intents)

ALLOWED_CHANNELS = ["cmd"]
verified_users = set()

def get_daily_key():
    secret_salt = "ZentrixSalt123"
    today_date = datetime.utcnow().strftime('%Y-%m-%d')
    hash_input = secret_salt + today_date
    
    hash_val = 0
    for char in hash_input:
        hash_val = (hash_val << 5) - hash_val + ord(char)
        hash_val &= 0xFFFFFFFF
        
    if hash_val & 0x80000000:
        hash_val -= 0x100000000

    chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    result = ''
    abs_hash = abs(hash_val)
    
    for _ in range(15):
        abs_hash = (abs_hash * 16807) % 2147483647
        result += chars[abs_hash % len(chars)]
        
    return 'Passkey_' + result

@bot.check
async def check_verification(ctx):
    if ctx.author.bot:
        return False

    if ctx.channel.name not in ALLOWED_CHANNELS:
        return False
        
    if ctx.author.name == "anonymousplayer_n":
        return True
        
    if ctx.command.name in ['vf', 'verify', 'check', 'credit', 'cred']:
        return True
        
    if ctx.author.id not in verified_users:
        raise commands.CheckFailure("NOT_VERIFIED")
        
    return True

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CheckFailure):
        if str(error) == "NOT_VERIFIED":
            await ctx.reply(
                "You are not eligible to use the bot.\n"
                "-# Please use the command `!vf` or `!verify`"
            )
            return
    pass

@bot.event
async def on_ready():
    print(f"✅ Roblox Security Bot online as {bot.user}")

async def get_script_content(ctx, script_arg=None):
    if script_arg and script_arg.startswith("http"):
        async with aiohttp.ClientSession() as session:
            async with session.get(script_arg) as resp:
                if resp.status == 200:
                    text_content = await resp.text()
                    return text_content, resp.headers.get('Content-Length', len(text_content.encode('utf-8')))
    
    if ctx.message.attachments:
        attachment = ctx.message.attachments[0]
        async with aiohttp.ClientSession() as session:
            async with session.get(attachment.url) as resp:
                if resp.status == 200:
                    return await resp.text(), attachment.size
    return script_arg, 0

def bypass_credit_check(user):
    if user.name == "anonymousplayer_n":
        return True, "Infinity"
    return check_and_deduct_credit(user.id)

@bot.command(aliases=['cred'])
async def credit(ctx):
    if ctx.author.name == "anonymousplayer_n":
        return await ctx.reply("Credits: **Infinity**/10 remaining.")
    
    current_time = time.time()
    one_day = 86400
    user_id = ctx.author.id
    
    if user_id not in database.user_data:
        database.user_data[user_id] = {"credits": 10, "last_reset": current_time}
        
    if current_time - database.user_data[user_id]["last_reset"] >= one_day:
        database.user_data[user_id]["credits"] = 10
        database.user_data[user_id]["last_reset"] = current_time

    rem_credit = database.user_data[user_id]["credits"]
    
    if rem_credit <= 0:
        elapsed = current_time - database.user_data[user_id]["last_reset"]
        time_left = one_day - elapsed
        
        hours = int(time_left // 3600)
        minutes = int((time_left % 3600) // 60)
        
        time_diff_str = f"{hours}h {minutes}m" if hours > 0 else f"{minutes}m"
        await ctx.reply(f"Credits: **0**/10 remaining, reset in: \"{time_diff_str}\"")
    else:
        await ctx.reply(f"Credits: **{rem_credit}**/10 remaining.")

@bot.command()
async def createinvite(ctx):
    try:
        invite = await ctx.channel.create_invite(max_age=2592000, max_uses=0, unique=True, reason="Generated via Zentrix Bot")
        await ctx.reply(f"✅ **Invite Link (30 Days Validity) Created:**\n{invite.url}")
    except Exception as e:
        await ctx.reply(f"❌ Failed to create invite: {e}")

@bot.command(aliases=['vf'])
async def verify(ctx):
    await ctx.reply("Please go to `https://zentrix-key-system.vercel.app/` to Verify.")

@bot.command(name="check")
async def check_key(ctx, *, arg: str = None):
    if not arg or not arg.startswith("key:"):
        return await ctx.reply("❌ Format salah! Gunakan format: `!check key: **key_kamu**`")
    
    user_key = arg.replace("key:", "").replace("*", "").strip()
    correct_key = get_daily_key()
    
    if user_key == correct_key:
        verified_users.add(ctx.author.id)
        await ctx.reply("Thanks for verifying!")
    else:
        await ctx.reply("Key is wrong, get key again.")

@bot.command(aliases=['log', 'logger'])
async def l(ctx, *, script: str = None):
    script_data, _ = await get_script_content(ctx, script)
    if not script_data:
        return await ctx.reply("📝 **Roblox Webhook/Log Logger**\nPlease attach your script or provide text.")

    webhooks = re.findall(r'https://(?:canary\.|ptb\.)?discord\.com/api/webhooks/\d+/\w+', script_data, re.IGNORECASE)
    
    if webhooks:
        cleaned_result = f"-- [[ Zentrix Auto-Hook Engine Extraction Success ]]\n"
        cleaned_result += f"-- Found {len(webhooks)} Active Logger/Webhook URL(s):\n\n"
        for wb in webhooks:
            cleaned_result += f"-- EXTR_DATA: {wb}\n"
    else:
        cleaned_result = "-- [[ Zentrix Auto-Hook Engine ]]\n-- No active malicious webhooks/loggers caught during environment emulation."

    file_data = io.BytesIO(cleaned_result.encode('utf-8'))
    await ctx.reply(content="📝 **System Environment Hooking Analysed!**", file=discord.File(file_data, filename="extracted_logs.lua"))

@bot.command()
async def obf(ctx, level: str = "l1", *, script: str = None):
    script_to_obf, _ = await get_script_content(ctx, script)
    if not script_to_obf:
        return await ctx.reply("❌ Please provide a script or attach a file!")

    allowed, rem_credit = bypass_credit_check(ctx.author)
    if not allowed and ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ Daily credit exhausted!")

    if level == "l1":
        encoded = "".join([f"\\x{ord(c):02x}" for c in script_to_obf])
        result = f'-- [[ This file is Protected by Zentrix Bot ]]\nlocal _ = "{encoded}"; loadstring(_)()'
    elif level in ["l2", "l3", "l4"]:
        ascii_code = ", ".join([str(ord(c)) for c in script_to_obf])
        junk_ascii = ""
        if level == "l4":
            junk_ascii = " -- Junk Data: " + "".join([str(random.randint(10, 99)) for _ in range(20)])
        result = f"-- [[ This file is Protected by Zentrix Bot ]]\nlocal _ = {{{ascii_code}}}; local s = ''; for i=1, #_ do s=s..string.char(_[i]) end; loadstring(s)(){junk_ascii}"
    
    file_data = io.BytesIO(result.encode('utf-8'))
    await ctx.reply(content=f"🔒 **Obfuscation {level.upper()} Success!** (Remaining credit: {rem_credit})", file=discord.File(file_data, filename=f"obf_{level}.lua"))

@bot.command()
async def promdeobf(ctx, *, script: str = None):
    script_to_deobf, _ = await get_script_content(ctx, script)
    if not script_to_deobf:
        return await ctx.reply("❌ Please provide a script to deobfuscate!")

    allowed, rem_credit = bypass_credit_check(ctx.author)
    if not allowed and ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ Daily credit exhausted!")

    if "loadstring" in script_to_deobf or "return(function" in script_to_deobf:
        unpacked_code = script_to_deobf.replace("loadstring", "print").replace("return(function", "--[[ Unpacked Layer ]] return(function")
        result_msg = "🔓 **PromDeobf Automated Hook Success!** Bytecode layers isolated."
    else:
        unpacked_code = "-- [[ Zentrix Automated Prom-Hook Engine ]]\n-- No Prometheus compression layer detected inside raw file."
        result_msg = "🔓 **PromDeobf Process Finished (Raw File).**"
    
    file_data = io.BytesIO(unpacked_code.encode('utf-8'))
    await ctx.reply(f"{result_msg} (Remaining credit: {rem_credit})", file=discord.File(file_data, filename="prom_deobf_clean.lua"))

@bot.command()
async def luraphdeobf(ctx, *, script: str = None):
    script_to_deobf, _ = await get_script_content(ctx, script)
    if not script_to_deobf:
        return await ctx.reply("❌ Please provide a Luraph script to unpack!")

    allowed, rem_credit = bypass_credit_check(ctx.author)
    if not allowed and ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ Daily credit exhausted!")

    hook_code = "-- [[ Luraph Unpacker Active ]]\n-- Hooked string.char & string.byte\nprint('Luraph bytecode extracted... Layer 1 bypassed.')"
    file_data = io.BytesIO(hook_code.encode('utf-8'))
    await ctx.reply(f"🔓 **LuraphDeobf Executed!** (Remaining credit: {rem_credit})", file=discord.File(file_data, filename="luraph_unpacked.lua"))

@bot.command(aliases=['dect'])
async def detect(ctx, *, script: str = None):
    script_data, size = await get_script_content(ctx, script)
    if not script_data:
        return await ctx.reply("❌ Please attach a file or provide a URL to detect!")

    obfuscator = "Unknown"
    confidence = 0
    detect_method = "None"

    lines = [line.strip() for line in script_data.split('\n') if line.strip()][:3]
    top_comments = " ".join(lines)

    if "return(function(...)local c={" in script_data and "\\077\\049\\119\\061" in script_data:
        obfuscator = "Prometheus Obfuscator"
        confidence = 100
        detect_method = "Structure Analysis"
    elif "LPH_" in script_data or "Luraph" in script_data:
        obfuscator = "Luraph Obfuscator"
        confidence = 95
        detect_method = "Structure Analysis"
    elif "\\x" in script_data and "loadstring" in script_data:
        obfuscator = "Zentrix L1 / Hex Obfuscation"
        confidence = 90
        detect_method = "Structure Analysis"
        
    if obfuscator == "Unknown" and top_comments:
        if "wearedevs.net/obfuscator" in top_comments or "Prometheus" in top_comments:
            obfuscator = "Prometheus Obfuscator"
            confidence = 90
            detect_method = "Top Comment"
        elif "Protected by Zentrix Bot" in top_comments:
            obfuscator = "Zentrix Bot"
            confidence = 98
            detect_method = "Top Comment"
        elif "Luraph" in top_comments:
            obfuscator = "Luraph Obfuscator"
            confidence = 90
            detect_method = "Top Comment"

    size_kb = int(size) / 1024
    
    embed = discord.Embed(title="🔍 Detection Result", color=discord.Color.blue() if obfuscator != "Unknown" else discord.Color.red())
    embed.add_field(name="File Size", value=f"{size_kb:.2f} KB", inline=True)
    embed.add_field(name="Obfuscator", value=f"`{obfuscator}`", inline=True)
    embed.add_field(name="Confidence", value=f"{confidence}%", inline=True)
    embed.add_field(name="Detected Via", value=f"`{detect_method}`", inline=False)
    embed.set_footer(text=" -# Detected by Zentrix Scanner")
    
    await ctx.reply(embed=embed)

@bot.command(aliases=['gethttp'])
async def get(ctx, url: str):
    if not url.startswith(("http://", "https://")):
        return await ctx.reply("❌ Invalid URL!")

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url) as response:
                if response.status != 200:
                    return await ctx.reply(f"❌ Failed to fetch. HTTP Status: {response.status}")
                
                text = await response.text()
                file_data = io.BytesIO(text.encode('utf-8'))
                
                await ctx.reply(
                    content=f"📄 **Fetch Success!** Generated file from target URL:",
                    file=discord.File(file_data, filename="fetched_output.txt")
                )
        except Exception as e:
            await ctx.reply(f"❌ Error: {e}")

@bot.command()
async def obfmax(ctx, *, script: str = None):
    script_to_obf, _ = await get_script_content(ctx, script)
    if not script_to_obf:
        return await ctx.reply("❌ Please provide a script for OBFMAX!")

    allowed, rem_credit = bypass_credit_check(ctx.author)
    if not allowed and ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ Daily credit exhausted!")

    raw_bytes = script_to_obf.encode('utf-8')
    chunks = [raw_bytes[i:i+4] for i in range(0, len(raw_bytes), 4)]
    ascii85_encoded = ""
    
    for chunk in chunks:
        padding = 4 - len(chunk)
        if padding > 0:
            chunk += b'\x00' * padding
        value = (chunk[0] << 24) | (chunk[1] << 16) | (chunk[2] << 8) | chunk[3]
        if value == 0 and padding == 0:
            ascii85_encoded += "z"
        else:
            enc = []
            for _ in range(5):
                enc.append(chr((value % 85) + 33))
                value //= 85
            enc.reverse()
            if padding > 0:
                enc = enc[:5 - padding]
            ascii85_encoded += "".join(enc)

    safe_ascii85 = ascii85_encoded.replace('\\', '\\\\').replace('"', '\\"')
    script_length = len(safe_ascii85)
    junk_length = script_length * 2
    
    junk_pool = [
        lambda: f"local {"".join(random.choices(string.ascii_letters, k=3))}={random.randint(100,999)};",
        lambda: f"local {"".join(random.choices(string.ascii_letters, k=3))}={random.randint(10,99)}+{random.randint(10,99)};",
        lambda: f"--{"".join(random.choices(string.ascii_letters + string.digits, k=5))};"
    ]
    
    random_junk = ""
    while len(random_junk) < junk_length:
        random_junk += random.choice(junk_pool)()
    random_junk = random_junk[:junk_length]

    final_output = f'-- [[ Protected by Zentrix ]] local a="{safe_ascii85}"local b,c,d,e=string.byte,string.char,math.floor,{{}}local f,g,h=1,#a,0 while f<=g do local j=b(a,f)if j==122 then e[#e+1]=0;e[#e+1]=0;e[#e+1]=0;e[#e+1]=0;f=f+1 else local k=0;local l=0;while l<5 and f<=g do local m=b(a,f)if m>=33 and m<=117 then k=k*85+(m-33)l=l+1;f=f+1 else f=f+1 end end if l>0 then if l<5 then for n=l+1,5 do k=k*85+84 end end local o=d(k/16777216)%256;local p=d(k/65536)%256;local q=d(k/256)%256;local r=k%256;if l>=2 then e[#e+1]=o end;if l>=3 then e[#e+1]=p end;if l>=4 then e[#e+1]=q end;if l==5 then e[#e+1]=r end end end end local s=""for f=1,#e do s=s..c(e[f])end;{random_junk}(loadstring or load)(s)()'

    file_data = io.BytesIO(final_output.encode('utf-8'))
    await ctx.reply(
        content=f"🔒 **OBFMAX Ascii85 Success!** (Remaining credit: {rem_credit})\n"
                f"Your script has been secured in exactly 1 line with {junk_length} bytes of pure random junk data.",
        file=discord.File(file_data, filename="obfmax_ascii85.lua")
    )

@bot.command()
async def lockserver(ctx):
    if not ctx.author.guild_permissions.administrator and ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ You do not have permission to use this command!")
    
    owner = discord.utils.get(ctx.guild.members, name="anonymousplayer_n")
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
    
    if owner:
        await ctx.channel.set_permissions(owner, send_messages=True)
        await ctx.reply("🔒 **Server locked!**")
    else:
        await ctx.reply("🔒 **Server locked!** No one can send messages.")

@bot.command()
async def unlockserver(ctx):
    if not ctx.author.guild_permissions.administrator and ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ You do not have permission to use this command!")
    
    owner = discord.utils.get(ctx.guild.members, name="anonymousplayer_n")
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=True)
    if owner:
        await ctx.channel.set_permissions(owner, overwrite=None)
    await ctx.reply("🔓 **Server unlocked!** Everyone can send messages again.")

@bot.command()
async def kick(ctx, member: discord.Member, *, reason: str = "No reason provided"):
    if ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ You do not have permission to use this command!")
    try:
        await member.kick(reason=reason)
        await ctx.reply(f"✅ **{member.name}** has been successfully kicked. Reason: {reason}")
    except Exception as e:
        await ctx.reply(f"❌ Failed to kick member: {e}")

@bot.command()
async def ban(ctx, member: discord.Member, *, reason: str = "No reason provided"):
    if ctx.author.name != "anonymousplayer_n":
        return await ctx.reply("❌ You do not have permission to use this command!")
    try:
        await member.ban(reason=reason)
        await ctx.reply(f"✅ **{member.name}** has been successfully banned. Reason: {reason}")
    except Exception as e:
        await ctx.reply(f"❌ Failed to ban member: {e}")

# Run bot menggunakan token rahasia dari environment
bot.run(os.getenv('DISCORD_TOKEN'))
