import os
import requests
from datetime import datetime, timezone, timedelta
import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
import asyncio

load_dotenv()

# ── Config ──────────────────────────────────────────────────────────────────
API_KEY    = os.getenv("YOUTUBE_API_KEY", "YOUR_YOUTUBE_API_KEY")
BASE_URL   = "https://www.googleapis.com/youtube/v3"
REGION     = "US"          # Change to your country code: GB, FR, JP, etc.
MAX_RESULTS = 10
DISCORD_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "YOUR_DISCORD_BOT_TOKEN")
CHANNEL_ID    = int(os.getenv("DISCORD_CHANNEL_ID", 1512143554972225538))

MUSIC_CATEGORY_ID = "10"   # YouTube's category ID for Music

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!",intents=intents)

# ── Helper ───────────────────────────────────────────────────────────────────
def fmt_num(n: int) -> str:
    """Format large numbers nicely: 1234567 → 1,234,567"""
    return f"{int(n):,}"

def fmt_duration(iso: str) -> str:
    """Convert ISO 8601 duration (PT4M13S) to MM:SS"""
    import re
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return "?"
    h, mins, s = (int(x or 0) for x in m.groups())
    if h:
        return f"{h}:{mins:02d}:{s:02d}"
    return f"{mins}:{s:02d}"

# ── 1. Top 10 Trending Music Videos ──────────────────────────────────────────
def get_trending_music(region: str = REGION, max_results: int = MAX_RESULTS):
    """
    Fetches the top trending music videos for a given country.
    Uses chart=mostPopular filtered to Music category.
    """
    print(f"\n{'='*60}")
    print(f"  🎵 Top {max_results} Trending Music Videos on YouTube ({region})")
    print(f"{'='*60}\n")

    params = {
        "part":             "snippet,statistics,contentDetails",
        "chart":            "mostPopular",
        "videoCategoryId":  MUSIC_CATEGORY_ID,
        "regionCode":       region,
        "maxResults":       max_results,
        "key":              API_KEY,
    }

    resp = requests.get(f"{BASE_URL}/videos", params=params)
    resp.raise_for_status()
    data = resp.json()

    videos = data.get("items", [])
    if not videos:
        print("No results found. Check your API key and region code.")
        return []

    results = []
    for i, video in enumerate(videos, 1):
        snippet    = video["snippet"]
        stats      = video.get("statistics", {})
        content    = video.get("contentDetails", {})

        title      = snippet["title"]
        channel    = snippet["channelTitle"]
        video_id   = video["id"]
        views      = fmt_num(stats.get("viewCount", 0))
        likes      = fmt_num(stats.get("likeCount", 0))
        comments   = fmt_num(stats.get("commentCount", 0))
        duration   = fmt_duration(content.get("duration", "PT0S"))
        published  = snippet["publishedAt"][:10]
        url        = f"https://youtube.com/watch?v={video_id}"

        print(f"#{i:02d}  {title}")
        print(f"     Channel   : {channel}")
        print(f"     Views     : {views}  |  Likes: {likes}  |  Comments: {comments}")
        print(f"     Duration  : {duration}  |  Published: {published}")
        print(f"     URL       : {url}\n")

        results.append({
            "rank": i, "title": title, "channel": channel,
            "views": stats.get("viewCount", 0), "likes": stats.get("likeCount", 0),
            "duration": duration, "published": published, "url": url
        })

    return results

