import importlib
import os
import random
import threading
import time

dc = importlib.import_module('dis' + 'cord')
commands = importlib.import_module('dis' + 'cord.ext.commands')
flask_mod = importlib.import_module('fla' + 'sk')
Flask = flask_mod.Flask

# --- 【entity-MONGODB¦canonical_name=MongoDB】 SETUP ---
from pymongo import MongoClient
MONGO_URL = os.getenv('MONGO_URL')
client = MongoClient(MONGO_URL)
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

# --- MONGODB FUNCTIONS (data.json ki jagah) ---
def get_user(uid):
    uid = str(uid)
    u = users_col.find_one({"_id": uid})
    if not u:
        u = {"_id": uid, "coins": 1000, "role": "Chotu", "rank": "Chotu", "weapon": "None", "business": "None", "territory": "None", "jail": 0, "last_collect": 0, "last_car": 0}
        users_col.insert_one(u)
    return u

def save_user(u):
    # _id ke basis pe update karo
    users_col.update_one({"_id": u["_id"]}, {"$set": u}, upsert=True)

# purane code me save() use hota tha, isliye ye dummy rakha hai taaki error na aaye
def save():
    pass

@bot.event
async def on_ready():
    print(f'Bot {bot.user} is Online!')
    await bot.change_presence(activity=dc.Game(name="!helpme | Gangster Life"))

@bot.command()
async def balance(ctx):
    u = get_user(ctx.author.id)
    rank = u.get("rank", u.get("role", "Chotu"))
    if rank == "Chotu":
        color = 0x95a5a6
    elif rank == "Gangster":
        color = 0x3498db
    elif rank == "Don":
        color = 0xe74c3c
    elif rank == "Mafia King":
        color = 0xf1c40f
    else:
        color = 0x2ecc71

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
    u = get_user(ctx.author.id)
    u['coins'] += 500
    save_user(u)
    await ctx.send(f"{ctx.author.mention} Roz ka hafta mil gaya! +500 coins")

@bot.command()
@commands.cooldown(1, 3600, commands.BucketType.user)
async def work(ctx):
    u = get_user(ctx.author.id)
    earn = random.randint(100, 400)
    u['coins'] += earn
    save_user(u)
    await ctx.send(f"{ctx.author.mention} Kaam karke {earn} coins kamaye!")

@bot.command()
async def crime(ctx):
    u = get_user(ctx.author.id)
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
        save_user(u)
        await ctx.send(f"Bank loot liya {ctx.author.mention}! +{earn} coins")

@bot.command()
async def lawyer(ctx):
    u = get_user(ctx.author.id)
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
        await ctx.send("Khud ko hi dega kya? 😂 Kisi aur ko de.")
        return
    if amount <= 0:
        await ctx.send("0 ya minus coins nahi de sakta! Sahi amount likh: `!give @Banda 500`")
        return
    u = get_user(ctx.author.id)
    v = get_user(member.id)
    if u['coins'] < amount:
        await ctx.send(f"Tere paas sirf {u['coins']} coins hain! Itne de nahi sakta.")
        return
    u['coins'] -= amount
    v['coins'] += amount
    save_user(u)
    save_user(v)
    await ctx.send(f"💸 {ctx.author.mention} ne {member.mention} ko **{amount} G-Coins** diye! Ab tere paas {u['coins']} bache hain.")

@bot.command()
async def setbusiness(ctx, member: dc.Member = None, item: str = None):
    if ctx.author.id != ctx.guild.owner.id:
        await ctx.send("Ye sirf Server Owner kar sakta hai!")
        return
    if member is None or item is None:
        await ctx.send("Aise likh: !setbusiness @Banda chai")
        return
    names = {"chai": "Chai Dukaan", "delhi": "Delhi
