# Security

**Report a problem privately:** open the **Security** tab of this project on GitHub and choose
**Report a vulnerability**. Please don't open a public issue for it.

## What is stored, and where

Everything stays in your `channelcrew` folder: proof of permission in `evidence/`, clips in `clips/`, and the register in
`data/channelcrew.db`. On Linux and macOS, proof and the database are readable only by you. They are not encrypted. Proof
can contain private messages, so never share that folder.

Making a clip sends nothing to the internet. The first time you use captions, the speech model is downloaded from
Hugging Face. A Reel is sent to Instagram only after you say yes.

Only the newest version gets fixes.
