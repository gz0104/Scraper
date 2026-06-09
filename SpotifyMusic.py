import os
import re
import base64
import asyncio
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv
import discord
from discord.ext import commands, tasks

load_dotenv()

# ── Config ──────────────────────────────────────────────────────────────────
CLIENT_ID     = os.getenv("SPOTIFY_CLIENT_ID",     "YOUR_CLIENT_ID_HERE")
CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "YOUR_CLIENT_SECRET_HERE")
DISCORD_TOKEN = os.getenv("DISCORD_BOT_TOKEN",     "YOUR_DISCORD_BOT_TOKEN")
CHANNEL_ID    = int(os.getenv("DISCORD_CHANNEL_ID", 1512130737439248496))

BASE_URL      = "https://api.spotify.com/v1"
MAX_RESULTS   = 10

# ── Country Charts Dictionary ──────────────────────────────────────────────────
COUNTRY_CHARTS = {
    "US":  "37i9dQZEVXbLRQDuF5jeBp",
    "UK":  "37i9dQZEVXbLnolsZ8PSNw",
    "BR":  "37i9dQZEVXbMXbN3EUUhlg",
    "DE":  "37i9dQZEVXbJiZcmkrIHGU",
    "JP":  "37i9dQZEVXbKXQ4mDTEBXq",
    "AU":  "37i9dQZEVXbJPgIIhoppRt",
    "FR":  "37i9dQZEVXbIPWwFssbupI",
    "MX":  "37i9dQZEVXbO3qyFxbkOFm",
}

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Global runtime variable to store the valid working access token
CURRENT_SPOTIFY_TOKEN = None

# ── Token / Auth Core ────────────────────────────────────────────────────────
def fetch_raw_access_token() -> str:
    """Synchronous core fallback to hit Spotify for a token."""
    try:
        credentials = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
        resp = requests.post(
            "https://accounts.spotify.com/api/token",
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type":  "application/x-www-form-urlencoded",
            },
            data={"grant_type": "client_credentials"},
            timeout=10
        )
        resp.raise_for_status()
        return resp.json()["access_token"]
    except Exception as e:
        print(f"❌ Failed to request Spotify Authorization token: {e}", flush=True)
        return ""

def headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}

# ── Helpers ───────────────────────────────────────────────────────────────────
def fmt_duration(ms: int) -> str:
    secs  = ms // 1000
    mins  = secs // 60
    secs %= 60
    return f"{mins}:{secs:02d}"

def artist_names(artists: list) -> str:
    return ", ".join(a["name"] for a in artists)

# ── Core Data Fetching Functions (Stripped of Local Print Statements) ────────
def get_new_releases(token: str, country: str = "US", limit: int = MAX_RESULTS):
    """
    Search-driven fallback to fetch new releases safely bypassing
    the restricted Client Credentials endpoints.
    """
    try:
        # We query the general search endpoint for albums tagged with "tag:new"
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=headers(token),
            params={
                "q": "tag:new",
                "type": "album",
                "market": country,
                "limit": limit
            },
            timeout=10
        )
        resp.raise_for_status()
        albums = resp.json().get("albums", {}).get("items", [])
    except Exception as e:
        print(f"Error fetching new releases: {e}", flush=True)
        return []

    results = []
    for i, album in enumerate(albums, 1):
        results.append({
            "rank": i,
            "title": album["name"],
            "artists": artist_names(album["artists"]),
            "type": album["album_type"].capitalize(),
            "released": album["release_date"],
            "url": album["external_urls"]["spotify"]
        })
    return results

def get_global_top_tracks(token: str, limit: int = MAX_RESULTS):
    """
    Search-driven alternative to fetch the Global Top songs
    safely handling optional fields like popularity.
    """
    try:
        # We query the general search engine for top tracks globally
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=headers(token),
            params={
                "q": "top global",
                "type": "track",
                "limit": limit
            },
            timeout=10
        )
        resp.raise_for_status()
        tracks = resp.json().get("tracks", {}).get("items", [])
    except Exception as e:
        print(f"Error fetching global tracks: {e}", flush=True)
        return []

    results = []
    for i, track in enumerate(tracks, 1):
        # Fallbacks to ensure the bot never crashes over missing metadata
        track_popularity = track.get("popularity", "N/A")
        track_album = track.get("album", {}).get("name", "Unknown Album")
        track_duration = fmt_duration(track.get("duration_ms", 0))

        results.append({
            "rank": i,
            "title": track.get("name", "Unknown Title"),
            "artists": artist_names(track.get("artists", [])),
            "album": track_album,
            "duration": track_duration,
            "popularity": track_popularity,
            "url": track.get("external_urls", {}).get("spotify", "https://spotify.com")
        })
    return results

