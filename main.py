import os
import discord
from discord.ext import commands, tasks
from discord import app_commands
from discord import File
import json
import asyncio

# ====== 환경변수에서 토큰 읽기 ======
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is not set")

# ====== 봇 설정 ======
intents = discord.Intents.default()
intents.message_content = True  # 슬래시만 쓸거면 안켜도 됨
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree  # 슬래시 명령어용

# ====== 임베드 데이터 저장 ======
DATA_FILE = "embed_data.json"

def load_embed_data():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_embed_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

embed_storage = load_embed_data()

# ====== 봇 이벤트 ======
@bot.event
async def on_ready():
    print(f"{bot.user} 로그인 완료!")
    try:
        await tree.sync()
        print("슬래시 명령어 동기화 완료!")
    except Exception as e:
        print(f"슬래시 명령어 동기화 실패: {e}")

# ====== 임베드 생성 명령어 (/embed_create) ======
@tree.command(name="embed_create", description="임베드 메시지 생성 (관리자 전용)")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(
    channel="보낼 채널",
    title="임베드 제목",
    content="임베드 내용 (.txt 파일 올릴 시 자동 적용)",
    file="이미지 파일 선택",
    image_pos="이미지 위치"
)
@app_commands.choices(image_pos=[
    app_commands.Choice(name="맨 위", value="top"),
    app_commands.Choice(name="맨 아래", value="bottom")
])
async def embed_create(interaction: discord.Interaction, channel: discord.TextChannel, title: str, content: str = None, file: discord.Attachment = None, image_pos: app_commands.Choice[str] = None):
    if not content and not file:
        await interaction.response.send_message("내용이나 파일 중 하나는 필요합니다.", ephemeral=True)
        return

    text = content
    if file:
        if file.filename.endswith(".txt"):
            text = await file.read()
            text = text.decode("utf-8")

    embed = discord.Embed(title=title, description=text)
    if file and not file.filename.endswith(".txt"):
        if image_pos.value == "top":
            embed.set_image(url=file.url)
        else:
            embed.set_footer(text="이미지 아래", icon_url=file.url)

    msg = await channel.send(embed=embed)
    embed_storage[str(msg.id)] = {
        "channel_id": channel.id,
        "title": title,
        "description": text,
        "image_url": file.url if file and not file.filename.endswith(".txt") else None,
        "image_pos": image_pos.value if image_pos else None
    }
    save_embed_data(embed_storage)
    await interaction.response.send_message(f"임베드 생성 완료! (ID: {msg.id})", ephemeral=True)

# ====== 임베드 수정 명령어 (/embed_edit) ======
@tree.command(name="embed_edit", description="기존 임베드 메시지 수정 (관리자 전용)")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(
    message_id="수정할 메시지 ID",
    title="새 제목 (원치 않으면 비워두기)",
    content="새 내용 (.txt 파일 올릴 시 적용)",
    file="새 이미지",
    image_pos="이미지 위치"
)
@app_commands.choices(image_pos=[
    app_commands.Choice(name="맨 위", value="top"),
    app_commands.Choice(name="맨 아래", value="bottom")
])
async def embed_edit(interaction: discord.Interaction, message_id: str, title: str = None, content: str = None, file: discord.Attachment = None, image_pos: app_commands.Choice[str] = None):
    if message_id not in embed_storage:
        await interaction.response.send_message("해당 메시지 ID는 존재하지 않습니다.", ephemeral=True)
        return

    data = embed_storage[message_id]

    if not any([title, content, file, image_pos]):
        await interaction.response.send_message("수정할 항목이 없습니다.", ephemeral=True)
        return

    channel = bot.get_channel(data["channel_id"])
    if not channel:
        await interaction.response.send_message("채널을 찾을 수 없습니다.", ephemeral=True)
        return

    try:
        msg = await channel.fetch_message(int(message_id))
    except:
        await interaction.response.send_message("메시지를 불러올 수 없습니다.", ephemeral=True)
        return

    new_desc = content if content else data["description"]
    if file and file.filename.endswith(".txt"):
        txt = await file.read()
        new_desc = txt.decode("utf-8")

    embed = discord.Embed(title=title if title else data["title"], description=new_desc)

    new_image_url = None
    if file and not file.filename.endswith(".txt"):
        new_image_url = file.url
        if image_pos.value == "top":
            embed.set_image(url=new_image_url)
        else:
            embed.set_footer(text="이미지 아래", icon_url=new_image_url)
    else:
        if data.get("image_url"):
            if data.get("image_pos") == "top":
                embed.set_image(url=data["image_url"])
            else:
                embed.set_footer(text="이미지 아래", icon_url=data["image_url"])

    await msg.edit(embed=embed)
    embed_storage[message_id] = {
        "channel_id": channel.id,
        "title": title if title else data["title"],
        "description": new_desc,
        "image_url": new_image_url if new_image_url else data.get("image_url"),
        "image_pos": image_pos.value if image_pos else data.get("image_pos")
    }
    save_embed_data(embed_storage)
    await interaction.response.send_message("임베드 수정 완료!", ephemeral=True)

# ====== /help 명령어 (공개 + 15초 후 자동 삭제) ======
@tree.command(name="help", description="봇 명령어 목록")
async def help_command(interaction: discord.Interaction):
    help_embed = discord.Embed(title="EmbedBot 명령어", description="사용 가능한 명령어 목록입니다.")
    help_embed.add_field(name="/embed_create", value="임베드 생성 (관리자 전용)", inline=False)
    help_embed.add_field(name="/embed_edit", value="임베드 수정 (관리자 전용)", inline=False)
    msg = await interaction.channel.send(embed=help_embed)
    await interaction.response.send_message("명령어를 보냈습니다!", ephemeral=True)
    await asyncio.sleep(15)
    await msg.delete()

# ====== 봇 실행 ======
bot.run(TOKEN)
