import asyncio
import datetime as dt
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
print(f"MONGO CHECK: URL mila ya nahi? {bool(MONGO_URL)} Length: {len(MONGO_URL) if MONGO_URL else 0}", flush=True)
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
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        retry = int(error.retry_after)
        h = retry // 3600
        m = (retry % 3600) // 60
        s = retry % 60
        if h > 0:
            time_bacha = f"{h} ghante {m} minute"
        elif m > 0:
            time_bacha = f"{m} minute {s} second"
        else:
            time_bacha = f"{s} second"
        await ctx.send(f"{ctx.author.mention} Abhi nahi! {time_bacha} baad aana 😎")
        return
    print(f"ERROR HAI: {ctx.message.content} -> {error}", flush=True)
    await ctx.send(f"Error aaya: {error}")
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
        u2 = {k:v for k,v in u.items() if k != "_id"}
        users_col.update_one({"_id": u["_id"]}, {"$set": u2}, upsert=True)

# purane code me save() use hota tha, isliye ye dummy rakha hai taaki error na aaye
def save():
    pass

@bot.event
async def on_ready():
    print(f'Bot {bot.user} is Online!')
    await bot.change_presence(activity=dc.Game(name="!helpme | Gangster Life"))
@bot.command()
async def ping(ctx):
    await ctx.send("Pong! Bot zinda hai")
@bot.command()
async def balance(ctx):
    import asyncio
    u = await asyncio.to_thread(get_user, ctx.author.id)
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
    u = await asyncio.to_thread(get_user, ctx.author.id)
    u['coins'] += 500
    save_user(u)
    await ctx.send(f"{ctx.author.mention} Roz ka hafta mil gaya! +500 coins")

@bot.command()
@commands.cooldown(1, 1200, commands.BucketType.user)
async def work(ctx):
    u = await asyncio.to_thread(get_user, ctx.author.id)
    earn = random.randint(100, 400)
    u['coins'] += earn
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
        await ctx.send("Khud ko hi dega kya? 😂 Kisi aur ko de.")
        return
    if amount <= 0:
       await ctx.send("Amount 0 se zyada hona chahiye!")
    return     
@bot.command()
async def setbusiness(ctx, member: dc.Member = None, item: str = None):
    if ctx.author.id != ctx.guild.owner.id:
        await ctx.send("Ye sirf Server Owner kar sakta hai!")
        return

    if member is None or item is None:
        await ctx.send("Aise likh: !setbusiness @Banda chai")
        return

    names = {
        "chai": "Chai Dukaan",
        "delhi": "Delhi Territory",
        "mumbai": "Mumbai Territory"
    }

    u = await asyncio.to_thread(get_user, member.id)
    u['business'] = names.get(item.lower(), item)
    save_user(u)
    await ctx.send(f"{member.mention} ko {u['business']} wapas de diya!")



@bot.command()
async def shop(ctx):
 embed = dc.Embed(title="🛒 GANGSTER SHOP", description="Apna paisa sahi jagah lagao, Chotu se Don bano! 💪", color=0xf1c40f)
 embed.add_field(name="🏆 ROLES", value="**Chotu** - 500 G-Coins\n`!buy chotu`\n**Don** - 5000 G-Coins\n`!buy don`\n**Mafia King** - 20000 G-Coins\n`!buy mafia`", inline=False)
 embed.add_field(name="🔫 WEAPONS", value="**Pistol** - 3000 G-Coins\n`!buy pistol`\n**AK-47** - 10000 G-Coins\n`!buy ak47`", inline=False)
 embed.add_field(name="🏪 BUSINESS", value="**Chai Dukaan** - 5000 G-Coins\n`!buy chai`\n**Car Showroom** - 20000 G-Coins\n`!buy car`", inline=False)
 embed.add_field(name="📍 TERRITORY", value="**Delhi** - 15000 G-Coins\n`!buy delhi`\n**Mathura** - 10000 G-Coins\n`!buy mathura`", inline=False)
 embed.set_footer(text="Gangster Bot | Paise bachao, Empire banao 👑")
 await ctx.send(embed=embed)
@bot.command()
async def buy(ctx, item=None):
    u = get_user(ctx.author.id)
    prices = {"chotu": (500, "role", "Chotu Gangster"), "don": (5000, "role", "Don"), "mafia": (20000, "role", "Mafia King"), "pistol": (3000, "weapon", "Pistol"), "ak47": (10000, "weapon", "AK-47"), "chai": (5000, "business", "Chai Dukaan"), "car": (20000, "business", "Car Showroom"), "delhi": (15000, "territory", "Delhi"), "mathura": (10000, "territory", "Mathura")}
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
            await ctx.send(f"Abhi dukan me paisa nahi aaya! {left} minute baad aake try kar")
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
        await ctx.send("Pehle '!shop' se koi Business ya Territory khareed, fir hi collect hoga!")
        return
    if u['territory'] == "Delhi":
        income += 2000
    if u['territory'] == "Mathura":
        income += 1000
    u['coins'] += income
    save_user(u)
    await ctx.send(f"💰 Dukan se {income} G-Coins collect kar liye! Ab 20 minute baad fir aana")

