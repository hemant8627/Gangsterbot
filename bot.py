import asyncio
import datetime as dt
import os
import random
import re
import threading
import time

import discord as dc
from discord.ext import commands, tasks
from discord import app_commands
from flask import Flask, request, jsonify

import requests

# --- MONGODB SETUP ---
from pymongo import MongoClient
MONGO_URL = os.getenv('MONGO_URL')
client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
db = client['gangster_bot']
users_col = db['users']
shops_col = db['shops']
gangster_col = db['gangster']  # collection for gangster tax system

app = Flask(__name__)

@app.route('/')
def home():
    return "Gangster Bot Online!"

@app.after_request
def add_cors(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST'
    return response

@app.route('/api/shops')
def get_shops():
    shops = list(shops_col.find({}, {"_id": 0}))
    return jsonify({"shops": shops})

@app.route('/api/add-shop', methods=['POST'])
def add_shop():
    data = request.json
    shops_col.insert_one(data)
    return jsonify({"status": "ok"})

def run_flask():
    app.run(host='0.0.0.0', port=10000)

threading.Thread(target=run_flask).start()

intents = dc.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)
GROQ_KEY = os.getenv("GROQ_API_KEY")

# --- DB FUNCTIONS ---
def get_user(uid):
    uid = str(uid)
    u = users_col.find_one({"_id": uid})
    if not u:
        u = {
            "_id": uid,
            "coins": 1000,
            "role": "Chotu",
            "rank": "Chotu",
            "weapon": "None",
            "business": "None",
            "territory": "None",
            "jail": 0,
            "last_collect": 0,
            "last_car": 0,
            "last_territory": 0,
            "daily_streak": 0,
            "last_daily": 0,
            "weekly_earnings": 0
        }
        users_col.insert_one(u)
    # Ensure fields exist
    for field, default in [("daily_streak", 0), ("last_daily", 0), ("weekly_earnings", 0)]:
        if field not in u:
            u[field] = default
    return u

def save_user(u):
    u2 = {k: v for k, v in u.items() if k != "_id"}
    users_col.update_one({"_id": u["_id"]}, {"$set": u2}, upsert=True)

def is_owner(ctx_or_msg):
    try:
        return ctx_or_msg.author.id == ctx_or_msg.guild.owner_id
    except:
        return False

# --- GANGSTER TAX HELPERS ---
async def rotate_gangster(guild):
    doc = gangster_col.find_one()
    prev_id = doc.get("user_id") if doc else None
    # Find top earner based on weekly_earnings
    top_user = users_col.find().sort("weekly_earnings", -1).limit(1)
    top_user = next(top_user, None)
    if not top_user:
        return
    new_id = top_user["_id"]
    now = time.time()
    gangster_col.update_one(
        {},
        {"$set": {"user_id": new_id, "start_time": now, "tax_collected": 0}},
        upsert=True,
    )
    users_col.update_many({}, {"$set": {"weekly_earnings": 0}})
    # Remove 👑 from previous gangster
    if prev_id:
        try:
            member = guild.get_member(int(prev_id))
            if member and member.display_name.startswith("👑 "):
                await member.edit(nick=member.display_name[2:].strip())
        except:
            pass
    # Add 👑 to new gangster
    try:
        member = guild.get_member(int(new_id))
        if member and not member.display_name.startswith("👑 "):
            await member.edit(nick=f"👑 {member.display_name}")
    except:
        pass

async def ensure_gangster(guild):
    doc = gangster_col.find_one()
    now = time.time()
    if not doc or now - doc.get("start_time", now) >= 7 * 86400:
        await rotate_gangster(guild)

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
        if h > 0:
            time_bacha = f"{h} ghante {m} minute"
        elif m > 0:
            time_bacha = f"{m} minute {s} second"
        else:
            time_bacha = f"{s} second"
        await ctx.send(f"{ctx.author.mention} Abhi nahi! {time_bacha} baad aana 😎")
        return
    print(f"ERROR: {error}", flush=True)
    await ctx.send(f"Error aaya: {error}")

# --- TICKET BUTTONS ---
class TranscriptView(dc.ui.View):
    def __init__(self, transcript_text):
        super().__init__(timeout=None)
        self.transcript_text = transcript_text

    @dc.ui.button(label="Show Transcript", style=dc.ButtonStyle.primary, emoji="👁️", custom_id="show_transcript_btn")
    async def show_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await interaction.response.send_message(f"```\n{self.transcript_text[:1900]}\n```", ephemeral=True)

