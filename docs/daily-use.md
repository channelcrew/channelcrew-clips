# Make your first clip

Run `channelcrew init` once, so you have your settings files.

## 1. Record the permission

    channelcrew-clips permit add example --name "Example Creator" --kind written \
        --proof screenshot-of-their-yes.png --credit "twitch.tv/example" --until 2027-06-30

In Windows PowerShell, write it on one line without the `\`.

| Kind | When | Proof |
|---|---|---|
| `campaign` | You joined their paid clipping campaign | The campaign link |
| `written` | They said yes in an email or message | A screenshot |
| `policy` | They publicly allow clipping | The link to where they say so |
| `own` | It is your own video | The link to it, or any file that shows it |

Useful extras: `--platform youtube` if you may post only there, `--hashtags "Brand"` for required hashtags, and
`--logo logo.png` for a logo that must be visible.

## 2. Accept the game's rules

    channelcrew-clips games list
    channelcrew-clips games accept minecraft

Open the official page it shows. If a summary changes in a later version, you are asked again.

## 3. Find moments

    channelcrew-clips find stream.mp4 --permit example --game minecraft

It shows the address of a review page. Open it in your browser and watch what it found. Run `find` again for the next best moments.

## 4. Make the clip

    channelcrew-clips make 1 --title "He fell in lava again" --hook "Watch his face" --caption "What I think about it."

Title, hook and caption are your part. They make the clip yours, so write about what really happens. You can run `make`
again to change them, until you approve.

## 5. Watch, approve, post

    channelcrew-clips approve 1

- **YouTube:** follow `STEPS.txt` in the upload kit, then `channelcrew-clips posted 1 VIDEO_LINK`.
- **Instagram:** `channelcrew-clips reel 1`. Connect it once with
  [this guide](https://github.com/channelcrew/channelcrew-core/blob/main/docs/keys/instagram.md).

Permission is checked again before a Reel is posted. For YouTube, check it yourself if some days have passed.
