# channelcrew-clips

Turns videos you have **permission** to use into vertical gaming clips for YouTube Shorts and Instagram Reels.
Works for any game, or a mix. It finds the loud moments, makes the clip, and keeps proof of every permission.

**Read [WARNINGS.md](WARNINGS.md) first.** Status: early version. It works, but expect rough edges.

Start here: [set it up](docs/setup.md), then [make your first clip](docs/daily-use.md).

| Works today | Planned |
|---|---|
| Register of permissions with proof and end dates; nothing is clipped without one | More games with checked rules |
| Video rules for GTA VI, Valorant, Minecraft and Fortnite. BGMI is listed, but you must read its rules yourself | Optional AI suggestions for titles, with your own key |
| Finds loud moments in a video file on your computer | Finding moments from chat |
| Vertical clip with your hook, word-by-word captions, credit and an optional logo | Narrator voice |
| Checks length, size, black screen and silence, and warns about spoiler words | |
| YouTube upload kit, and Reels through Instagram's official API, after you approve | |

It does **not** download videos. You start with a file: your own recording, or one the creator or campaign gave you.

**Keys:** making clips needs none. Posting Reels uses your own free Meta app: [step-by-step guide](https://github.com/channelcrew/channelcrew-core/blob/main/docs/keys/instagram.md). [All keys, for every project](https://github.com/channelcrew/channelcrew-core/blob/main/docs/keys/README.md).

## Commands

| Command | What it does |
|---|---|
| `channelcrew-clips permit add` | Records who gave permission, with proof |
| `channelcrew-clips games accept GAME` | Shows a game's video rules, which you must accept |
| `channelcrew-clips find VIDEO --permit ID --game GAME` | Finds the best moments |
| `channelcrew-clips make NUMBER --title "..." --hook "..."` | Makes the vertical clip |
| `channelcrew-clips approve NUMBER` | You watched it and it is fine; makes the YouTube upload kit |
| `channelcrew-clips posted NUMBER LINK` | Saves the YouTube link |
| `channelcrew-clips reel NUMBER` | Posts it to Instagram; asks first |
| `channelcrew-clips list` | Shows your clips and writes the review page |

## Guides

[Set up](docs/setup.md) | [Daily use](docs/daily-use.md) | [Settings and your own games](docs/config.md) |
[Troubleshooting](docs/troubleshooting.md) | [Questions](FAQ.md) | [Limitations](LIMITATIONS.md) |
[Security](SECURITY.md) | [Contributing](CONTRIBUTING.md)

Built on the [shared core](https://github.com/channelcrew/channelcrew-core); add the other projects any time.
With [channelcrew-campaigns](https://github.com/channelcrew/channelcrew-campaigns) installed, it also warns you when a
campaign has stopped paying. Not affiliated with any game publisher.

Licence: MIT.
