# Settings

These go in `config.yaml` in your `channelcrew` folder. All are optional.

| Setting under `clips:` | Default | Meaning |
|---|---|---|
| `count` | 6 | Moments to find each time |
| `seconds_before`, `seconds_after` | 8, 20 | How much to keep around the loud moment |
| `min_gap` | 30 | Seconds between two moments |
| `max_seconds` | 59 | Longest clip |
| `layout` | blur | `blur` = whole picture over a blurred copy. `face` = face camera on top, game below |
| `face_box` | [0, 0, 0.3, 0.3] | Where the face camera is: left, top, width, height, as parts of the picture |
| `hook_seconds` | 2.8 | How long the hook is shown |
| `branding` | empty | Your channel name in the corner |
| `font` | Noto Sans | A font installed on your computer. For Hindi, for example `Noto Sans Devanagari` |
| `captions_model` | base | Speech model: `tiny`, `base`, `small` or `medium`. Bigger is better and slower |

```yaml
clips:
  layout: face
  face_box: [0.72, 0.65, 0.28, 0.35]    # bottom right corner
  branding: "@your_channel"
```

## Add a game

```yaml
games:
  mygame:
    name: My Game
    publisher: Example Studio
    policy: https://example.com/video-policy
    money: "What the page says about earning from videos."
    rules:
      - One rule per line, from the official page.
    spoilers: [final boss, ending]
    hashtags: [MyGame, Gaming]
    notice: "Text the publisher wants in the description."
```

`name` and `policy` are required. A game with the same short name replaces the built-in one.

Daily limits and posting hours are [core settings](https://github.com/channelcrew/channelcrew-core/blob/main/docs/config.md).