@bot.command()
async def dice(ctx, amount: int = None):
    if amount is None or amount <= 0:
        await ctx.send("Aise likh: !dice 500")
        return
    u = get_user(ctx.author.id)
    if u['coins'] < amount:
        await ctx.send(f"Tere paas itne coin nahi hain! Tere paas sirf {u['coins']} hain.")
        return
    roll = random.randint(1, 6)
    if roll >= 4:
        u['coins'] += amount
        save_user(u)
        await ctx.send(f"🎲 Dice me **{roll}** aaya! Tu JEET gaya! +{amount} coins mil gaye! Ab tere paas {u['coins']} hain.")
    else:
        u['coins'] -= amount
        save_user(u)
        await ctx.send(f"🎲 Dice me **{roll}** aaya! Tu HAAR gaya! -{amount} coins gaye! Ab tere paas {u['coins']} hain.")

@bot.command(aliases=["cf"])
async def coinflip(ctx, choice: str = None, amount: int = None):
    if choice is None or amount is None or amount <= 0:
        await ctx.send("Aise likh: !coinflip head 500  ya  !coinflip tail 500")
        return
    choice = choice.lower()
    if choice not in ["head", "tail", "heads", "tails"]:
        await ctx.send("Sirf head ya tail likh! Jaise: !coinflip head 500")
        return
    if choice in ["heads"]:
        choice = "head"
    if choice in ["tails"]:
        choice = "tail"
    u = get_user(ctx.author.id)
    if u['coins'] < amount:
        await ctx.send(f"Tere paas itne coin nahi hain! Tere paas sirf {u['coins']} hain.")
        return
    result = random.choice(["head", "tail"])
    if result == choice:
        u['coins'] += amount
        save_user(u)
        await ctx.send(f"🪙 Coin me **{result}** aaya! Tu JEET gaya! +{amount} coins! Ab tere paas {u['coins']} hain.")
    else:
        u['coins'] -= amount
        save_user(u)
        await ctx.send(f"🪙 Coin me **{result}** aaya! Tu HAAR gaya! -{amount} coins gaye! Ab tere paas {u['coins']} hain.")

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

@bot.command()
async def helpme(ctx):
        await ctx.send("**GANGSTER BOT**\n\n💰 !balance - Paisa dekh\n🎲 !dice <amount> - Dice khelo\n🪙 !coinflip head/tail <amount> - Coinflip khelo (!cf bhi chalega)\n⚔️ !gangwar - Gangwar khelo\n🏆 !leaderboard - Top Gangster dekho\n📜 !helpme - Ye list dekho")

print("TOKEN CHECK:", bool(os.getenv('DISCORD_TOKEN')), len(os.getenv('DISCORD_TOKEN') or ''))

import requests, os
GROQ_KEY = os.getenv("GROQ_API_KEY")

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    msg = message.content.lower()
    if msg.startswith("gangster"):
        if message.author.id != 1520746728096268500:
            await message.channel.send("Tu nahi bol sakta, sirf Boss bol sakta hai! 😎")
            return
            
        if "timeout" in msg or "mute" in msg:
            if not message.mentions:
                await message.channel.send("Kisko?")
                return

            member = message.mentions[0]
            minutes = 10

            if "1 ghanta" in msg or "60" in msg:
                minutes = 60
            elif "5 minute" in msg:
                minutes = 5
            elif "30 minute" in msg:
                minutes = 30

            try:
                await member.timeout(dt.timedelta(minutes=minutes), reason="Boss ne bola")
                await message.channel.send(f"Ho gaya Boss! {member.mention} ko {minutes} minute timeout kar diya!")
            except Exception as e:
                print("Timeout error:", repr(e))
                await message.channel.send("Nahi ho paya!")
            return

        if "ban" in msg:
            if not message.mentions:
                await message.channel.send("Kisko?")
                return

            member = message.mentions[0]
            try:
                await member.ban(reason="Boss ne bola")
                await message.channel.send(f"Ho gaya Boss! {member.mention} ko ban kar diya!")
            except Exception as e:
                print("Ban error:", repr(e))
                await message.channel.send("Nahi ho paya!")
            return

    if bot.user in message.mentions or (message.reference and message.reference.resolved and message.reference.resolved.author == bot.user):
        prompt = message.content.replace(f"<@{bot.user.id}>", "").strip()
        if not prompt:
            prompt = "hi"
        try:
            r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "openai/gpt-oss-120b",
                    "messages": [
                        {"role": "system", "content": "Tu Gangster hai, Mumbai ka bhai. Hinglish me baat kar, thoda attitude, thoda funny, chota jawab de. Har sawal ka jawab de."},
                        {"role": "user", "content": prompt}
                    ]
                }, timeout=25)
            reply = r.json()["choices"][0]["message"]["content"]
            await message.reply(reply[:2000])
        except:
            await message.reply("Abe system hang ho gaya, thodi der baad bol!")
    await bot.process_commands(message)
