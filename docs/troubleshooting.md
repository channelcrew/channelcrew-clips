# Troubleshooting

| Message or problem | What to do |
|---|---|
| `ffmpeg is not installed` | See [setup](setup.md). On Windows, open a new terminal afterwards |
| `no permission called ...` | Add it with `permit add` |
| `read and accept the rules` | Run `games accept` for that game |
| `permission ended on ...` | Ask the creator again, then use `permit add ... --replace` |
| `No new loud moments found` | Everything loud was found already, or the sound is even all the way |
| `this video has no sound` | Moments are found by sound, so this video can't be searched |
| `much of it is silent` or `a black screen` | This moment is not usable. Pick another |
| `no captions: the captions extra is not installed` | See the captions part of [setup](setup.md) |
| Captions show empty boxes | Choose a font with those letters. See [settings](config.md) |
| `another run is already using 'clips'` | Wait until the other `find` or `make` is done |

Still stuck? Open an issue with the command and the message. Never include tokens or your proof files.
