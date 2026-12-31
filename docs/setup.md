# Set up channelcrew-clips

You need **Python 3.10 or newer** and **ffmpeg**, a free video tool.

| System | Install ffmpeg |
|---|---|
| Ubuntu, Debian | `sudo apt install ffmpeg` |
| Windows | `winget install Gyan.FFmpeg`, then open a new terminal |
| macOS | `brew install ffmpeg` |

| System | Status |
|---|---|
| Linux | Tested by hand and automatically |
| Windows | Automatic tests only; nobody has walked through these steps by hand yet |
| macOS | Not tested |

## Linux and macOS

    python3 -m venv ~/channelcrew/venv
    ~/channelcrew/venv/bin/pip install https://github.com/channelcrew/channelcrew-core/archive/refs/heads/main.zip https://github.com/channelcrew/channelcrew-clips/archive/refs/heads/main.zip
    ~/channelcrew/venv/bin/channelcrew-clips games list

On Ubuntu or Debian, if the first line fails: `sudo apt install python3-venv`.
For desktop alerts on Linux you also need `notify-send` (package `libnotify-bin`).

## Windows (PowerShell)

Install Python from https://www.python.org/downloads/ first. Then:

    py -m venv "$HOME\channelcrew\venv"
    & "$HOME\channelcrew\venv\Scripts\pip.exe" install https://github.com/channelcrew/channelcrew-core/archive/refs/heads/main.zip https://github.com/channelcrew/channelcrew-clips/archive/refs/heads/main.zip
    & "$HOME\channelcrew\venv\Scripts\channelcrew-clips.exe" games list

## Captions (optional)

Captions are made on your own computer. They need a few hundred MB more, and the first clip downloads a speech model:

- Linux and macOS: `~/channelcrew/venv/bin/pip install faster-whisper`
- Windows: `& "$HOME\channelcrew\venv\Scripts\pip.exe" install faster-whisper`

## Shorter commands

The guides write `channelcrew-clips ...` without the folder. For that to work, switch the environment on
once in each new terminal:

- Linux and macOS: `source ~/channelcrew/venv/bin/activate`
- Windows: `& "$HOME\channelcrew\venv\Scripts\Activate.ps1"`

If Windows refuses to run that script, keep using the full path instead.

## Update

Run the `pip install` line again with `--upgrade --force-reinstall` after `install`.

## Remove

Delete the `venv` folder. Your settings, keys and database stay in the `channelcrew` folder until you
delete that too.