@bot.event
async def on_message(message):
    # Bot apne message pe reply na kare
    if message.author.bot:
        return

    text = message.content.lower()
    
    # Sirf tab jab "gangster" bola ho
    is_called = "gangster" in text or (bot.user in message.mentions) or (message.reference and message.reference.resolved and message.reference.resolved.author == bot.user)
if not is_called:
        await bot.process_commands(message)
        return

    others = [m for m in message.mentions if m.id != bot.user.id]
    if not others:
        prompt = message.content.replace(f"<@{bot.user.id}>", "").strip()
        if not prompt:
            prompt = "hi"
        try:
            r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "openai/gpt-oss-120b",
                    "messages": [
                        {"role": "system", "content": "Tu Gangster hai, Mumbai ka bhai. Hinglish me baat kar"},
                        {"role": "user", "content": prompt}
                    ]
                }, timeout=25)
            reply = r.json()["choices"][0]["message"]["content"]
            await message.reply(reply[:2000])
        except:
            await message.reply("Abe system hang ho gaya, thodi der baad bol!")
        await bot.process_commands(message)
        return
    target = others[0]

        

    if "business" in text or "dukaan" in text or "territory" in text:
        if "kaun" in text or "konsa" in text or "kya" in text:
            biz = u.get('business', 'Kuch nahi')
            await message.channel.send(f"{target.mention} ke pass - {biz} hai 🏪")
            return

    # 2. DENA - Sirf Server Banane Wala (Boss)
    if "de do" in text or "de de" in text or "kar do" in text or "kar de" in text:
        # Boss check
        if message.author.id != message.guild.owner_id:
            await message.channel.send("Ladle, main bas apne Boss ka order manta hun 😎")
            return

                # A) Coins dena - "500 coins de do" / "29.5k coins de do"
        import re
        clean_text = text
        for m in message.mentions:
            clean_text = clean_text.replace(f"<@{m.id}>", "").replace(f"<@!{m.id}>", "")
        
        # SET karna - "29500 coins kar do" ya "coins 29500 kar do"
        if "kar do" in clean_text or "kar de" in clean_text:
            num_match = re.search(r'(\d+(?:\.\d+)?)\s*(k|m)?', clean_text)
            if num_match:
                num = float(num_match.group(1))
                if num_match.group(2) == "k": num = num * 1000
                if num_match.group(2) == "m": num = num * 1000000
                u['coins'] = int(num)
                save_user(u)
                await message.channel.send(f"Ho gaya Boss! {target.mention} ke coins {int(num)} kar diye 💰")
                return

        coin_match = re.search(r'(\d+(?:\.\d+)?)\s*(k|m)?\s*coin', clean_text)
        if coin_match:
            amount = float(coin_match.group(1))
            if coin_match.group(2) == "k": amount = amount * 1000
            if coin_match.group(2) == "m": amount = amount * 1000000
            u['coins'] += int(amount)
            save_user(u)
            await message.channel.send(f"Ho gaya Boss! {target.mention} ko {int(amount)} G coins de diye 💰")
            return

        # B) Business / Territory / Role dena
        names = {
            "chai": "Chai Dukaan",
            "car": "Car Showroom",
            "showroom": "Car Showroom",
            "delhi": "Delhi Territory",
            "mumbai": "Mumbai Territory",
            "mathura": "Mathura Territory",
            "pistol": "Pistol",
            "chotu": "Chotu Gangster",
            "don": "Don",
            "mafia": "Mafia King"
        }

        for key, full_name in names.items():
            if key in text:
                # Agar Role hai to rank me save karo
                if key in ["chotu", "don", "mafia"]:
                    u['rank'] = full_name
                else:
                    u['business'] = full_name
                save_user(u)
                await message.channel.send(f"Ho gaya Boss! {target.mention} ko {full_name} de diya 👑")
                return
        
        await message.channel.send("Boss, ye cheez samajh nahi aayi, naam sahi se bolo!")
        return

    await bot.process_commands(message)
bot.run(os.getenv('DISCORD_TOKEN'))
