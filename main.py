import discord
from discord import app_commands
from discord.ext import commands
import os, json
from dotenv import load_dotenv

# =====================
# ENV
# =====================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

# =====================
# BOT
# =====================
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)
tree = bot.tree

os.makedirs("embeds", exist_ok=True)

# =====================
# READY
# =====================
@bot.event
async def on_ready():
    print(f"✅ 로그인: {bot.user}")
    await tree.sync()

# =====================
# UTIL
# =====================
async def read_txt(file: discord.Attachment):
    if not file.filename.endswith(".txt"):
        raise ValueError
    return (await file.read()).decode("utf-8")

def is_image(file):
    return file.filename.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp"))

def save_embed_json(msg_id, data):
    with open(f"embeds/{msg_id}.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# =====================
# /임베드
# =====================
@tree.command(name="임베드", description="임베드 생성 (관리자)")
@app_commands.choices(image_position=[
    app_commands.Choice(name="맨 위", value="top"),
    app_commands.Choice(name="맨 아래", value="bottom")
])
async def create_embed(
    interaction: discord.Interaction,
    title: str,
    content: str | None = None,
    text_file: discord.Attachment | None = None,
    image_file: discord.Attachment | None = None,
    image_position: app_commands.Choice[str] | None = None
):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ 관리자만 가능", ephemeral=True)
        return

    if text_file:
        content = await read_txt(text_file)

    if not content:
        await interaction.response.send_message("❌ 내용 필요", ephemeral=True)
        return

    embed = discord.Embed(title=title, description=content, color=0x5865F2)

    image_url = None
    pos = image_position.value if image_position else None

    if image_file:
        if not is_image(image_file):
            await interaction.response.send_message("❌ 이미지 파일만 가능", ephemeral=True)
            return
        image_url = image_file.url
        if pos == "top":
            embed.set_thumbnail(url=image_url)
        else:
            embed.set_image(url=image_url)

    await interaction.response.send_message(embed=embed)
    msg = await interaction.original_response()

    save_embed_json(msg.id, {
        "title": title,
        "content": content,
        "image_url": image_url,
        "image_position": pos
    })

# =====================
# /임베드수정 (개선됨)
# =====================
@tree.command(name="임베드수정", description="임베드 수정 (관리자)")
@app_commands.choices(image_position=[
    app_commands.Choice(name="맨 위", value="top"),
    app_commands.Choice(name="맨 아래", value="bottom")
])
async def edit_embed(
    interaction: discord.Interaction,
    message_id: str,
    new_title: str | None = None,
    new_content: str | None = None,
    text_file: discord.Attachment | None = None,
    image_file: discord.Attachment | None = None,
    image_position: app_commands.Choice[str] | None = None
):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ 관리자만 가능", ephemeral=True)
        return

    # 🔒 아무 수정 옵션도 없으면 차단
    if not any([new_title, new_content, text_file, image_file]):
        await interaction.response.send_message(
            "❌ 수정할 내용을 하나 이상 입력해야 합니다",
            ephemeral=True
        )
        return

    msg = await interaction.channel.fetch_message(int(message_id))
    embed = msg.embeds[0]

    if text_file:
        new_content = await read_txt(text_file)

    changed = False

    # 제목 비교
    if new_title and new_title != embed.title:
        embed.title = new_title
        changed = True

    # 내용 비교
    if new_content and new_content != embed.description:
        embed.description = new_content
        changed = True

    # 이미지 비교
    if image_file:
        if not is_image(image_file):
            await interaction.response.send_message("❌ 이미지 파일만 가능", ephemeral=True)
            return

        new_url = image_file.url
        pos = image_position.value if image_position else "bottom"

        old_url = embed.image.url or embed.thumbnail.url
        if new_url != old_url:
            embed.set_image(url=None)
            embed.set_thumbnail(url=None)

            if pos == "top":
                embed.set_thumbnail(url=new_url)
            else:
                embed.set_image(url=new_url)

            changed = True

    if not changed:
        await interaction.response.send_message(
            "ℹ️ 기존 임베드와 동일하여 수정되지 않았습니다",
            ephemeral=True
        )
        return

    await msg.edit(embed=embed)

    save_embed_json(msg.id, {
        "title": embed.title,
        "content": embed.description,
        "image_url": embed.image.url or embed.thumbnail.url,
        "image_position": image_position.value if image_position else None
    })

    await interaction.response.send_message("✅ 수정 완료", ephemeral=True)

# =====================
# RUN
# =====================
bot.run(TOKEN)