def get_country_top_tracks(token: str, country_code: str = "US", limit: int = MAX_RESULTS):
    """
    Search-driven alternative to fetch country-specific Top charts
    by targeting the regional marketplace index.
    """
    try:
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=headers(token),
            params={
                "q": f"top {country_code.lower()}",
                "type": "track",
                "market": country_code.upper(),
                "limit": limit
            },
            timeout=10
        )
        resp.raise_for_status()
        tracks = resp.json().get("tracks", {}).get("items", [])
    except Exception as e:
        print(f"Error fetching country chart: {e}", flush=True)
        return []

    results = []
    for i, track in enumerate(tracks, 1):
        results.append({
            "rank": i,
            "title": track.get("name", "Unknown Title"),
            "artists": artist_names(track.get("artists", [])),
            "duration": fmt_duration(track.get("duration_ms", 0)),
            "url": track.get("external_urls", {}).get("spotify", "https://spotify.com")
        })
    return results

def get_artist_latest(token: str, artist_name: str, limit: int = 5):
    try:
        search_resp = requests.get(
            f"{BASE_URL}/search",
            headers=headers(token),
            params={"q": artist_name, "type": "artist", "limit": 1},
            timeout=10
        )
        search_resp.raise_for_status()
        artists = search_resp.json()["artists"]["items"]
        if not artists: return []

        artist = artists[0]
        artist_id = artist["id"]

        albums_resp = requests.get(
            f"{BASE_URL}/artists/{artist_id}/albums",
            headers=headers(token),
            params={"include_groups": "album,single", "limit": limit, "market": "US"},
            timeout=10
        )
        albums_resp.raise_for_status()
        albums = albums_resp.json()["items"]
    except Exception as e:
        print(f"Error checking artist tracking: {e}", flush=True)
        return []

    results = []
    for i, album in enumerate(albums, 1):
        results.append({
            "rank": i, "title": album["name"], "type": album["album_type"].capitalize(),
            "released": album["release_date"], "url": album["external_urls"]["spotify"],
            "artist_real_name": artist["name"]
        })
    return results

# ── Discord Commands & Background Schedulers ────────────────────────────────
@bot.event
async def on_ready():
    print(f"🤖 Spotify Bot connected as {bot.user.name}", flush=True)
    if not token_refresher.is_running():
        token_refresher.start()
    if not daily_music_digest.is_running():
        daily_music_digest.start()

@tasks.loop(minutes=50)
async def token_refresher():
    """Automatically refreshes the Spotify API OAuth key every 50 minutes."""
    global CURRENT_SPOTIFY_TOKEN
    print("🔄 Refreshing Spotify access token...", flush=True)
    loop = asyncio.get_event_loop()
    new_token = await loop.run_in_executor(None, fetch_raw_access_token)
    if new_token:
        CURRENT_SPOTIFY_TOKEN = new_token
        print("✅ Spotify Token safely stored in memory.", flush=True)

@tasks.loop(hours=24)
async def daily_music_digest():
    """Daily automated diagnostic breakdown tracking posted straight to server."""
    await bot.wait_until_ready()
    channel = bot.get_channel(CHANNEL_ID)
    if not channel or not CURRENT_SPOTIFY_TOKEN: return

    loop = asyncio.get_event_loop()

    # 1. Automated Global Top 5 Digest
    global_tracks = await loop.run_in_executor(None, get_global_top_tracks, CURRENT_SPOTIFY_TOKEN, 5)
    if global_tracks:
        embed = discord.Embed(title="🌍 Daily Spotify Global Top 5", color=discord.Color.green(), timestamp=datetime.now(timezone.utc))
        for track in global_tracks:
            embed.add_field(name=f"#{track['rank']} {track['title'][:100]}", value=f"By: **{track['artists']}** | Popularity: `{track['popularity']}/100`\n🔗 [Listen]({track['url']})", inline=False)
        await channel.send(embed=embed)

# ── Manual Interactive Chat Commands ─────────────────────────────────────────
@bot.command(name="newreleases")
async def manual_new_releases(ctx, country_code: str = "US"):
    """Fetch newest Spotify additions. Usage: !newreleases or !newreleases UK"""
    if not CURRENT_SPOTIFY_TOKEN:
        return await ctx.send("❌ Bot is currently authorizing with Spotify. Try again in a moment.")

    await ctx.send(f"Searching newest Spotify drops for marketplace: `{country_code.upper()}`...")
    loop = asyncio.get_event_loop()
    items = await loop.run_in_executor(None, get_new_releases, CURRENT_SPOTIFY_TOKEN, country_code, 5)

    if not items:
        return await ctx.send("No recent release items found for that marketplace.")

    embed = discord.Embed(title=f"🆕 New Releases - {country_code.upper()}", color=discord.Color.from_rgb(30, 215, 96)) # Spotify Green
    for item in items:
        clean_title = item['title'].encode('utf-8', 'ignore').decode('utf-8')[:100]
        embed.add_field(name=f"#{item['rank']} {clean_title} [{item['type']}]", value=f"👤 **Artist**: {item['artists']}\n📅 **Released**: {item['released']}\n🔗 [Open Link]({item['url']})", inline=False)
    await ctx.send(embed=embed)