class TicketButtons(dc.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @dc.ui.button(label="Claim", style=dc.ButtonStyle.primary, emoji="🙋", custom_id="ticket_claim_btn")
    async def claim(self, interaction: dc.Interaction, button: dc.ui.Button):
        await interaction.response.send_message(f"{interaction.user.mention} ne ticket claim kar liya ✅", ephemeral=False)

    @dc.ui.button(label="Close", style=dc.ButtonStyle.danger, emoji="🔒", custom_id="ticket_close_btn")
    async def close(self, interaction: dc.Interaction, button: dc.ui.Button):
        await interaction.response.send_message("Ticket 5 second me close ho raha hai... 🔒")
        messages = []
        async for msg in interaction.channel.history(limit=100, oldest_first=True):
            messages.append(f"{msg.author.display_name}: {msg.content}")
        transcript = "\n".join(messages) if messages else "Koi message nahi tha"
        log_ch = dc.utils.get(interaction.guild.channels, name="ticket-logs")
        if log_ch:
            log_embed = discord.Embed(title="🎫 Ticket Closed", description=f"**Ticket:** {interaction.channel.name}\n**Closed By:** {interaction.user.mention}\n**Messages:** {len(messages)}", color=discord.Color.red())
            await log_ch.send(embed=log_embed, view=TranscriptView(transcript))
        await asyncio.sleep(2)
        await interaction.channel.delete()
class PanelView(dc.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def make_ticket(self, interaction, ticket_type):
        guild = interaction.guild
        user = interaction.user
        category = dc.utils.get(guild.categories, name="TICKETS")
        if not category:
            category = await guild.create_category("TICKETS")
        for ch in category.channels:
            if ch.name == f"{ticket_type}-{user.name.lower()}":
                await interaction.response.send_message(f"Tera ticket pehle se khula hai {ch.mention}", ephemeral=True)
                return
        overwrites = {
            guild.default_role: dc.PermissionOverwrite(read_messages=False),
            user: dc.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: dc.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        channel = await guild.create_text_channel(f"{ticket_type}-{user.name}", category=category, overwrites=overwrites)
        if ticket_type == "help":
            title = "🆘 GENERAL HELP"
            desc = f"{user.mention} Apni problem batao, Staff aata hi hoga."
        else:
            title = "🎁 CLAIM REWARD"
            desc = f"{user.mention} Apna IGN aur kis cheez ka reward hai wo batao."
        cfg = load_ticket_config()
        staff_ids = cfg.get(str(interaction.guild.id), {}).get("staff_roles", [])
        ping_text = " ".join([f"<@&{rid}>" for rid in staff_ids])
        embed = dc.Embed(title=title, description=f"{desc}\n\n**Close ke liye:** Upar 🔒 dabao ya `ticket close gangster` likho.", color=dc.Color.green())
        await channel.send(content=f"{ping_text}\n{desc}\n\n**Close ke liye:**...", embed=embed, view=TicketButtons())
        await interaction.response.send_message(f"Tera ticket ban gaya {channel.mention} ✅", ephemeral=True)

    @dc.ui.button(label="General Help", style=dc.ButtonStyle.primary, emoji="🆘", custom_id="panel_help_btn")
    async def help_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await self.make_ticket(interaction, "help")

    @dc.ui.button(label="Claim Reward", style=dc.ButtonStyle.success, emoji="🎁", custom_id="panel_reward_btn")
    async def reward_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await self.make_ticket(interaction, "reward")
# ===== PRO HELP SYSTEM =====
HELP_DATA = {
    "setup": {
        "title": "⚙️ Discord Setup",
        "desc": "Server setup karne ke liye sirf 1 cmd hai!",
        "cmds": "`/ticketsetup` - Ticket Panel + Staff Role setup karne ke liye"
    },
    "coins": {
        "title": "💰 Coin System",
        "desc": "Coins kamane aur dekhne wali cmd!",
        "cmds": "`!balance` - Apne coins dekhne ke liye\n`!daily` - Daily reward lene ke liye\n`!work` - Kaam karke coins kamane ke liye\n`!crime` - Crime karke coins churane ke liye"
    },
    "games": {
        "title": "🎲 Fun / Games",
        "desc": "Masti aur games wali cmd!",
        "cmds": "`!coinflip` - Coinflip khelne ke liye\n`!dice` - Dice khelne ke liye\n`!shop` - Shop dekhne ke liye\n`!gangwar` - Gangwar khelne ke liye"
    },
    "mod": {
        "title": "🛡️ Moderation",
        "desc": "Server ko saaf rakhne wali cmd!",
        "cmds": "`/ban @user` - Kisi ko server se ban karne ke liye\n`/timeout @user 10m` - Kisi ko timeout karne ke liye\n`/close` - Ticket band karne ke liye"
    },
    "owner": {
        "title": "👑 Server Owner Only",
        "desc": "Sirf Owner ki baat manne wali cmd!",
        "cmds": "`!boss` - Delhi territory wapas lene ke liye"
    }
}

class HelpSelect(dc.ui.Select):
    def __init__(self):
        options = [
            dc.SelectOption(label="Discord Setup", value="setup", emoji="⚙️", description="Ticketsetup wali cmd"),
            dc.SelectOption(label="Coin System", value="coins", emoji="💰", description="Balance, Daily, Work wali cmd"),
            dc.SelectOption(label="Fun / Games", value="games", emoji="🎲", description="Coinflip, Dice, Shop wali cmd"),
            dc.SelectOption(label="Moderation", value="mod", emoji="🛡️", description="Ban, Timeout, Close wali cmd"),
            dc.SelectOption(label="Server Owner", value="owner", emoji="👑", description="Sirf Owner wali cmd"),
        ]
        super().__init__(placeholder="👇 Category Select Karo...", options=options, custom_id="help_select")
    async def callback(self, interaction):
        data = HELP_DATA[self.values[0]]
        em = dc.Embed(title=data["title"], description=data["desc"], color=dc.Color.gold())
        em.add_field(name="📜 Commands", value=data["cmds"], inline=False)
        await interaction.response.edit_message(embed=em, view=self.view)

class HelpView(dc.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(HelpSelect())

@bot.command(name="help")
async def help_cmd(ctx):
    em = dc.Embed(title="📋 GANGSTER BOT - HELP MENU", description="Neeche se Category select karo! 👇", color=dc.Color.blue())
    em.add_field(name="1️⃣ Discord Setup", value="/ticketsetup - Ticket System setup", inline=False)
    em.add_field(name="2️⃣ Coin System", value="Balance, Daily, Work, Crime...", inline=False)
    em.add_field(name="3️⃣ Fun / Games", value="Coinflip, Dice, Shop, Gangwar...", inline=False)
    em.add_field(name="4️⃣ Moderation", value="Ban, Timeout, Close...", inline=False)
    em.add_field(name="5️⃣ Server Owner", value="!boss - Sirf Owner ke liye", inline=False)
    await ctx.send(embed=em, view=HelpView())
# ===== REAL MOD COMMANDS =====
@bot.tree.command(name="ban", description="Kisi ko server se ban karne ke liye")
@app_commands.describe(user="Kisko ban karna hai?", reason="Kyu ban kar rahe ho?")
@app_commands.checks.has_permissions(ban_members=True)
async def ban_cmd(interaction: dc.Interaction, user: dc.Member, reason: str = "No reason"):
    await user.ban(reason=reason)
    await interaction.response.send_message(f"🔨 {user.mention} ko ban kar diya! Reason: {reason}")

@bot.tree.command(name="timeout", description="Kisi ko timeout karne ke liye")
@app_commands.describe(user="Kisko timeout karna hai?", time="Kitne minute ke liye? Ex: 10")
@app_commands.checks.has_permissions(moderate_members=True)
async def timeout_cmd(interaction: dc.Interaction, user: dc.Member, time: int = 10):
    await user.timeout(dt.timedelta(minutes=time))
    await interaction.response.send_message(f"⏰ {user.mention} ko {time} minute ke liye timeout kar diya!")

@bot.tree.command(name="close", description="Ticket band karne ke liye")
async def close_cmd(interaction: dc.Interaction):
    await interaction.response.send_message("🔒 Ticket band ho raha hai...")
    await asyncio.sleep(2)
    await interaction.channel.delete()
@bot.event
async def on_ready():
    print(f'Bot {bot.user} is Online!')
    bot.add_view(HelpView())
    bot.add_view(TicketButtons())
    bot.add_view(TicketOpenView())
    bot.add_view(AttendanceView())
    if not midnight_panel.is_running():
        midnight_panel.start()
    if not quest_loop.is_running():
        quest_loop.start()       
    await bot.change_presence(activity=dc.Game(name="!helpme | Gangster Life"))
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} commands")
    except Exception as e:
        print(e)    
import random
import asyncio

quest_col = db['quest_config']
active_quests = set()

QUEST_WORDS = ["apple", "banana", "mango", "tiger", "lion", "elephant", "monkey",
    "school", "teacher", "friend", "family", "computer", "mobile", "cricket",
    "football", "music", "dance", "happy", "water", "fire", "earth", "planet",
    "rocket", "diamond", "golden", "silver", "dragon", "wizard", "castle",
    "jungle", "river", "mountain", "ocean", "island", "village", "market",
    "garden", "flower", "butterfly", "rainbow", "thunder", "winter", "summer",
    "morning", "evening", "holiday", "birthday", "chocolate", "pizza", "burger",
    "minecraft", "creeper", "zombie", "skeleton", "enchant", "nether"]

def make_question():
    qtype = random.choice(["maths", "maths", "emoji", "emoji", "scramble", "series"])

    if qtype == "maths":
        op = random.choice(["+", "-", "x", "div"])
        if op == "+":
            a, b = random.randint(15, 99), random.randint(15, 99)
            return "Maths", f"{a} + {b} = ?", [str(a + b)]
        if op == "-":
            a, b = random.randint(30, 150), random.randint(10, 29)
            return "Maths", f"{a} - {b} = ?", [str(a - b)]
        if op == "x":
            a, b = random.randint(3, 15), random.randint(3, 12)
            return "Maths", f"{a} x {b} = ?", [str(a * b)]
        b = random.randint(3, 12)
        ans = random.randint(3, 15)
        return "Maths", f"{b * ans} ÷ {b} = ?", [str(ans)]

    if qtype == "emoji":
        e1, e2 = random.sample(["🍎", "🍌", "🐶", "🐱", "⭐", "🌙", "🚗", "🚲", "🍕", "🍔", "🎈", "🍇"], 2)
        a, b = random.randint(2, 12), random.randint(2, 12)
        return "Emoji Equation", f"{e1} + {e1} = {a * 2}\n{e1} + {e2} = {a + b}\n{e2} = ?", [str(b)]

    if qtype == "scramble":
        word = random.choice(QUEST_WORDS)
        letters = list(word)
        while True:
            random.shuffle(letters)
            scrambled = "".join(letters)
            if scrambled != word:
                break
                return "Scramble", f"Unscramble the word: **{scrambled.upper()}**", [word]

    start = random.randint(2, 20)
    step = random.randint(2, 9)
    seq = [start + step * i for i in range(4)]
    return "Number Series", f"What comes next?\n{seq[0]}, {seq[1]}, {seq[2]}, {seq[3]}, ?", [str(seq[3] + step)]

def normalize_answer(text):
    return "".join(ch for ch in text.lower().strip() if ch.isalnum() or ch == " ").strip()

    async def run_quest(channel):
        if channel.id in active_quests:
            return
        active_quests.add(channel.id)
        try:
            rarity = random.choices(
                ["Common", "Rare", "Epic"], weights=[70, 25, 5]
            )[0]
            reward = {"Common": 50, "Rare": 150, "Epic": 500}[rarity]
            qtype, question, answers = make_question()

            icons = {"Common": "📦", "Rare": "💎", "Epic": "👑"}
            titles = {"Maths": "🧮 Maths", "Emoji Equation": "🍃 Emoji Equation",
                      "Scramble": "🔤 Scramble", "Number Series": "🔢 Number Series"}

            embed = dc.Embed(
                title=titles.get(qtype, qtype),
                description=f"First correct answer wins!\n\n**{question}**",
                color={"Common": 0x95A5A6, "Rare": 0x3498DB, "Epic": 0xF1C40F}[rarity]
            )
            embed.set_author(name="💰 Kaun Banega Crorepati 💰", icon_url=bot.user.display_avatar.url)
            embed.add_field(name="🎲 Rarity", value=f"{icons[rarity]} {rarity}", inline=True)
            embed.add_field(name="🏆 Reward", value=f"💰 {reward}", inline=True)
            embed.add_field(name="⏳ Time", value="60 sec", inline=True)
            embed.set_footer(text="GANGSTER Chat Quest")
            msg = await channel.send(embed=embed)

            def check(m):
                return (m.channel.id == channel.id and not m.author.bot
                        and m.content.strip().lower() in answers)

            try:
                winner_msg = await bot.wait_for("message", check=check, timeout=60)
            except asyncio.TimeoutError:
                embed.set_footer(text=f"Expired • The correct answer was: {answers[0]}")
                await msg.edit(embed=embed)
                return

            u = await asyncio.to_thread(get_user, winner_msg.author.id)
            u['coins'] = u.get('coins', 0) + reward
            save_user(u)

            embed.set_footer(text=f"Won by {winner_msg.author.display_name} • +{reward} G Coins")
            await msg.edit(embed=embed)
            await channel.send(f"👑 **{winner_msg.author.mention} looted the crate!**\n💰 +**{reward} G Coins** added to your balance. Be faster next time 😎")
        finally:
            active_quests.discard(channel.id)
import builtins
builtins.run_quest = run_quest
@bot.command()
@commands.has_permissions(administrator=True)
async def setquestchannel(ctx):
    quest_col.update_one(
        {"_id": str(ctx.guild.id)},
        {"$set": {"channel_id": ctx.channel.id}},
        upsert=True
    )
    await ctx.send(f"✅ Chat Quest will now appear in {ctx.channel.mention}. The first quest can drop anytime in the next 30-90 minutes.")

@bot.command()
@commands.has_permissions(administrator=True)
async def questnow(ctx):
    await run_quest(ctx.channel)

@tasks.loop(seconds=1)
async def quest_loop():
    await asyncio.sleep(random.randint(1800, 5400))
    for cfg in quest_col.find():
        channel = bot.get_channel(cfg.get("channel_id"))
        if channel:
            asyncio.create_task(run_quest(channel))
# ============ ECONOMY SYSTEM ============
@bot.command()
async def ping(ctx):
    await ctx.send("Pong! Bot zinda hai")

@bot.command()
async def balance(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    rank = u.get("rank", u.get("role", "Chotu"))
    color = 0x95a5a6
    if rank == "Gangster":
        color = 0x3498db
    elif rank == "Don":
        color = 0xe74c3c
    elif rank == "Mafia King":
        color = 0xf1c40f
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
    await ensure_gangster(ctx.guild)
    u = await asyncio.to_thread(get_user, ctx.author.id)
    now = time.time()
    if now - u.get('last_daily', 0) > 86400:
        u['daily_streak'] = 0
    u['daily_streak'] = u.get('daily_streak', 0) + 1
    streak = u['daily_streak']
    reward = 500 + (streak - 1) * 50

    gangster_doc = gangster_col.find_one()
    is_gangster = gangster_doc and gangster_doc.get('user_id') == str(ctx.author.id)

    # Tax handling
    if gangster_doc and not is_gangster:
        if u['coins'] >= 2000:
            u['coins'] -= 2000
            gangster_col.update_one({}, {"$inc": {"tax_collected": 2000}})
        else:
            save_user(u)
            await ctx.send(f"{ctx.author.mention} Paas 2000 coins nahi hai, tax maaf. Daily reward bhi nahi milta.")
            return

    u['coins'] += reward
    u['weekly_earnings'] = u.get('weekly_earnings', 0) + reward
    u['last_daily'] = now
    msg = f"Day {streak} Streak! Aaj {reward} coins mile, Kal {reward + 50} milenge"

    if streak % 7 == 0:
        u['coins'] += 5000
        u['weekly_earnings'] += 5000
        msg += f"\n🎉 7 Din Ka King Bonus! +5000 coins"
        role_name = "7 Din Ka King"
        role = dc.utils.get(ctx.guild.roles, name=role_name)
        if not role:
            role = await ctx.guild.create_role(name=role_name, colour=dc.Color.gold())
        await ctx.author.add_roles(role)
        top_user = users_col.find_one(sort=[("coins", -1)])
        if top_user and top_user["_id"] == str(ctx.author.id):
            u['coins'] += 10000
            u['weekly_earnings'] += 10000
            wk_role_name = "Weekly King"
            wk_role = dc.utils.get(ctx.guild.roles, name=wk_role_name)
            if not wk_role:
                wk_role = await ctx.guild.create_role(name=wk_role_name, colour=dc.Color.purple())
            await ctx.author.add_roles(wk_role)
            if u.get('business', 'None') == "None":
                u['business'] = "Chai Dukaan"
                msg += "\n🏪 Free Business (Chai Dukaan) mil gaya!"
            msg += "\n👑 Weekly King Reward! +10000 coins"
    save_user(u)
    await ctx.send(f"{ctx.author.mention} {msg}")

@bot.command()
@commands.cooldown(1, 1200, commands.BucketType.user)
async def work(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    earn = random.randint(100, 400)
    u['coins'] += earn
    u['weekly_earnings'] = u.get('weekly_earnings', 0) + earn
    save_user(u)
    await ctx.send(f"{ctx.author.mention} Kaam karke {earn} coins kamaye!")

@bot.command()
async def crime(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    if u['jail'] == 1:
        await ctx.send("Tu abhi Jail me hai! Pehle !lawyer likh")
        return
    if random.randint(1, 100) <= 40:
        fine = random.randint(200, 500)
        u['coins'] = max(0, u['coins'] - fine)
        u['jail'] = 1
        save_user(u)
        await ctx.send(f"Police ne pakad liya {ctx.author.mention}! Fine: -{fine} coins | Jail ho gayi!")
    else:
        earn = random.randint(500, 1500)
        u['coins'] += earn
        u['weekly_earnings'] = u.get('weekly_earnings', 0) + earn
        save_user(u)
        await ctx.send(f"Bank loot liya {ctx.author.mention}! +{earn} coins")

@bot.command()
async def lawyer(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    if u['jail'] == 0:
        await ctx.send("Tu jail me hai hi nahi!")
        return
    if u['coins'] < 500:
        await ctx.send("Lawyer ke liye 500 coins chahiye!")
        return
    u['coins'] -= 500
    u['jail'] = 0
    save_user(u)
    await ctx.send(f"Lawyer ne {ctx.author.mention} ko jail se bahar nikal diya! -500 coins")

@bot.command()
async def give(ctx, member: dc.Member = None, amount: int = 0):
    if member is None:
        await ctx.send("Kisko dega? Aise likh: `!give @Banda 500`")
        return
    if member.id == ctx.author.id:
        await ctx.send("Khud ko hi dega kya? 😂")
        return
    if amount <= 0:
        await ctx.send("Amount 0 se zyada hona chahiye!")
        return
    me = get_user(ctx.author.id)
    target = get_user(member.id)
    if me['coins'] < amount:
        await ctx.send(f"Tere paas itne nahi hai! Tere paas {me['coins']} hai")
        return
    me['coins'] -= amount
    target['coins'] += amount
    save_user(me)
    save_user(target)
    await ctx.send(f"{ctx.author.mention} ne {member.mention} ko {amount} coins diye! 💸")

@bot.command()
async def shop(ctx):
    embed = dc.Embed(title="🛒 GANGSTER SHOP", description="Apna paisa sahi jagah lagao, Chotu se Don bano! 💪", color=0xf1c40f)
    embed.add_field(name="🏆 ROLES", value="**Chotu** - 500\n`!buy chotu`\n**Don** - 5000\n`!buy don`\n**Mafia King** - 20000\n`!buy mafia`", inline=False)
    embed.add_field(name="🔫 WEAPONS", value="**Pistol** - 3000\n`!buy pistol`\n**AK-47** - 10000\n`!buy ak47`", inline=False)
    embed.add_field(name="🏪 BUSINESS", value="**Chai Dukaan** - 5000\n`!buy chai`\n**Car Showroom** - 20000\n`!buy car`", inline=False)
    embed.add_field(name="📍 TERRITORY", value="**Delhi** - 500000\n`!buy delhi`\n**Mathura** - 10000\n`!buy mathura`", inline=False)
    embed.set_footer(text="Gangster Bot | Paise bachao, Empire banao 👑")
    await ctx.send(embed=embed)

@bot.command()
async def buy(ctx, item=None):
    u = get_user(ctx.author.id)
    prices = {
        "chotu": (500, "role", "Chotu Gangster"),
        "don": (5000, "role", "Don"),
        "mafia": (20000, "role", "Mafia King"),
        "pistol": (3000, "weapon", "Pistol"),
        "ak47": (10000, "weapon", "AK-47"),
        "chai": (5000, "business", "Chai Dukaan"),
        "car": (20000, "business", "Car Showroom"),
        "delhi": (500000, "territory", "Delhi"),
        "mathura": (10000, "territory", "Mathura")
    }
    if item not in prices:
        await ctx.send("!shop dekh ke !buy chotu / don / pistol / chai / delhi likh")
        return
    price, typ, name = prices[item]
    if u['coins'] < price:
        await ctx.send(f"Paisa kam hai! Chahiye {price}, tere paas {u['coins']} hai")
        return
    u['coins'] -= price
    u[typ] = name
    if typ == "role":
        u["rank"] = name
    save_user(u)
    await ctx.send(f"{ctx.author.mention} ne khareed liya {name}!")

@bot.command()
async def collect(ctx):
    u = get_user(ctx.author.id)
    now = time.time()
    income = 0

    if u['business'] == "Chai Dukaan":
        last = u.get('last_collect', 0)
        if now - last < 1200:
            left = int((1200 - (now - last)) // 60)
            await ctx.send(f"Abhi dukan me paisa nahi aaya! {left} minute baad aana")
            return
        u['last_collect'] = now
        income = 1000
    elif u['business'] == "Car Showroom":
        last = u.get('last_car', 0)
        if now - last < 86400:
            left = int((86400 - (now - last)) // 3600)
            await ctx.send(f"Car Showroom ka paisa 24 ghante baad milega! Abhi {left} ghante bache hain.")
            return
        u['last_car'] = now
        income = 10000
    else:
        await ctx.send("Pehle '!shop' se koi Business khareed!")
        return

    if u['territory'] == "Delhi":
        last_terr = u.get('last_territory', 0)
        if now - last_terr < 86400:
            left = int((86400 - (now - last_terr)) // 3600)
            await ctx.send(f"Delhi territory ka paisa 24 ghante baad milega! Abhi {left} ghante bache hain.")
            return
        u['last_territory'] = now
        income += 70000
    elif u['territory'] == "Mathura":
        income += 1000

    u['coins'] += income
    u['weekly_earnings'] = u.get('weekly_earnings', 0) + income
    save_user(u)
    await ctx.send(f"💰 Dukan se {income} G-Coins collect kar liye!")

@bot.command()
async def dice(ctx, amount: int = None):
    if amount is None or amount <= 0:
        await ctx.send("Aise likh: !dice 500")
        return
    u = get_user(ctx.author.id)
    if u['coins'] < amount:
        await ctx.send(f"Tere paas {u['coins']} hai")
        return
    roll = random.randint(1, 6)
    if roll >= 4:
        u['coins'] += amount
        u['weekly_earnings'] = u.get('weekly_earnings', 0) + amount
        save_user(u)
        await ctx.send(f"🎲 Dice me **{roll}** aaya! Tu JEET gaya! +{amount} coins!")
    else:
        u['coins'] -= amount
        save_user(u)
        await ctx.send(f"🎲 Dice me **{roll}** aaya! Tu HAAR gaya! -{amount} coins!")

@bot.command(aliases=["cf"])
async def coinflip(ctx, choice: str = None, amount: int = None):
    if choice is None or amount is None or amount <= 0:
        await ctx.send("Aise likh: !coinflip head 500")
        return
    choice = choice.lower().replace("heads", "head").replace("tails", "tail")
    if choice not in ["head", "tail"]:
        await ctx.send("Sirf head ya tail!")
        return
    u = get_user(ctx.author.id)
    if u['coins'] < amount:
        await ctx.send(f"Tere paas {u['coins']} hai")
        return
    result = random.choice(["head", "tail"])
    if result == choice:
        u['coins'] += amount
        u['weekly_earnings'] = u.get('weekly_earnings', 0) + amount
        save_user(u)
        await ctx.send(f"🪙 **{result}** aaya! JEET gaya! +{amount}")
    else:
        u['coins'] -= amount
        save_user(u)
        await ctx.send(f"🪙 **{result}** aaya! HAAR gaya! -{amount}")

@bot.command()
async def gangwar(ctx):
    gangs = ["Red Gang", "Black Mafia", "Desi Gangsters", "Don Squad"]
    winner = random.choice(gangs)
    await ctx.send(f"GANG WAR START! {winner} jeet gayi! Pure server ka tax unko mila!")

@bot.command()
async def leaderboard(ctx):
    top = list(users_col.find().sort("coins", -1).limit(10))
    msg = "TOP GANGSTER\n"
    for i, d in enumerate(top, 1):
        crown = "👑 " if i == 1 else ""
        msg += f"{crown}{i}. <@{d['_id']}> - {d.get('coins',0)} coins - {d.get('role','Chotu')}\n"
    await ctx.send(msg)

@bot.command()
async def streak(ctx):
    u = get_user(ctx.author.id)
    streak = u.get('daily_streak', 0)
    next_reward = 500 + (streak) * 50
    await ctx.send(f"{ctx.author.mention} Tumhara current streak: **{streak}** days. Agla din ka reward: **{next_reward}** coins.")

@bot.command()
async def gangster(ctx):
    doc = gangster_col.find_one()
    if not doc:
        await ctx.send("Koi gangster nahi hai abhi.")
        return
    user = await bot.fetch_user(doc['user_id'])
    tax = doc.get('tax_collected', 0)
    await ctx.send(f"👑 Current GANGSTER: {user.mention}\nTotal Tax Collected: {tax} coins")

# ============ NAYA - TICKET + MODERATION ============
@bot.command()
async def panel(ctx):
    if not is_owner(ctx):
        await ctx.send("Ye sirf Boss kar sakta hai! 😎")
        return
    embed = dc.Embed(title="🎫 GANGSTER SUPPORT", description="**Help Chahiye Ya Reward Claim Kar", color=dc.Color.blue())
    await ctx.send(embed=embed, view=PanelView())

# ============ BOSS COMMAND ============
@bot.command()
async def boss(ctx, member: dc.Member = None):
    """Owner only: Take back Delhi territory from a member."""
    if not is_owner(ctx):
        await ctx.send("Sirf Boss hi kar sakta hai!")
        return
    if member is None:
        await ctx.send("Kis se Delhi territory wapas le? Mention karo.")
        return
    user_data = get_user(member.id)
    if user_data.get('territory') != "Delhi":
        await ctx.send(f"{member.display_name} ke paas Delhi Territory nahi hai.")
        return
    user_data['territory'] = "None"
    # Optional: remove any tax-related flags (none exist currently)
    save_user(user_data)
    await ctx.send("Ho gaya Boss, Delhi wapas le li")

def gangster_ai_reply(user_text, is_boss=False):
    
    try:
        key = os.getenv('GEMINI_API_KEY')
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent?key={key}"
        if is_boss:
            style = "User tera dost hai, normal friendly tarike se baat kar."
        else:
            style = "Tu ek friendly dost hai. Normal, simple aur friendly tarike se baat kar. Attitude ya gangster style bilkul mat dikha."
        data = {"contents": [{"parts": [{"text": style + " User: " + user_text}]}]}
        r = requests.post(url, json=data, timeout=10)
        print(f"GEMINI RAW: {r.text[:500]}", flush=True)        
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    
    except Exception as e:
        print(f"GEMINI ERROR: {e}", flush=True)
        return "Bhai, thoda network slow hai, fir se bol na 🙏"
@bot.event
async def on_message(message):
    if message.author.bot:
        return
    text = message.content.lower()
    if "gangster" in text or bot.user in message.mentions:
        is_boss = False
        if message.guild:
            is_boss = (message.author.id == message.guild.owner_id)
        reply = gangster_ai_reply(message.content, is_boss=is_boss)
        await message.channel.send(reply)
    await bot.process_commands(message)
  # --- TICKET SETUP SYSTEM - NEW (Purane code ko mat chhedna) ---
import json, os, discord
from discord.ext import commands
from discord import app_commands

TICKET_CONFIG_FILE = "ticket_config.json"

def load_ticket_config():
    if os.path.exists(TICKET_CONFIG_FILE):
        with open(TICKET_CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}

def save_ticket_config(data):
    with open(TICKET_CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ---- PANEL WALA BUTTON (Yehi purana wala panel hai) ----
class TicketOpenView(dc.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def make_ticket(self, interaction, ticket_type):
        guild = interaction.guild
        user = interaction.user
        category = dc.utils.get(guild.categories, name="TICKETS")
        if not category:
            category = await guild.create_category("TICKETS")
        overwrites = {
            guild.default_role: dc.PermissionOverwrite(read_messages=False),
            user: dc.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: dc.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        t_config = load_ticket_config()
        staff_ids = t_config.get(str(guild.id), {}).get("staff_roles", [])
        ping_text = ""
        for rid in staff_ids:
            r = guild.get_role(int(rid))
            if r:
                overwrites[r] = dc.PermissionOverwrite(read_messages=True, send_messages=True)
                ping_text += f"{r.mention} "
        channel = await guild.create_text_channel(f"{ticket_type}-{user.name}", category=category, overwrites=overwrites)
        if ticket_type == "help":
            title = "🆘 GENERAL HELP"
            desc = f"{user.mention} Apni problem batao, Staff aata hi hoga."
        else:
            title = "🎁 CLAIM REWARD"
            desc = f"{user.mention} Apna IGN aur kis cheez ka reward hai wo batao."
        setup_embed2 = dc.Embed(title=title, description=desc, color=dc.Color.green())
        await channel.send(content=f"{ping_text}\n🎫 **Naya Ticket Aaya Hai!** {user.mention} ne ticket banaya hai, jaldi check karo! 👈", embed=setup_embed2, view=TicketButtons())
        await interaction.response.send_message(f"Tera ticket ban gaya {channel.mention} ✅", ephemeral=True)

    @dc.ui.button(label="General Help", style=dc.ButtonStyle.primary, emoji="🆘", custom_id="ticket_help_new")
    async def help_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await self.make_ticket(interaction, "help")

    @dc.ui.button(label="Claim Reward", style=dc.ButtonStyle.success, emoji="🎁", custom_id="ticket_reward_new")
    async def reward_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await self.make_ticket(interaction, "reward")

# ---- SETUP KE BUTTONS ----
class SetupView(discord.ui.View):
    def __init__(self, author_id):
        super().__init__(timeout=300)
        self.author_id = author_id

    async def check_admin(self, interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Ye setup sirf Admin kar sakta hai!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="1. Staff Role Chuno", style=discord.ButtonStyle.primary)
    async def step1(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.check_admin(interaction): return
        await interaction.response.send_message("Staff Role select karo:", view=RoleSelectView(self.author_id), ephemeral=True)

    @discord.ui.button(label="2. Log Channel Chuno", style=discord.ButtonStyle.primary)
    async def step2(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.check_admin(interaction): return
        await interaction.response.send_message("Log Channel select karo:", view=LogChannelView(self.author_id), ephemeral=True)

    @discord.ui.button(label="3. Panel Bhejo", style=discord.ButtonStyle.success)
    async def step3(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.check_admin(interaction): return
        await interaction.response.send_message("Panel kis channel me bhejna hai? Select karo:", view=PanelChannelView(self.author_id), ephemeral=True)

class RoleSelectView(discord.ui.View):
    def __init__(self, author_id):
        super().__init__(timeout=300)
        self.author_id = author_id
    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="Staff Role chuno (Staff, Mod...)", min_values=1, max_values=3)
    async def select_role(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        config = load_ticket_config()
        gid = str(interaction.guild.id)
        if gid not in config: config[gid] = {}
        config[gid]["staff_roles"] = [str(r.id) for r in select.values]
        save_ticket_config(config)
        await interaction.response.send_message(f"✅ Staff Role save ho gaya: {', '.join([r.mention for r in select.values])}\nAb Step 2 karo.", ephemeral=True)

class LogChannelView(discord.ui.View):
    def __init__(self, author_id):
        super().__init__(timeout=300)
        self.author_id = author_id
    @discord.ui.select(cls=discord.ui.ChannelSelect, placeholder="Log Channel chuno", channel_types=[discord.ChannelType.text])
    async def select_ch(self, interaction: discord.Interaction, select: discord.ui.ChannelSelect):
        config = load_ticket_config()
        gid = str(interaction.guild.id)
        if gid not in config: config[gid] = {}
        config[gid]["log_channel"] = str(select.values[0].id)
        save_ticket_config(config)
        await interaction.response.send_message(f"✅ Log Channel save ho gaya: {select.values[0].mention}\nAb Step 3 karo.", ephemeral=True)

class PanelChannelView(discord.ui.View):
    def __init__(self, author_id):
        super().__init__(timeout=300)
        self.author_id = author_id
    @discord.ui.select(cls=discord.ui.ChannelSelect, placeholder="Panel wala Channel chuno", channel_types=[discord.ChannelType.text])
    async def select_panel(self, interaction: discord.Interaction, select: discord.ui.ChannelSelect):
        selected = select.values[0]
        ch = interaction.guild.get_channel(selected.id)
        # --- YAHAN TERA PURANA PANEL KA LOOK HAI, ISKO SAME RAKHA HAI ---
        embed = discord.Embed(title="🎫 SUPPORT TICKET", description="Help chahiye? Niche wale button ko dabake Ticket kholo!\n\nStaff jald hi aayega.", color=discord.Color.blue())
        embed.set_footer(text="Gangster Bot • Ticket System")
        await ch.send(embed=embed, view=TicketOpenView())
        await interaction.response.send_message(f"✅ Setup Complete! Panel {ch.mention} me bhej diya gaya hai.", ephemeral=True)

# ---- /ticketsetup COMMAND ----

@bot.tree.command(name="ticketsetup", description="Ticket system ka full setup karo")
async def ticketsetup(interaction: discord.Interaction):
    if not interaction.permissions.administrator: await interaction.response.send_message("❌ Sirf Admin kar sakta hai!", ephemeral=True); return
    setup_embed = discord.Embed(title="TICKET SETUP", description="Step 1: Staff Role Chuno\nStep 2: Log Channel Chuno\nStep 3: Panel Bhejo", color=discord.Color.gold())
    await interaction.response.send_message(embed=setup_embed, view=SetupView(interaction.user.id), ephemeral=True)
# ---- !close COMMAND ----
@bot.command(name="close")
async def close_ticket(ctx):
    if not ctx.channel.name.startswith("ticket-"):
        return
    config = load_ticket_config()
    gid = str(ctx.guild.id)
    log_id = config.get(gid, {}).get("log_channel")
    if log_id:
        log_ch = ctx.guild.get_channel(int(log_id))
        if log_ch:
            messages = []
            async for m in ctx.channel.history(limit=100):
                messages.append(f"{m.author.name}: {m.content}")
            messages.reverse()
            log_text = "\n".join(messages)[:1900] if messages else "Koi chat nahi hui"
            await log_ch.send(f"📁 **Ticket Log - {ctx.channel.name}**\nKhola: {ctx.channel.name}\nBand kiya: {ctx.author.mention}\n\n```{log_text}```")
    await ctx.send("🔒 Ticket 5 sec me band ho raha hai...")
    await discord.utils.sleep(5)
    await ctx.channel.delete()
# ============ STAFF SYSTEM (HAR SERVER ALAG) ============
from PIL import Image, ImageDraw, ImageFont
import io
import requests as http_req

staff_col = db["staff"]
attendance_col = db["attendance"]
settings_col = db["settings"]
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

RANKS = ["Trial Staff", "Staff", "Senior Staff", "Mod", "Admin", "Manager", "Owner"]

def today_ist():
    return dt.datetime.now(IST).date()

def get_staff(guild_id, user_id):
    return staff_col.find_one({"_id": f"{guild_id}_{user_id}"})

def is_boss(interaction):
    return interaction.user.id == interaction.guild.owner_id or interaction.user.guild_permissions.administrator

@bot.tree.command(name="addstaff", description="Staff jodna (sirf Owner/Admin)")
@app_commands.describe(member="Kise staff banana hai", rank="Uska rank")
@app_commands.choices(rank=[app_commands.Choice(name=r, value=r) for r in RANKS])
async def addstaff_cmd(interaction: dc.Interaction, member: dc.Member, rank: app_commands.Choice[str]):
    if not is_boss(interaction):
        return await interaction.response.send_message("❌ Ye sirf Owner/Admin kar sakta hai.", ephemeral=True)
    if member.bot:
        return await interaction.response.send_message("❌ Bot ko staff nahi bana sakte.", ephemeral=True)
    if get_staff(interaction.guild.id, member.id):
        return await interaction.response.send_message(f"⚠️ {member.mention} pehle se staff hai.", ephemeral=True)
    staff_col.insert_one({
        "_id": f"{interaction.guild.id}_{member.id}",
        "guild_id": str(interaction.guild.id),
        "user_id": str(member.id),
        "name": member.display_name,
        "rank": rank.value,
        "points": 0,
        "streak": 0,
        "last_present": "",
        "joined": str(today_ist()),
    })
    await interaction.response.send_message(f"✅ {member.mention} ab **{rank.value}** hai. Welcome to the team! 🎉")
    await update_panel(interaction.guild)

@bot.tree.command(name="removestaff", description="Staff hatana (sirf Owner/Admin)")
async def removestaff_cmd(interaction: dc.Interaction, member: dc.Member):
    if not is_boss(interaction):
        return await interaction.response.send_message("❌ Ye sirf Owner/Admin kar sakta hai.", ephemeral=True)
    res = staff_col.delete_one({"_id": f"{interaction.guild.id}_{member.id}"})
    if res.deleted_count == 0:
        return await interaction.response.send_message(f"⚠️ {member.mention} staff hai hi nahi.", ephemeral=True)
    await interaction.response.send_message(f"🗑️ {member.mention} ko staff se hata diya.")
    await update_panel(interaction.guild)

@bot.tree.command(name="setrank", description="Staff ka rank badalna (sirf Owner/Admin)")
@app_commands.choices(rank=[app_commands.Choice(name=r, value=r) for r in RANKS])
async def setrank_cmd(interaction: dc.Interaction, member: dc.Member, rank: app_commands.Choice[str]):
    if not is_boss(interaction):
        return await interaction.response.send_message("❌ Ye sirf Owner/Admin kar sakta hai.", ephemeral=True)
    if not get_staff(interaction.guild.id, member.id):
        return await interaction.response.send_message(f"⚠️ {member.mention} staff nahi hai, pehle /addstaff karo.", ephemeral=True)
    staff_col.update_one({"_id": f"{interaction.guild.id}_{member.id}"}, {"$set": {"rank": rank.value}})
    await interaction.response.send_message(f"⬆️ {member.mention} ka rank ab **{rank.value}** hai.")
    await update_panel(interaction.guild)

@bot.tree.command(name="stafflist", description="Is server ke saare staff")
async def stafflist_cmd(interaction: dc.Interaction):
    rows = list(staff_col.find({"guild_id": str(interaction.guild.id)}).sort("points", -1))
    if not rows:
        return await interaction.response.send_message("Abhi koi staff nahi hai. `/addstaff` se jodo.")
    lines = []
    for i, s in enumerate(rows, 1):
        lines.append(f"**{i}.** <@{s['user_id']}> — {s['rank']} | ⭐ {s['points']} points | 🔥 {s.get('streak', 0)} din")
    embed = dc.Embed(title="👥 Staff List", description="\n".join(lines), color=0xD4AF37)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="mypoints", description="Apne points aur streak dekho")
async def mypoints_cmd(interaction: dc.Interaction):
    s = get_staff(interaction.guild.id, interaction.user.id)
    if not s:
        return await interaction.response.send_message("❌ Tum is server me staff nahi ho.", ephemeral=True)
    embed = dc.Embed(title=f"⭐ {interaction.user.display_name}", color=0xD4AF37)
    embed.add_field(name="Rank", value=s["rank"])
    embed.add_field(name="Points", value=str(s["points"]))
    embed.add_field(name="Streak", value=f"🔥 {s.get('streak', 0)} din")
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    await interaction.response.send_message(embed=embed, ephemeral=True)

def make_topstaff_image(rows, server_name):
    from PIL import ImageFilter
    W = 1000
    H = 190 + max(len(rows), 1) * 124 + 30
    img = Image.new("RGB", (W, H), (10, 8, 20))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-200, -250, 500, 250], fill=(60, 30, 110))
    gd.ellipse([600, H-350, W+200, H+100], fill=(90, 60, 10))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(90)), 0.85)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W-1, H-1], outline=(255, 215, 0), width=4)
    d.text((45, 34), "TOP STAFF", font=panel_font2(46, True), fill=(255, 215, 0))
    d.text((45, 98), f"{clean_text(server_name)[:28]}  |  {len(rows)} Staff  |  Leaderboard", font=panel_font2(24), fill=(200, 200, 220))
    d.line([(45, 150), (W-45, 150)], fill=(255, 215, 0), width=2)
    y = 172
    maxpts = max([r["points"] for r in rows], default=1) or 1
    medals = [(255, 215, 0), (220, 220, 230), (255, 150, 70)]
    if not rows:
        d.text((45, y + 20), "No staff added yet. Use /addstaff", font=panel_font2(28), fill=(255, 255, 255))
    for i, r in enumerate(rows):
        border = medals[i] if i < 3 else (80, 70, 110)
        if i == 0:
            for k in range(6, 0, -1):
                d.rounded_rectangle([35-k, y-k, W-35+k, y+108+k], radius=22, outline=(120, 90, 10), width=2)
        d.rounded_rectangle([35, y, W-35, y+108], radius=20, fill=(24, 20, 40), outline=border, width=3 if i < 3 else 2)
        try:
            data = http_req.get(r["avatar"], timeout=5).content
            av = Image.open(io.BytesIO(data)).convert("RGB").resize((72, 72))
        except:
            av = Image.new("RGB", (72, 72), (80, 80, 80))
        mask = Image.new("L", (72, 72), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 72, 72], fill=255)
        img.paste(av, (58, y + 18), mask)
        d.ellipse([58, y + 18, 130, y + 90], outline=border, width=4)
        if i < 3:
            d.ellipse([116, y + 68, 150, y + 102], fill=medals[i], outline=(15, 15, 25), width=3)
            tw = d.textlength(str(i+1), font=panel_font2(22, True))
            d.text((133 - tw/2, y + 73), str(i+1), font=panel_font2(22, True), fill=(15, 15, 25))
        d.text((152, y + 16), clean_text(r["name"])[:22], font=panel_font2(32, True), fill=(255, 255, 255))
        rank = r["rank"].upper()
        rw = d.textlength(rank, font=panel_font2(19, True)) + 28
        d.rounded_rectangle([152, y + 60, 152 + rw, y + 92], radius=16, fill=(58, 45, 10), outline=(255, 215, 0), width=2)
        d.text((166, y + 65), rank, font=panel_font2(19, True), fill=(255, 215, 0))
        txt = f"{r['points']} PTS"
        tw = d.textlength(txt, font=panel_font2(32, True))
        d.text((W - 50 - tw, y + 12), txt, font=panel_font2(32, True), fill=(255, 215, 0))
        bx1, bx2, by = W - 330, W - 50, y + 56
        d.rounded_rectangle([bx1, by, bx2, by + 14], radius=7, fill=(45, 42, 65))
        fillw = int((bx2 - bx1) * r["points"] / maxpts)
        if fillw > 14:
            d.rounded_rectangle([bx1, by, bx1 + fillw, by + 14], radius=7, fill=(255, 180, 0))
        txt2 = f"{r['streak']} DAY STREAK"
        tw = d.textlength(txt2, font=panel_font2(18, True))
        d.text((W - 50 - tw, y + 78), txt2, font=panel_font2(18, True), fill=(255, 140, 0))
        y += 124
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

@bot.tree.command(name="topstaff", description="Points me sabse aage wale staff")
async def topstaff_cmd(interaction: dc.Interaction):
    await interaction.response.defer()
    rows = []
    for s in staff_col.find({"guild_id": str(interaction.guild.id)}).sort("points", -1).limit(10):
        member = interaction.guild.get_member(int(s["user_id"]))
        rows.append({
            "name": member.display_name if member else s["name"],
            "rank": s["rank"],
            "points": s["points"],
            "streak": s.get("streak", 0),
            "avatar": str(member.display_avatar.url) if member else "",
        })
    buf = await asyncio.to_thread(make_topstaff_image, rows, interaction.guild.name)
    await interaction.followup.send(file=dc.File(buf, filename="topstaff.png"))

@bot.listen("on_message")
async def staff_message_points(message):
    if message.author.bot or not message.guild:
        return
    if get_staff(message.guild.id, message.author.id):
        staff_col.update_one({"_id": f"{message.guild.id}_{message.author.id}"}, {"$inc": {"points": 1}})

# ---------- Attendance Panel ----------
def panel_font(size):
    try:
        return ImageFont.load_default(size=size)
    except:
        return ImageFont.load_default()

def clean_text(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = "".join(c for c in t if c.isalnum() or c in " ._-")
    return t.strip() or "Staff"

def panel_font2(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except:
            pass
    return panel_font(size)

def make_panel_image(rows, date_text, server_name):
    W = 1000
    row_h = 106
    H = 175 + max(len(rows), 1) * row_h + 25
    img = Image.new("RGB", (W, H), (14, 14, 18))
    d = ImageDraw.Draw(img)
    for yy in range(H):
        shade = int(14 + (yy / H) * 16)
        d.line([(0, yy), (W, yy)], fill=(shade, shade, shade + 6))
    d.rectangle([0, 0, W-1, H-1], outline=(212, 175, 55), width=4)
    d.text((45, 32), "STAFF ATTENDANCE", font=panel_font2(42, True), fill=(255, 215, 0))
    d.text((45, 92), f"{clean_text(server_name)[:32]}  |  {date_text}", font=panel_font2(25), fill=(190, 190, 190))
    d.line([(45, 140), (W-45, 140)], fill=(212, 175, 55), width=2)
    y = 160
    if not rows:
        d.text((45, y + 20), "No staff added yet. Use /addstaff", font=panel_font2(28), fill=(255, 255, 255))
    for r in rows:
        d.rounded_rectangle([35, y, W-35, y+92], radius=18, fill=(30, 30, 38), outline=(70, 60, 30), width=2)
        try:
            data = http_req.get(r["avatar"], timeout=5).content
            av = Image.open(io.BytesIO(data)).convert("RGB").resize((68, 68))
        except:
            av = Image.new("RGB", (68, 68), (80, 80, 80))
        mask = Image.new("L", (68, 68), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 68, 68], fill=255)
        img.paste(av, (55, y + 12), mask)
        d.ellipse([53, y + 10, 125, y + 82], outline=(255, 215, 0), width=3)
        d.text((145, y + 12), clean_text(r["name"])[:24], font=panel_font2(30, True), fill=(255, 255, 255))
        rank = r["rank"].upper()
        rw = d.textlength(rank, font=panel_font2(19, True)) + 26
        d.rounded_rectangle([145, y + 52, 145 + rw, y + 82], radius=15, fill=(58, 45, 10), outline=(255, 215, 0), width=2)
        d.text((158, y + 56), rank, font=panel_font2(19, True), fill=(255, 215, 0))
        if r["status"] == "present":
            txt, col = f"PRESENT  {r['time']}", (46, 204, 113)
        elif r["status"] == "leave":
            txt, col = "ON LEAVE", (241, 196, 15)
        else:
            txt, col = "ABSENT", (231, 76, 60)
        tw = d.textlength(txt, font=panel_font2(27, True))
        d.ellipse([W - 75 - tw, y + 36, W - 55 - tw, y + 56], fill=col)
        d.text((W - 45 - tw, y + 30), txt, font=panel_font2(27, True), fill=col)
        y += row_h
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


async def update_panel(guild):
    cfg = settings_col.find_one({"_id": f"panel_{guild.id}"})
    if not cfg:
        return
    try:
        channel = guild.get_channel(cfg["channel_id"]) or await guild.fetch_channel(cfg["channel_id"])
        msg = await channel.fetch_message(cfg["message_id"])
    except:
        return
    today = str(today_ist())
    rows = []
    for s in staff_col.find({"guild_id": str(guild.id)}).sort("points", -1):
        member = guild.get_member(int(s["user_id"]))
        att = attendance_col.find_one({"_id": f"{guild.id}_{today}_{s['user_id']}"})
        rows.append({
            "name": member.display_name if member else s["name"],
            "rank": s["rank"],
            "avatar": str(member.display_avatar.url) if member else "",
            "status": att["status"] if att else "absent",
            "time": att.get("time", "") if att else "",
        })
    date_text = today_ist().strftime("%A, %d %B %Y")
    buf = await asyncio.to_thread(make_panel_image, rows, date_text, guild.name)
    await msg.edit(content=None, embed=None, attachments=[dc.File(buf, filename="attendance.png")], view=AttendanceView())
async def send_new_panel(guild):
    cfg = settings_col.find_one({"_id": f"panel_{guild.id}"})
    if not cfg:
        return
    try:
        channel = guild.get_channel(cfg["channel_id"]) or await guild.fetch_channel(cfg["channel_id"])
    except:
        return

    # purane panel ke button band, photo waisi hi rahegi
    try:
        old_msg = await channel.fetch_message(cfg["message_id"])
        await old_msg.edit(view=None)
    except:
        pass

    # naya panel
    msg = await channel.send("⏳ Loading attendance panel...", view=AttendanceView())
    settings_col.update_one(
        {"_id": f"panel_{guild.id}"},
        {"$set": {"channel_id": channel.id, "message_id": msg.id}},
        upsert=True
    )
    await update_panel(guild)

@tasks.loop(time=dt.time(hour=0, minute=0, tzinfo=IST))
async def midnight_panel():
    for cfg in settings_col.find({"_id": {"$regex": "^panel_"}}):
        guild_id = int(cfg["_id"].split("_")[1])
        guild = bot.get_guild(guild_id)
        if guild:
            await send_new_panel(guild)
    print("Naya panel aa gaya")

@midnight_panel.before_loop
async def before_midnight():
    await bot.wait_until_ready()
async def mark_attendance(interaction, status):
    s = get_staff(interaction.guild.id, interaction.user.id)
    if not s:
        return await interaction.response.send_message("❌ You are not staff in this server.", ephemeral=True)
    today = today_ist()
    key = f"{interaction.guild.id}_{today}_{interaction.user.id}"
    old = attendance_col.find_one({"_id": key})
    if old:
        return await interaction.response.send_message(f"⚠️ Your attendance is already marked today: **{old['status'].upper()}**", ephemeral=True)
    now_text = dt.datetime.now(IST).strftime("%I:%M %p")
    attendance_col.insert_one({"_id": key, "guild_id": str(interaction.guild.id), "date": str(today),
                               "user_id": str(interaction.user.id), "status": status, "time": now_text})
    if status == "present":
        yesterday = str(today - dt.timedelta(days=1))
        streak = s.get("streak", 0) + 1 if s.get("last_present") == yesterday else 1
        bonus = 100 if streak % 7 == 0 else 0
        staff_col.update_one({"_id": f"{interaction.guild.id}_{interaction.user.id}"},
                             {"$inc": {"points": 20 + bonus}, "$set": {"streak": streak, "last_present": str(today)}})
        msg = f"✅ Attendance marked! **+20 points** | Streak: **{streak} days** 🔥"
        if bonus:
            msg += f"\n🎁 7 day streak bonus: **+{bonus} points**"
    else:
        msg = "🟡 Leave applied for today. No points will be deducted."
    await interaction.response.send_message(msg, ephemeral=True)
    await update_panel(interaction.guild)

class AttendanceView(dc.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @dc.ui.button(label="Mark Attendance", emoji="🖐️", style=dc.ButtonStyle.green, custom_id="staff_present_btn")
    async def present_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await mark_attendance(interaction, "present")

    @dc.ui.button(label="Apply Leave", emoji="🟡", style=dc.ButtonStyle.grey, custom_id="staff_leave_btn")
    async def leave_btn(self, interaction: dc.Interaction, button: dc.ui.Button):
        await mark_attendance(interaction, "leave")

@bot.tree.command(name="attendancepanel", description="Attendance panel banana (sirf Owner/Admin)")
async def attendancepanel_cmd(interaction: dc.Interaction):
    if not is_boss(interaction):
        return await interaction.response.send_message("❌ Ye sirf Owner/Admin kar sakta hai.", ephemeral=True)
    await interaction.response.send_message("Panel ban raha hai...", ephemeral=True)
    msg = await interaction.channel.send("🖐️ Loading attendance panel...", view=AttendanceView())
    settings_col.update_one({"_id": f"panel_{interaction.guild.id}"},
                            {"$set": {"channel_id": interaction.channel.id, "message_id": msg.id}}, upsert=True)
    await update_panel(interaction.guild)
# ============ STAFF SYSTEM KHATAM ============    
print("QUEST CHECK", [k for k in globals() if "quest" in k.lower()], flush=True)
bot.run(os.getenv("DISCORD_TOKEN"))
