import asyncio
import datetime as dt
import os
import random
import re
import threading
import time

import discord as dc
from discord.ext import commands
from flask import Flask
import requests

# --- MONGODB SETUP ---
from pymongo import MongoClient
MONGO_URL = os.getenv('MONGO_URL')
client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
db = client['gangster_bot']
users_col = db['users']

app = Flask(__name__)
@app.route('/')
def home():
    return "Gangster Bot Online!"

def run_flask():
    app.run(host='0.0.0.0', port=10000)
threading.Thread(target=run_flask).start()

intents = dc.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix='!', intents=intents)
GROQ_KEY = os.getenv("GROQ_API_KEY")

# --- DB FUNCTIONS ---
def get_user(uid):
    uid = str(uid)
    u = users_col.find_one({"_id": uid})
    if not u:
        u = {"_id": uid, "coins": 1000, "role": "Chotu", "rank": "Chotu", "weapon": "None", "business": "None", "territory": "None", "jail": 0, "last_collect": 0, "last_car": 0}
        users_col.insert_one(u)
    return u

def save_user(u):
    u2 = {k:v for k,v in u.items() if k != "_id"}
    users_col.update_one({"_id": u["_id"]}, {"$set": u2}, upsert=True)

def save():
    pass

def is_owner(ctx_or_msg):
    # Boss = Jis server ka Owner hai, wahi Boss
    try:
        return ctx_or_msg.author.id == ctx_or_msg.guild.owner_id
    except:
        return False

# --- ROAST LINES - Bina Gali Ke, Par Khatarnak ---
ROAST_LINES = [
    "Oye chhotu, Boss se panga? Teri to server me aane ki bhi aukat nahi hai, Boss se panga lega? Chal 10 min corner me baith! 😎",
    "Boss ko bolne se pehle apni aukat dekh le. Tu abhi Chotu hai, Boss Don hai. Samjha? 🔥",
    "Abe tujhe kisne bola Boss ko bolne ko? Ab 10 min muh band rakh, warna aur bajega!",
    "Boss ke samne sher ban raha tha, ab billi ban ke timeout me baith! 😂",
    "Teri itni himmat? Boss ke area me aake Boss ko hi bol raha hai? Chal nikal, 10 min ki saza!",
]

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        retry = int(error.retry_after)
        h = retry // 3600; m = (retry % 3600) // 60; s = retry % 60
        if h > 0: time_bacha = f"{h} ghante {m} minute"
        elif m > 0: time_bacha = f"{m} minute {s} second"
        else: time_bacha = f"{s} second"
        await ctx.send(f"{ctx.author.mention} Abhi nahi! {time_bacha} baad aana 😎")
        return
    print(f"ERROR: {error}", flush=True)
    await ctx.send(f"Error aaya: {error}")

@bot.event
async def on_ready():
    print(f'Bot {bot.user} is Online!')
    await bot.change_presence(activity=dc.Game(name="!helpme | Gangster Life"))

# ============ TERA PURANA ECONOMY SYSTEM - SAME ============
@bot.command()
async def ping(ctx):
    await ctx.send("Pong! Bot zinda hai")

