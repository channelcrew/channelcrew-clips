"""The `channelcrew-clips` command."""

from __future__ import annotations

import argparse
import sqlite3
import sys

from channelcrew_core import publish, support, youtube_kit
from channelcrew_core.config import load_config, resolve
from channelcrew_core.db import DB
from channelcrew_core.locks import lock
from channelcrew_core.safety import redact

from . import __version__, games, page, permits, work


def _ask(question: str) -> bool:
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")


def _channel(cfg: dict, name: str) -> None:
    if name not in cfg["channels"]:
        raise ValueError(f"channel '{name}' is not in config.yaml. Run `channelcrew init` first")


def _permit_add(args, cfg, db) -> None:
    permits.add(db, cfg, args.id, args.name, args.kind, args.proof, args.credit, args.platform or permits.PLATFORMS,
                args.hashtags.replace("#", " ").replace(",", " ").split(), args.logo, args.until, args.replace)
    print(f"Saved. Permission '{args.id}': {permits.KINDS[args.kind]}.")
    if args.kind != "own" and not args.until:
        print("Tip: add --until YYYY-MM-DD if this permission has an end date.")


def _permit_list(args, cfg, db) -> None:
    rows = db.q("SELECT * FROM clip_permits ORDER BY id")
    if not rows:
        print("No permissions yet. Nothing can be clipped until you add one: channelcrew-clips permit add --help")
    for row in rows:
        print(f"{row['id']}: {row['name']} | {row['kind']} | {row['platforms']} | "
              f"{permits.problem(row) or 'valid' + (' until ' + row['until'] if row['until'] else '')}\n  proof: {row['proof']}")


def _permit_end(args, cfg, db) -> None:
    permits.end(db, args.id)
    print("Ended. Nothing more can be clipped or posted with it. Clips already online are not removed.")


def _games(args, cfg, db) -> None:
    for key, game in games.load(cfg).items():
        print(f"{key}: {game['name']} | {'accepted' if games.accepted(db, key, game) else 'rules not accepted yet'}")


def _game_accept(args, cfg, db) -> None:
    game = games.get(cfg, args.game)
    print(games.describe(game) + "\n\nThis is a summary, not legal advice. The official page decides.\n")
    if _ask("Have you read the official page, and will you follow it?"):
        games.accept(db, args.game, game)
        print("Accepted.")
    else:
        print("Not accepted.")


def _find(args, cfg, db) -> None:
    print("Listening for the loudest moments. A long video takes a few minutes...")
    with lock(cfg, "clips"):
        ids = work.find(db, cfg, args.video, args.permit, args.game, args.count)
    if not ids:
        print("No new loud moments found in this video.")
        return
    print(f"Found {len(ids)}: {', '.join(map(str, ids))}\nWatch them here: {page.write(db, cfg)}\n"
          f'Then: channelcrew-clips make {ids[0]} --title "..." --hook "..."')


def _make(args, cfg, db) -> None:
    print("Making the clip. This can take a few minutes...")
    with lock(cfg, "clips"):
        clip = work.make(db, cfg, args.id, args.title, args.hook, args.caption, args.language)
    for problem in clip["problems"]:
        print(f"PROBLEM: {problem}")
    for note in clip["notes"]:
        print(f"! {note}")
    print(f"Video: {clip['video']}\nReview page: {page.write(db, cfg)}")
    if not clip["problems"]:
        print(f"Watch it to the end, then: channelcrew-clips approve {args.id}")


def _campaign_warning(db, permit: dict) -> None:
    """If channelcrew-campaigns is installed, say so when the campaign is no longer paying."""
    if permit["kind"] != "campaign":
        return
    try:
        from channelcrew_campaigns import finder, store
        from channelcrew_campaigns.page import campaign_id
        from channelcrew_campaigns.site import Site
        store.setup(db)
        campaign = finder.refresh(db, Site(), campaign_id(permit["proof"]), finder.FRESH)
        if not campaign["open"]:
            print(f"! The campaign says '{campaign['status']}': this clip may not earn.")
    except (ImportError, ValueError, RuntimeError):
        return


def _approve(args, cfg, db) -> None:
    clip, permit, game = work.can_approve(db, cfg, args.id)
    for note in clip["notes"]:
        print(f"! {note}")
    _campaign_warning(db, permit)
    print(f"Before you approve clip {args.id}:\n- You watched it to the end.\n- It follows {game['name']}'s rules.\n"
          "- It has no music or other content you may not use.\n- The title is true.")
    if not _ask("Is all of this right?"):
        print("Not approved.")
        return
    kit = work.approve(db, cfg, args.id)
    print("Approved.")
    if kit:
        print(f"YouTube: follow STEPS.txt in {kit}\n  then: channelcrew-clips posted {args.id} VIDEO_LINK")
        if permit["kind"] == "campaign":
            print("  It is a paid campaign: also tick YouTube's paid promotion box.")
    if "instagram" in permit["platforms"]:
        print(f"Instagram: channelcrew-clips reel {args.id}")


def _after_post(db, permit: dict, url: str) -> None:
    if permit["kind"] == "campaign" and "contentrewards.com/" in permit["proof"] and url:
        print(f"Submit it within 30 minutes. With channelcrew-campaigns installed:\n"
              f"  channelcrew-campaigns remind {url} --campaign {permit['proof']}")
    line = support.message(db)
    if line:
        print(f"\n{line}")


