# English Learning Bot

Sends a new English word every day. Commands: /start /word /quiz /stop

## Deploy
1. In Telegram, message @BotFather, send /newbot and copy the token.
2. Create a GitHub repository and upload all these files (not the zip itself).
3. On railway.com: New Project > Deploy from GitHub repo > pick the repository.
4. In the service's Variables tab add BOT_TOKEN. Optional: DAILY_HOUR (default 8), TIMEZONE (default Africa/Lagos).
5. Attach a Volume to the service with mount path /data, so users and progress survive redeploys.
6. Deploy, then send /start to your bot.

Keep one replica only, and don't run the bot on your computer at the same time.
Never put the token in the code or on GitHub.