# ── 2. Newest Music Releases ──────────────────────────────────────────────────
def get_newest_music_releases(days_back: int = 7, max_results: int = MAX_RESULTS):
    """
    Searches for music videos published in the last N days, sorted by date.
    Useful for discovering fresh drops.
    """
    print(f"\n{'='*60}")
    print(f"  🆕 Newest Music Releases on YouTube (last {days_back} days)")
    print(f"{'='*60}\n")

    since = (datetime.now(timezone.utc) - timedelta(days=days_back)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    # Step 1: Search for new music videos
    search_params = {
        "part":             "snippet",
        "type":             "video",
        "videoCategoryId":  MUSIC_CATEGORY_ID,
        "order":            "date",         # newest first
        "publishedAfter":   since,
        "maxResults":       max_results,
        "key":              API_KEY,
    }

    resp = requests.get(f"{BASE_URL}/search", params=search_params)
    resp.raise_for_status()
    search_data = resp.json()

    items = search_data.get("items", [])
    if not items:
        print("No recent music found.")
        return []

    # Step 2: Fetch full stats for those video IDs
    video_ids = ",".join(item["id"]["videoId"] for item in items)
    stats_params = {
        "part":   "statistics,contentDetails",
        "id":     video_ids,
        "key":    API_KEY,
    }
    stats_resp = requests.get(f"{BASE_URL}/videos", params=stats_params)
    stats_resp.raise_for_status()
    stats_map = {v["id"]: v for v in stats_resp.json().get("items", [])}

    results = []
    for i, item in enumerate(items, 1):
        snippet   = item["snippet"]
        vid_id    = item["id"]["videoId"]
        title     = snippet["title"]
        channel   = snippet["channelTitle"]
        published = snippet["publishedAt"][:10]
        url       = f"https://youtube.com/watch?v={vid_id}"

        extra = stats_map.get(vid_id, {})
        stats = extra.get("statistics", {})
        content = extra.get("contentDetails", {})

        views    = fmt_num(stats.get("viewCount", 0))
        likes    = fmt_num(stats.get("likeCount", 0))
        duration = fmt_duration(content.get("duration", "PT0S"))

        print(f"#{i:02d}  {title}")
        print(f"     Channel   : {channel}")
        print(f"     Published : {published}  |  Duration: {duration}")
        print(f"     Views     : {views}  |  Likes: {likes}")
        print(f"     URL       : {url}\n")

        results.append({
            "rank": i, "title": title, "channel": channel,
            "published": published, "views": stats.get("viewCount", 0), "url": url
        })

    return results

# ── 3. Search Music by Keyword ────────────────────────────────────────────────
def search_music(query: str, max_results: int = MAX_RESULTS):
    """
    Search YouTube for music videos matching a keyword/artist/song name.
    """
    print(f"\n{'='*60}")
    print(f"  🔍 YouTube Music Search: '{query}'")
    print(f"{'='*60}\n")

    params = {
        "part":             "snippet",
        "q":                query,
        "type":             "video",
        "videoCategoryId":  MUSIC_CATEGORY_ID,
        "order":            "relevance",
        "maxResults":       max_results,
        "key":              API_KEY,
    }

    resp = requests.get(f"{BASE_URL}/search", params=params)
    resp.raise_for_status()
    items = resp.json().get("items", [])

    for i, item in enumerate(items, 1):
        snippet = item["snippet"]
        vid_id  = item["id"]["videoId"]
        print(f"#{i:02d}  {snippet['title']}")
        print(f"     Channel   : {snippet['channelTitle']}")
        print(f"     Published : {snippet['publishedAt'][:10]}")
        print(f"     URL       : https://youtube.com/watch?v={vid_id}\n")


@bot.event
async def on_ready():
    print(f"🤖 Connected successfully as {bot.user.name}", flush=True)
    print("Starting automated loops...", flush=True)
    if not daily_music_update.is_running():
        daily_music_update.start()


@tasks.loop(hours=24)
async def daily_music_update():
    """Automated daily data drop summary running safely in an executor."""
    await bot.wait_until_ready()

    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        print(f"Error: Channel ID {CHANNEL_ID} not found.", flush=True)
        return

    print("Executing daily scheduled music update...", flush=True)
    loop = asyncio.get_event_loop()

    # 1. Post Newest Releases
    new_items = await loop.run_in_executor(None, get_newest_music_releases, 7, 5)
    if new_items:
        embed = discord.Embed(title="🆕 Daily Drop: Newest Music", color=discord.Color.blue(),
                              timestamp=datetime.now(timezone.utc))
        for item in new_items:
            embed.add_field(name=f"#{item['rank']} {item['title'][:100]}",
                            value=f"By: **{item['channel']}** | 📊 Views: {item['views']}\n🔗 [Link]({item['url']})",
                            inline=False)
        await channel.send(embed=embed)
        await asyncio.sleep(1)

    # 2. Post Trending Tracks
    trend_items = await loop.run_in_executor(None, get_trending_music, REGION, 5)
    if trend_items:
        embed = discord.Embed(title="🔥 Daily Blast: Trending Music", color=discord.Color.red(),
                              timestamp=datetime.now(timezone.utc))
        for item in trend_items:
            embed.add_field(name=f"#{item['rank']} {item['title'][:100]}",
                            value=f"By: **{item['channel']}** | 🔥 Likes: {item['likes']}\n🔗 [Link]({item['url']})",
                            inline=False)
        await channel.send(embed=embed)


@bot.command(name="fetch")
async def fetch_music(ctx):
    await ctx.send("Searching for new releases")
    await daily_music_update()


@bot.command(name="trending")
async def manual_trending(ctx, region_code: str = REGION):
    """Fetch trending music items safely with string validation."""
    await ctx.send(f"Searching trending data for region: `{region_code}`...")

    try:
        # 1. Fetch the data using your existing core function
        items = get_trending_music(region=region_code, max_results=8)

        # If the function returned an empty list
        if not items:
            return await ctx.send("No trending music records found from the API.")

        # 2. Build the Embed safely
        embed = discord.Embed(
            title=f"🎵 Top Trending Music - {region_code}",
            color=discord.Color.red(),
            timestamp=datetime.now()
        )

        for item in items:
            # Clean and truncate titles to prevent Discord API rejection (Max 256 for names)
            clean_title = item['title'].encode('utf-8', 'ignore').decode('utf-8')
            if len(clean_title) > 100:
                clean_title = clean_title[:97] + "..."

            clean_channel = item['channel'].encode('utf-8', 'ignore').decode('utf-8')

            # Truncate value fields (Max 1024 for field values)
            field_value = (
                f"**Channel**: {clean_channel}\n"
                f"📊 **Views**: {item['views']}\n"
                f"⏱️ **Duration**: {item['duration']}\n"
                f"🔗 [Watch Video]({item['url']})"
            )

            embed.add_field(
                name=f"#{item['rank']} - {clean_title}",
                value=field_value,
                inline=False
            )

        # 3. Attempt to send to Discord
        await ctx.send(embed=embed)
        print("Successfully sent trending embed to Discord.")  # Terminal confirmation

    except discord.HTTPException as http_err:
        # If Discord explicitly rejected the message formatting
        await ctx.send(f"❌ Discord rejected the message layout! Error: `{http_err.text}`")
        print(f"Discord HTTP Exception: {http_err}")
    except Exception as e:
        # Any other unexpected Python error
        await ctx.send(f"💥 Failed to send to Discord. System Error: `{str(e)}`")
        print(f"General Exception in command: {e}")


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # if API_KEY == "YOUR_API_KEY_HERE":
    #     print("⚠️  Set your API key first!")
    #     print("   Either edit API_KEY in this file, or run:")
    #     print("   export YOUTUBE_API_KEY=your_key_here\n")
    #     exit(1)

    print("Starting...")
    bot.run(DISCORD_TOKEN)

    # 1. Top 10 trending music videos in the US
    #get_trending_music(region="US", max_results=10)

    # 2. Newest music dropped in the last 7 days
    #get_newest_music_releases(days_back=7, max_results=10)

    # 3. Search example — uncomment to use:
    # search_music("Taylor Swift new song")