def _posted(args, cfg, db) -> None:
    _channel(cfg, args.channel)
    clip = work.get(db, args.id)
    if clip["status"] != "approved":
        raise ValueError("this clip was not approved")
    try:
        youtube_kit.record(db, work.PROJECT, args.id, args.channel, args.url)
    except sqlite3.IntegrityError:
        raise ValueError(f"clip {args.id} is already saved as posted on YouTube") from None
    print("Saved.")
    row = db.one("SELECT kind, proof FROM clip_permits WHERE id=?", (clip["permit"],))
    _after_post(db, dict(row), args.url)


def _reel(args, cfg, db) -> None:
    _channel(cfg, args.channel)
    clip, permit = work.ready_to_post(db, cfg, args.id, "instagram")
    print(f"Video: {clip['video']}\nCaption:\n{clip['texts']['caption']}\n")
    if not _ask("Post this publicly on Instagram now?"):
        print("Nothing was posted.")
        return
    print("Posting. This can take a few minutes...")
    _, link = publish.post_reel(db, cfg, work.PROJECT, args.id, args.channel, clip["video"], clip["texts"]["caption"], args.ai)
    print(f"Posted: {link or 'live, but Instagram did not return the link'}")
    _after_post(db, permit, link)


def _reel_clear(args, cfg, db) -> None:
    if _ask(f"Have you checked Instagram, and clip {args.id} is NOT there?"):
        publish.clear_unfinished(db, work.PROJECT, args.id, args.channel)
        print("Cleared. You can post it again.")
    else:
        print("Nothing was changed.")


def _list(args, cfg, db) -> None:
    rows = db.q("SELECT id FROM clips ORDER BY id DESC LIMIT 50")
    if not rows:
        print("No clips yet.")
    for row in rows:
        clip = work.get(db, row["id"])
        online = ", ".join(r["platform"] for r in db.q("SELECT platform FROM posts WHERE project=? AND item_id=?",
                                                       (work.PROJECT, str(clip["id"]))))
        print(f"{clip['id']}: {clip['status']}{' | posted: ' + online if online else ''} | {clip['permit']} | {clip['game']} | "
              f"{clip['texts'].get('title', '')}")
    print(f"\nReview page: {page.write(db, cfg)}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="channelcrew-clips", description=(
        "Make vertical gaming clips from videos you have permission to use."))
    parser.add_argument("--version", action="version", version=__version__)
    top = parser.add_subparsers(required=True, metavar="command")

    def command(where, name, func, text):
        item = where.add_parser(name, help=text, description=text)
        if func:
            item.set_defaults(func=func)
        return item

    sub = command(top, "permit", None, "your register of permissions").add_subparsers(required=True, metavar="action")
    item = command(sub, "add", _permit_add, "add a permission, with proof")
    item.add_argument("id", help="your own short name for it")
    item.add_argument("--name", required=True, help="the creator's name")
    item.add_argument("--kind", required=True, choices=permits.KINDS, help="; ".join(f"{k}: {v}" for k, v in permits.KINDS.items()))
    item.add_argument("--proof", required=True, help="a link, or a file such as a screenshot")
    item.add_argument("--credit", default="", help="how to credit them, for example twitch.tv/name")
    item.add_argument("--platform", action="append", choices=permits.PLATFORMS, help="where you may post (default: both)")
    item.add_argument("--hashtags", default="", help="required hashtags")
    item.add_argument("--logo", default="", help="a logo picture that must be on the clip")
    item.add_argument("--until", default="", metavar="YYYY-MM-DD", help="last day it is valid")
    item.add_argument("--replace", action="store_true")
    command(sub, "list", _permit_list, "show your permissions")
    command(sub, "end", _permit_end, "stop using a permission").add_argument("id")

    sub = command(top, "games", None, "game rules").add_subparsers(required=True, metavar="action")
    command(sub, "list", _games, "show the known games")
    command(sub, "accept", _game_accept, "read and accept a game's video rules").add_argument("game")

    item = command(top, "find", _find, "find the loud moments in a video file")
    item.add_argument("video")
    item.add_argument("--permit", required=True, help="which permission covers this video")
    item.add_argument("--game", required=True)
    item.add_argument("--count", type=int)
    item = command(top, "make", _make, "make the vertical clip")
    item.add_argument("id", type=int)
    item.add_argument("--title", required=True)
    item.add_argument("--hook", required=True, help="3 to 7 words shown at the start")
    item.add_argument("--caption", default="", help="your own words about the clip")
    item.add_argument("--language", default="", help="spoken language, for example en or hi (default: detect)")
    command(top, "approve", _approve, "approve a clip you have watched").add_argument("id", type=int)
    item = command(top, "posted", _posted, "save the link after you upload to YouTube")
    item.add_argument("id", type=int)
    item.add_argument("url")
    item.add_argument("--channel", default="main")
    item = command(top, "reel", _reel, "post an approved clip to Instagram (asks first)")
    item.add_argument("id", type=int)
    item.add_argument("--channel", default="main")
    item.add_argument("--ai", action="store_true", help="add Instagram's AI-generated label")
    item = command(top, "reel-clear", _reel_clear, "allow a new try after an interrupted Reel")
    item.add_argument("id", type=int)
    item.add_argument("--channel", default="main")
    command(top, "list", _list, "list your clips")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = _parser().parse_args(argv)
    try:
        cfg = load_config(defaults=work.DEFAULTS)
        with DB(resolve(cfg, cfg["paths"]["db"])) as db:
            db.add_schema(work.SCHEMA)
            args.func(args, cfg, db)
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 130
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"Error: {redact(str(exc))}", file=sys.stderr)
        return 1