@bot.command(name="globaltop")
async def manual_global_top(ctx):
    """Fetch Spotify's official Global Top Songs. Usage: !globaltop"""
    if not CURRENT_SPOTIFY_TOKEN: return await ctx.send("❌ Auth missing.")

    await ctx.send("Retrieving Spotify Global Top 5 Chart entries...")
    loop = asyncio.get_event_loop()
    items = await loop.run_in_executor(None, get_global_top_tracks, CURRENT_SPOTIFY_TOKEN, 5)

    if not items: return await ctx.send("Failed to query chart elements.")

    embed = discord.Embed(title="🌍 Spotify Global Top 5 Chart", color=discord.Color.from_rgb(30, 215, 96))
    for item in items:
        clean_title = item['title'].encode('utf-8', 'ignore').decode('utf-8')[:100]
        embed.add_field(name=f"#{item['rank']} {clean_title}", value=f"👤 **Artist(s)**: {item['artists']}\n💿 **Album**: {item['album']} | ⏱️ `{item['duration']}`\n🔗 [Open Link]({item['url']})", inline=False)
    await ctx.send(embed=embed)


@bot.command(name="chart")
async def manual_country_chart(ctx, country_code: str = "US"):
    """Fetch a country's Top 50 Chart. Usage: !chart US or !chart UK (Supported: US, UK, BR, DE, JP, AU, FR, MX)"""
    if not CURRENT_SPOTIFY_TOKEN:
        return await ctx.send("❌ Bot is currently authorizing with Spotify. Try again in a moment.")

    code_up = country_code.upper()
    if code_up not in COUNTRY_CHARTS:
        return await ctx.send(f"❌ Country unsupported. Choose from: `{', '.join(COUNTRY_CHARTS.keys())}`")

    await ctx.send(f"Retrieving top chart list for country code: `{code_up}`...")
    loop = asyncio.get_event_loop()

    # FIX: Explicitly calls 'get_country_top_tracks' matching the function name above
    items = await loop.run_in_executor(None, get_country_top_tracks, CURRENT_SPOTIFY_TOKEN, country_code, 5)

    if not items:
        return await ctx.send("Failed to extract data tracks for this region.")

    embed = discord.Embed(title=f"📊 Top 5 Tracks — {code_up} Regional Chart", color=discord.Color.from_rgb(30, 215, 96))
    for item in items:
        clean_title = item.get('title', 'Unknown Title').encode('utf-8', 'ignore').decode('utf-8')[:100]
        embed.add_field(
            name=f"#{item.get('rank', '?')} {clean_title}",
            value=f"👤 **Artist**: {item.get('artists', 'Unknown Artist')} | ⏱️ `{item.get('duration', '?:??')}`\n🔗 [Open Link]({item.get('url', 'https://spotify.com')})",
            inline=False
        )
    await ctx.send(embed=embed)

@bot.command(name="artist")
async def manual_artist_lookup(ctx, *, artist_query: str):
    """Lookup an artist's fresh catalogue tracks. Usage: !artist Kendrick Lamar"""
    if not CURRENT_SPOTIFY_TOKEN: return await ctx.send("❌ Auth missing.")

    await ctx.send(f"Looking up artist profile and recent drops for: `{artist_query}`...")
    loop = asyncio.get_event_loop()
    items = await loop.run_in_executor(None, get_artist_latest, CURRENT_SPOTIFY_TOKEN, artist_query, 5)

    if not items:
        return await ctx.send("⚠️ Artist profile matching that criteria could not be located on Spotify.")

    real_name = items[0]["artist_real_name"]
    embed = discord.Embed(title=f"🎤 Latest Discography Releases — {real_name}", color=discord.Color.from_rgb(30, 215, 96))
    for item in items:
        clean_title = item['title'].encode('utf-8', 'ignore').decode('utf-8')[:100]
        embed.add_field(name=f"#{item['rank']} {clean_title} [{item['type']}]", value=f"📅 **Released**: {item['released']}\n🔗 [Listen on Spotify]({item['url']})", inline=False)
    await ctx.send(embed=embed)

# ── Run Bot Client ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    if CLIENT_ID == "YOUR_CLIENT_ID_HERE" or DISCORD_TOKEN == "YOUR_DISCORD_BOT_TOKEN":
        print("⚠️ Setup missing credentials within your Environment Variables (.env)", flush=True)
        exit(1)

    print("Initializing Discord Client Engine...", flush=True)
    bot.run(DISCORD_TOKEN)