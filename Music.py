import discord
from discord.ext import commands
from discord.ui import View, Button, Select, Modal, TextInput
import os
import json
from mutagen import File as MutagenFile
from PIL import Image
from io import BytesIO
import re

TOKEN = "MTQ2NzQyMjUxMjI5OTI0NTc1Mw.GB9Fil.xIMG4Lcrje3X1t1paReuCqfzg4rweYDaOOp_-4"

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
ALBUM_FILE = os.path.join(BASE_DIR, "albums.json")

os.makedirs(UPLOAD_DIR, exist_ok=True)


# ----------------- STORAGE -----------------

def load_albums():
    if not os.path.exists(ALBUM_FILE):
        return {}
    with open(ALBUM_FILE, "r") as f:
        return json.load(f)


def save_albums(data):
    with open(ALBUM_FILE, "w") as f:
        json.dump(data, f, indent=4)


# ----------------- COVER COLOR -----------------

def extract_embed_color(audio_path):
    try:
        audio = MutagenFile(audio_path)
        if not audio:
            return discord.Color.blurple()

        for tag in audio.tags.values():
            if hasattr(tag, "data"):
                img = Image.open(BytesIO(tag.data)).convert("RGB")
                pixels = img.resize((1, 1)).getpixel((0, 0))
                return discord.Color.from_rgb(*pixels)
    except:
        pass

    return discord.Color.blurple()


# ----------------- MODAL -----------------

class NewAlbumModal(Modal):
    def __init__(self, view):
        super().__init__(title="Create Album")
        self.view_ref = view
        self.album_name = TextInput(label="Album Name", max_length=50)
        self.add_item(self.album_name)

    async def on_submit(self, interaction):
     await interaction.response.defer(ephemeral=True)
     await self.view_ref.create_album(interaction, self.album_name.value)

# ----------------- VIEW -----------------

class AlbumView(View):
    def __init__(self, channel, embed, audio_file_path):
        super().__init__(timeout=180)
        self.channel = channel
        self.embed = embed
        self.audio_file_path = audio_file_path
        self.albums = load_albums()

        if self.albums:
            self.add_item(AlbumSelect(self))

        self.add_item(CreateAlbumButton(self))

    async def create_album(self, interaction, album_name):
        if album_name in self.albums:
            await interaction.response.send_message(
                "Album already exists.", ephemeral=True
            )
            return

        thread = await self.channel.create_thread(
            name=album_name,
            type=discord.ChannelType.public_thread
        )
        await thread.join()
        await thread.add_user(interaction.user)
        self.albums[album_name] = thread.id
        save_albums(self.albums)

        await thread.send(
            f"🎵 **Album created:** {album_name}\nSongs posted here will stay organized."
        )

        await self.post_to_album(interaction, album_name)

    async def post_to_album(self, interaction, album_name):
        thread_id = self.albums.get(album_name)
        thread = interaction.guild.get_thread(thread_id)

        if not thread:
            await interaction.response.send_message(
                "Album thread not found.", ephemeral=True
            )
            return

        await thread.send(
            embed=self.embed,
            file=discord.File(self.audio_file_path)
        )

        await interaction.followup.send(
            f"Added to **{album_name}**",
             ephemeral=True
              )


# ----------------- UI ELEMENTS -----------------

class AlbumSelect(Select):
    def __init__(self, view):
        options = [
            discord.SelectOption(label=name)
            for name in view.albums.keys()
        ]

        super().__init__(
            placeholder="Choose an album",
            options=options,
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction):
      await interaction.response.defer(ephemeral=True)    
      await self.view.post_to_album(interaction, self.values[0])


class CreateAlbumButton(Button):
    def __init__(self, view):
        super().__init__(label="Create New Album", style=discord.ButtonStyle.green)
        self.view_ref = view

    async def callback(self, interaction):
        await interaction.response.send_modal(NewAlbumModal(self.view_ref))


# ----------------- EVENTS -----------------

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


def clean_track_name(filename):
    """
    Convert a raw filename into a human-readable track title.
    Examples:
        leave_it_that_way.mp3 -> Leave It That Way
        my--awesome_song.FLAC -> My Awesome Song
        another   track.mp3 -> Another Track
    """
    # Remove the file extension
    name = os.path.splitext(filename)[0]

    # Replace underscores, dashes, and multiple spaces with a single space
    name = re.sub(r"[_\-]+", " ", name)
    name = re.sub(r"\s+", " ", name)  # collapse multiple spaces

    # Strip leading/trailing spaces
    name = name.strip()

    # Capitalize each word
    name = name.title()

    return name

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if not message.attachments:
        return

    attachment = message.attachments[0]

    if not attachment.content_type or not attachment.content_type.startswith("audio"):
        return

    file_path = os.path.join(UPLOAD_DIR, attachment.filename)
    await attachment.save(file_path)

    color = extract_embed_color(file_path)

    track_name = clean_track_name(attachment.filename)

    embed = discord.Embed(
       title=track_name,
       description=f"🎵 Uploaded audio ({attachment.filename.split('.')[-1].upper()})",
       color=color
    )


    embed = discord.Embed(
        title=attachment.filename,
        description="🎵 Uploaded audio",
        color=color
    )
    embed.set_footer(text=f"Uploaded by {message.author}")
    embed.set_image(url=message.author.display_avatar.url)

    view = AlbumView(message.channel, embed, file_path)

    await message.channel.send(
        "📀 **Select an album for this song:**",
        view=view
    )

    await bot.process_commands(message)


# ----------------- RUN -----------------

bot.run(TOKEN)