@bot.command()
async def balance(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    rank = u.get("rank", u.get("role", "Chotu"))
    color = 0x95a5a6
    if rank == "Gangster": color = 0x3498db
    elif rank == "Don": color = 0xe74c3c
    elif rank == "Mafia King": color = 0xf1c40f
    embed = dc.Embed(title=f"💰 {ctx.author.display_name} ka Balance", color=color)
    embed.add_field(name="🪙 G-Coins", value=f"{u.get('coins', 0)}", inline=True)
    embed.add_field(name="🏆 Rank", value=f"{rank}", inline=True)
    embed.add_field(name="🔫 Weapon", value=f"{u.get('weapon', 'None')}", inline=True)
    embed.add_field(name="🏪 Business", value=f"{u.get('business', 'None')}", inline=True)
    embed.add_field(name="📍 Territory", value=f"{u.get('territory', 'None')}", inline=True)
    embed.set_thumbnail(url=ctx.author.display_avatar.url)
    embed.set_footer(text="Gangster Bot | Keep Grinding 💪")
    await ctx.send(embed=embed)

@bot.command()
@commands.cooldown(1, 86400, commands.BucketType.user)
async def daily(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    u['coins'] += 500; save_user(u)
    await ctx.send(f"{ctx.author.mention} Roz ka hafta mil gaya! +500 coins")

@bot.command()
@commands.cooldown(1, 1200, commands.BucketType.user)
async def work(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    earn = random.randint(100, 400); u['coins'] += earn; save_user(u)
    await ctx.send(f"{ctx.author.mention} Kaam karke {earn} coins kamaye!")

@bot.command()
async def crime(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    if u['jail'] == 1:
        await ctx.send("Tu abhi Jail me hai! Pehle !lawyer likh"); return
    if random.randint(1, 100) <= 40:
        fine = random.randint(200, 500); u['coins'] = max(0, u['coins'] - fine); u['jail'] = 1; save_user(u)
        await ctx.send(f"Police ne pakad liya {ctx.author.mention}! Fine: -{fine} coins | Jail ho gayi!")
    else:
        earn = random.randint(500, 1500); u['coins'] += earn; save_user(u)
        await ctx.send(f"Bank loot liya {ctx.author.mention}! +{earn} coins")

@bot.command()
async def lawyer(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    if u['jail'] == 0: await ctx.send("Tu jail me hai hi nahi!"); return
    if u['coins'] < 500: await ctx.send("Lawyer ke liye 500 coins chahiye!"); return
    u['coins'] -= 500; u['jail'] = 0; save_user(u)
    await ctx.send(f"Lawyer ne {ctx.author.mention} ko jail se bahar nikal diya! -500 coins")

@bot.command()
async def give(ctx, member: dc.Member = None, amount: int = 0):
    if member is None:
        await ctx.send("Kisko dega? Aise likh: `!give @Banda 500`"); return
    if member.id == ctx.author.id:
        await ctx.send("Khud ko hi dega kya? 😂"); return
    if amount <= 0:
        await ctx.send("Amount 0 se zyada hona chahiye!"); return
    me = get_user(ctx.author.id); target = get_user(member.id)
    if me['coins'] < amount:
        await ctx.send(f"Tere paas itne nahi hai! Tere paas {me['coins']} hai"); return
    me['coins'] -= amount; target['coins'] += amount; save_user(me); save_user(target)
    await ctx.send(f"{ctx.author.mention} ne {member.mention} ko {amount} coins diye! 💸")

@bot.command()
async def shop(ctx):
    embed = dc.Embed(title="🛒 GANGSTER SHOP", description="Apna paisa sahi jagah lagao, Chotu se Don bano! 💪", color=0xf1c40f)
    embed.add_field(name="🏆 ROLES", value="**Chotu** - 500\n`!buy chotu`\n**Don** - 5000\n`!buy don`\n**Mafia King** - 20000\n`!buy mafia`", inline=False)
    embed.add_field(name="🔫 WEAPONS", value="**Pistol** - 3000\n`!buy pistol`\n**AK-47** - 10000\n`!buy ak47`", inline=False)
    embed.add_field(name="🏪 BUSINESS", value="**Chai Dukaan** - 5000\n`!buy chai`\n**Car Showroom** - 20000\n`!buy car`", inline=False)
    embed.add_field(name="📍 TERRITORY", value="**Delhi** - 15000\n`!buy delhi`\n**Mathura** - 10000\n`!buy mathura`", inline=False)
    embed.set_footer(text="Gangster Bot | Paise bachao, Empire banao 👑")
    await ctx.send(embed=embed)

@bot.command()
async def buy(ctx, item=None):
    u = get_user(ctx.author.id)
    prices = {"chotu": (500, "role", "Chotu Gangster"), "don": (5000, "role", "Don"), "mafia": (20000, "role", "Mafia King"), "pistol": (3000, "weapon", "Pistol"), "ak47": (10000, "weapon", "AK-47"), "chai": (5000, "business", "Chai Dukaan"), "car": (20000, "business", "Car Showroom"), "delhi": (15000, "territory", "Delhi"), "mathura": (10000, "territory", "Mathura")}
    if item not in prices:
        await ctx.send("!shop dekh ke !buy chotu / don / pistol / chai / delhi likh"); return
    price, typ, name = prices[item]
    if u['coins'] < price:
        await ctx.send(f"Paisa kam hai! Chahiye {price}, tere paas {u['coins']} hai"); return
    u['coins'] -= price; u[typ] = name
    if typ == "role": u["rank"] = name
    save_user(u)
    await ctx.send(f"{ctx.author.mention} ne khareed liya {name}!")

@bot.command()
async def collect(ctx):
    u = get_user(ctx.author.id); now = time.time(); income = 0
    if u['business'] == "Chai Dukaan":
        last = u.get('last_collect', 0)
        if now - last < 1200:
            left = int((1200 - (now - last)) // 60); await ctx.send(f"Abhi dukan me paisa nahi aaya! {left} minute baad aana"); return
        u['last_collect'] = now; income = 1000
    elif u['business'] == "Car Showroom":
        last = u.get('last_car', 0)
        if now - last < 86400:
            left = int((86400 - (now - last)) // 3600); await ctx.send(f"Car Showroom ka paisa 24 ghante baad milega! Abhi {left} ghante bache hain."); return
        u['last_car'] = now; income = 10000
    else:
        await ctx.send("Pehle '!shop' se koi Business khareed!"); return
    if u['territory'] == "Delhi": income += 2000
    if u['territory'] == "Mathura": income += 1000
    u['coins'] += income; save_user(u)
    await ctx.send(f"💰 Dukan se {income} G-Coins collect kar liye!")

@bot.command()
async def dice(ctx, amount: int = None):
    if amount is None or amount <= 0: await ctx.send("Aise likh: !dice 500"); return
    u = get_user(ctx.author.id)
    if u['coins'] < amount: await ctx.send(f"Tere paas {u['coins']} hai"); return
    roll = random.randint(1, 6)
    if roll >= 4: u['coins'] += amount; save_user(u); await ctx.send(f"🎲 Dice me **{roll}** aaya! Tu JEET gaya! +{amount} coins!")
    else: u['coins'] -= amount; save_user(u); await ctx.send(f"🎲 Dice me **{roll}** aaya! Tu HAAR gaya! -{amount} coins!")

@bot.command(aliases=["cf"])
async def coinflip(ctx, choice: str = None, amount: int = None):
    if choice is None or amount is None or amount <= 0: await ctx.send("Aise likh: !coinflip head 500"); return
    choice = choice.lower().replace("heads","head").replace("tails","tail")
    if choice not in ["head","tail"]: await ctx.send("Sirf head ya tail!"); return
    u = get_user(ctx.author.id)
    if u['coins'] < amount: await ctx.send(f"Tere paas {u['coins']} hai"); return
    result = random.choice(["head","tail"])
    if result == choice: u['coins'] += amount; save_user(u); await ctx.send(f"🪙 **{result}** aaya! JEET gaya! +{amount}")
    else: u['coins'] -= amount; save_user(u); await ctx.send(f"🪙 **{result}** aaya! HAAR gaya! -{amount}")

@bot.command()
async def gangwar(ctx):
    gangs = ["Red Gang", "Black Mafia", "Desi Gangsters", "Don Squad"]
    winner = random.choice(gangs)
    await ctx.send(f"GANG WAR START! {winner} jeet gayi! Pure server ka tax unko mila!")

@bot.command()
async def leaderboard(ctx):
    top = list(users_col.find().sort("coins", -1).limit(5))
    msg = "TOP GANGSTER\n"
    for i, d in enumerate(top, 1):
        msg += f"{i}. <@{d['_id']}> - {d.get('coins',0)} coins - {d.get('role','Chotu')}\n"
    await ctx.send(msg)

# ============ NAYA - TICKET + MODERATION ============
@bot.command()
async def ticket(ctx, *, reason="Help chahiye"):
    overwrites = {
        ctx.guild.default_role: dc.PermissionOverwrite(read_messages=False),
        ctx.author: dc.PermissionOverwrite(read_messages=True, send_messages=True),
        ctx.guild.me: dc.PermissionOverwrite(read_messages=True, send_messages=True)
    }
    ch = await ctx.guild.create_text_channel(f"ticket-{ctx.author.name}", overwrites=overwrites)
    await ch.send(f"{ctx.author.mention} Ji sir, batayie kya help chahiye? 😎\n**Reason:** {reason}\nStaff apply karna hai? Khelne me dikkat hai? Yahan likh do.")
    await ctx.send(f"Ticket ban gaya {ctx.author.mention} -> {ch.mention}")

@bot.command()
async def close(ctx):
    if "ticket-" in ctx.channel.name:
        await ctx.send("Ticket band ho raha hai..."); await asyncio.sleep(2); await ctx.channel.delete()
    else:
        await ctx.send("Ye ticket channel nahi hai!")

@bot.command()
async def ban(ctx, member: dc.Member = None, *, reason="Boss ne bola"):
    if not is_owner(ctx): await ctx.send("Ye sirf Server Owner kar sakta hai!"); return
    if not member: await ctx.send("Kisko? `!ban @Banda`"); return
    await member.ban(reason=reason); await ctx.send(f"Ho gaya Boss! {member.mention} ko ban kar diya! 🔥")

@bot.command()
async def kick(ctx, member: dc.Member = None):
    if not is_owner(ctx): await ctx.send("Ye sirf Server Owner kar sakta hai!"); return
    if not member: await ctx.send("Kisko? `!kick @Banda`"); return
    await member.kick(); await ctx.send(f"Ho gaya Boss! {member.mention} ko kick kar diya!")

@bot.command()
async def mute(ctx, member: dc.Member = None, minutes: int = 10):
    if not is_owner(ctx): await ctx.send("Ye sirf Server Owner kar sakta hai!"); return
    if not member: await ctx.send("Kisko? `!mute @Banda 10`"); return
    await member.timeout(dt.timedelta(minutes=minutes), reason="Boss ne bola")
    await ctx.send(f"Ho gaya Boss! {member.mention} ko {minutes} min mute kar diya!")

@bot.command()
async def unmute(ctx, member: dc.Member = None):
    if not is_owner(ctx): await ctx.send("Ye sirf Server Owner kar sakta hai!"); return
    if not member: await ctx.send("Kisko?"); return
    await member.timeout(None); await ctx.send(f"{member.mention} ko unmute kar diya Boss!")

@bot.command()
async def helpme(ctx):
    await ctx.send("**GANGSTER BOT - BODYGUARD MODE**\n\n💰 !balance / !daily / !work / !crime\n🛒 !shop / !buy / !collect\n🎲 !dice / !coinflip / !gangwar\n🎟️ !ticket - Ticket banao / !close - Ticket band\n🛡️ !ban / !kick / !mute / !unmute - Sirf Owner\n👑 Gangster se baat karo - 'gangster isko timeout de'")

# ============ BODYGUARD - EK HI on_message (FIXED) ============
@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    text = message.content.lower()
    owner_id = message.guild.owner_id
    is_boss = message.author.id == owner_id

    # --- 1. AUTO BODYGUARD: Koi Owner ko tag karke ganda bole ---
    BAD_WORDS = ["gandu", "madarchod", "bhosdi", "chutiya", "mc", "bc", "bkl", "laude", "harami", "kutta", "randi"]
    is_targeting_owner = False
    if message.guild.owner in message.mentions:
        is_targeting_owner = True
    if message.reference and message.reference.resolved and message.reference.resolved.author.id == owner_id:
        is_targeting_owner = True

    if is_targeting_owner and not is_boss and any(w in text for w in BAD_WORDS):
        try: await message.delete()
        except: pass
        try: await message.author.timeout(dt.timedelta(minutes=10), reason="Owner ko ganda bola")
        except: pass
        roast = random.choice(ROAST_LINES)
        await message.channel.send(f"{message.author.mention} {roast}")
        return

    # --- 2. BOSS COMMANDS: "gangster ..." ---
    if "gangster" in text:
        if not is_boss:
            await message.channel.send("Tu nahi bol sakta, main sirf apne Boss (Server Owner) ki sunta hun! 😎")
            await bot.process_commands(message)
            return

        # Target nikalo
        others = [m for m in message.mentions if m.id != bot.user.id]
        target = others[0] if others else None

        # A) Kya kar sakte ho?
        if "kya kar sakte" in text or "kya-kya" in text or "kya kar" in text:
            await message.channel.send("Boss, aap bas naam lo... Jisko bologe usko **Ban** kar dunga, **Mute** kar dunga, **Timeout** de dunga, **Kick** kar dunga. Aur bologe to uski aisi **Roast** kar dunga ki poora server has has ke pagal ho jayega! 😎 Aapke liye to kuch bhi kar dunga Boss!")
            await bot.process_commands(message); return

        # B) Roast
        if "roast" in text and target:
            roast = random.choice(ROAST_LINES)
            await message.channel.send(f"{target.mention} {roast}")
            await bot.process_commands(message); return

        # C) Timeout / Mute
        if "timeout" in text or "mute" in text:
            if not target: await message.channel.send("Kisko Boss?"); await bot.process_commands(message); return
            minutes = 10
            if "1 ghanta" in text or "60" in text: minutes = 60
            elif "5 minute" in text: minutes = 5
            elif "30 minute" in text: minutes = 30
            try:
                await target.timeout(dt.timedelta(minutes=minutes), reason="Boss ne bola")
                await message.channel.send(f"Ho gaya Boss! {target.mention} ko {minutes} minute timeout kar diya! 🔥")
            except Exception as e:
                print(e); await message.channel.send("Nahi ho paya Boss, mere paas permission nahi hai!")
            await bot.process_commands(message); return

        # D) Ban
        if "ban" in text:
            if not target: await message.channel.send("Kisko Boss?"); await bot.process_commands(message); return
            try:
                await target.ban(reason="Boss ne bola"); await message.channel.send(f"Ho gaya Boss! {target.mention} ko ban kar diya! 🔥")
            except: await message.channel.send("Nahi ho paya Boss!")
            await bot.process_commands(message); return

        # E) Kick
        if "kick" in text:
            if not target: await message.channel.send("Kisko Boss?"); await bot.process_commands(message); return
            try:
                await target.kick(); await message.channel.send(f"Ho gaya Boss! {target.mention} ko kick kar diya!")
            except: await message.channel.send("Nahi ho paya Boss!")
            await bot.process_commands(message); return

        # F) Coins / Business / Role dena - "gangster isko 500 coins de do"
        if target and ("de do" in text or "de de" in text or "kar do" in text or "kar de" in text):
            u = get_user(target.id)
            clean = text
            for m in message.mentions:
                clean = clean.replace(f"<@{m.id}>", "").replace(f"<@!{m.id}>", "")
            # SET coins
            if "kar do" in clean or "kar de" in clean:
                mm = re.search(r'(\d+(?:\.\d+)?)\s*(k|m)?', clean)
                if mm:
                    num = float(mm.group(1))
                    if mm.group(2) == "k": num *= 1000
                    if mm.group(2) == "m": num *= 1000000
                    u['coins'] = int(num); save_user(u)
                    await message.channel.send(f"Ho gaya Boss! {target.mention} ke coins {int(num)} kar diye 💰")
                    await bot.process_commands(message); return
            coin_match = re.search(r'(\d+(?:\.\d+)?)\s*(k|m)?\s*coin', clean)
            if coin_match:
                amt = float(coin_match.group(1))
                if coin_match.group(2) == "k": amt *= 1000
                if coin_match.group(2) == "m": amt *= 1000000
                u['coins'] += int(amt); save_user(u)
                await message.channel.send(f"Ho gaya Boss! {target.mention} ko {int(amt)} coins de diye 💰")
                await bot.process_commands(message); return
            names = {"chai": "Chai Dukaan", "car": "Car Showroom", "showroom": "Car Showroom", "delhi": "Delhi Territory", "mumbai": "Mumbai Territory", "mathura": "Mathura Territory", "pistol": "Pistol", "chotu": "Chotu Gangster", "don": "Don", "mafia": "Mafia King"}
            for k, full in names.items():
                if k in text:
                    if k in ["chotu","don","mafia"]: u['rank'] = full; u['role'] = full
                    elif k in ["pistol"]: u['weapon'] = full
                    elif "territory" in full.lower(): u['territory'] = full
                    else: u['business'] = full
                    save_user(u); await message.channel.send(f"Ho gaya Boss! {target.mention} ko {full} de diya 👑")
                    await bot.process_commands(message); return

        # G) Pucho - "gangster iske paas kya hai?"
        if target and ("kya hai" in text or "kaun" in text or "konsa" in text):
            u = get_user(target.id)
            await message.channel.send(f"{target.mention} ke paas - Coins: {u['coins']}, Business: {u['business']}, Territory: {u['territory']}, Weapon: {u['weapon']} 🏪")
            await bot.process_commands(message); return

        # H) Normal baat - AI se jawab
        if not target:
            prompt = message.content
            try:
                r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
                    json={"model": "openai/gpt-oss-120b",
                          "messages": [{"role": "system", "content": "Tu Gangster hai, Mumbai ka bhai. Hinglish me baat kar, thoda attitude, thoda funny, chota jawab de."},
                                       {"role": "user", "content": prompt}]}, timeout=25)
                reply = r.json()["choices"][0]["message"]["content"]
                await message.reply(reply[:2000])
            except:
                await message.reply("Abe system hang ho gaya, thodi der baad bol!")
            await bot.process_commands(message); return

    await bot.process_commands(message)

bot.run(os.getenv('DISCORD_TOKEN'))
