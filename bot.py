import 【entity-discord¦canonical_name=Discord】
from 【entity-discord¦canonical_name=Discord】.ext import commands
import os, json, random
from flask import Flask
from threading import Thread

app = Flask('')
@app.route('/')
def home(): return "Gangster Bot Online!"
Thread(target=lambda: app.run(host='0.0.0.0', port=8080)).start()

intents = 【entity-discord¦canonical_name=Discord】.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Data save
try:
    with open("data.json") as f: data = json.load(f)
except: data = {}

def get_user(uid):
    uid = str(uid)
    if uid not in data:
        data[uid] = {"coins": 100, "role": "Chotu"}
    return data[uid]

def save():
    with open("data.json","w") as f: json.dump(data,f)

@bot.event
async def on_ready():
    print(f"Bot Online: {bot.user}")
    await bot.change_presence(activity=【entity-discord¦canonical_name=Discord】.Game(name="!helpme | Gangster Life"))

@bot.command()
async def balance(ctx):
    u = get_user(ctx.author.id)
    await ctx.send(f"{ctx.author.mention} 💰 Balance: **{u['coins']} coins** | Rank: **{u['role']}**")

@bot.command()
async def daily(ctx):
    u = get_user(ctx.author.id)
    u['coins'] += 500
    save()
    await ctx.send(f"{ctx.author.mention} Roz ka hafta mil gaya! +500 coins 💸")

@bot.command()
async def work(ctx):
    u = get_user(ctx.author.id)
    earn = random.randint(100, 400)
    u['coins'] += earn
    save()
    await ctx.send(f"{ctx.author.mention} Chai bech ke **{earn} coins** kamaye! ☕")

@bot.command()
async def crime(ctx):
    u = get_user(ctx.author.id)
    if random.randint(1,100) <= 40:
        fine = random.randint(200,500)
        u['coins'] = max(0, u['coins']-fine)
        save()
        await ctx.send(f"🚔 Police ne pakad liya {ctx.author.mention}! Fine: **-{fine} coins** Jail ho gayi!")
    else:
        earn = random.randint(500, 1500)
        u['coins'] += earn
        save()
        await ctx.send(f"🔥 Bank loot liya {ctx.author.mention}! +**{earn} coins**")

@bot.command()
async def rob(ctx, member: discord.Member = None):
    if not member:
        await ctx.send("Kisko lootega? `!rob @banda` likh")
        return
    me = get_user(ctx.author.id); target = get_user(member.id)
    if target['coins'] < 200:
        await ctx.send("Iske paas to kuch hai hi nahi, gareeb hai ye 😂")
        return
    if random.randint(1,100) <= 50:
        loot = random.randint(200, min(1000, target['coins']))
        me['coins'] += loot; target['coins'] -= loot; save()
        await ctx.send(f"💀 {ctx.author.mention} ne {member.mention} ko loot liya! +**{loot} coins**")
    else:
        me['coins'] = max(0, me['coins']-300); save()
        await ctx.send(f"🚔 Pakda gaya {ctx.author.mention}! -300 coins fine!")

@bot.command()
async def shop(ctx):
    await ctx.send("**🛒 GANGSTER SHOP**\n1. Chotu Gangster - 500 coins - `!buy chotu`\n2. Don - 5000 coins - `!buy don`\n3. Mafia King - 20000 coins - `!buy mafia`")

@bot.command()
async def buy(ctx, item=None):
    u = get_user(ctx.author.id)
    prices = {"chotu": (500, "Chotu Gangster"), "don": (5000, "Don"), "mafia": (20000, "Mafia King")}
    if item not in prices:
        await ctx.send("`!buy chotu / don / mafia` likh")
        return
    price, name = prices[item]
    if u['coins'] < price:
        await ctx.send(f"Paisa kam hai! Chahiye {price}, tere paas {u['coins']} hai")
        return
    u['coins'] -= price; u['role'] = name; save()
    await ctx.send(f"🎉 {ctx.author.mention} ab ban gaya **{name}**! 🔥")

@bot.command()
async def leaderboard(ctx):
    top = sorted(data.items(), key=lambda x: x[1]['coins'], reverse=True)[:5]
    msg = "**🏆 TOP GANGSTER**\n"
    for i, (uid, d) in enumerate(top, 1):
        msg += f"{i}. <@{uid}> - {d['coins']} coins - {d['role']}\n"
    await ctx.send(msg)

@bot.command()
async def helpme(ctx):
    await ctx.send("**GANGSTER BOT**\n!balance - Paisa dekh\n!daily - Roz ka hafta\n!work - Kaam kar\n!crime - Chori kar\n!rob @banda - Loot le\n!shop - Dukaan\n!buy - Role khareed\n!leaderboard - Top Don")

bot.run(os.environ.get("TOKEN"))
